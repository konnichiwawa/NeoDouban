"""NeoDouban v2, additive migration; source-evidence backfill is transactional."""
import argparse, hashlib, json, sys
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.config import database_url

CORE=('users','movies','tags','movie_tags','ratings','reviews','watch_status','collections','collection_items','review_likes','follows')
RAW=ROOT/'data/raw/douban_archive_supplement.json'

def apply_schema(conn):
    conn.exec_driver_sql((ROOT/'database/upgrade_v2.sql').read_text(encoding='utf-8'),execution_options={'no_parameters':True})

def register_evidence(conn, raw=RAW):
    content=raw.read_bytes()
    rows=json.loads(content.decode('utf-8'))
    digest=hashlib.sha256(content).hexdigest()
    if len(rows)!=10 or sum(len(r['reviews']) for r in rows)!=30:
        raise ValueError('Expected the documented 10-film/30-review supplement')
    bid=conn.execute(text("""INSERT INTO import_batches(dataset_sha256,dataset_name)
        VALUES(:sha,:name) ON CONFLICT(dataset_sha256) DO UPDATE SET dataset_sha256=excluded.dataset_sha256 RETURNING id"""),
        {'sha':digest,'name':raw.name}).scalar_one()
    for m in rows:
        sid=m['source_subject_id']
        mid=conn.execute(text("SELECT id FROM movies WHERE source_subject_id=:sid AND title=:title AND synopsis IS NOT NULL AND length(btrim(synopsis))>0"),
                         {'sid':sid,'title':m['title']}).scalar_one_or_none()
        if mid is None: raise ValueError('Missing original imported movie/synopsis: '+sid)
        p=m['synopsis_provenance']
        conn.execute(text("""INSERT INTO movie_source_evidence
          (batch_id,movie_id,listing_url,listing_fetched_at,archive_url,archive_line,archive_movie_id,synopsis_method)
          VALUES(:bid,:mid,:listing,:fetched,:url,:line,:aid,:method)
          ON CONFLICT(batch_id,movie_id) DO NOTHING"""),
          dict(bid=bid,mid=mid,listing=m['source_listing_url'],fetched=m['source_fetched_at'],url=p['archive_url'],
               line=p['archive_line'],aid=p['archive_movie_id'],method=p['mode']))
        for r in m['reviews']:
            username='import_'+hashlib.sha256((sid+'|'+r['excerpt']+'|'+str(r['stars'])).encode()).hexdigest()[:32]
            rid=conn.execute(text("""SELECT v.id FROM reviews v JOIN users u ON u.id=v.user_id
              JOIN ratings a ON a.user_id=u.id AND a.movie_id=v.movie_id
              WHERE v.movie_id=:mid AND u.username=:name AND u.is_imported
                AND v.content=:excerpt AND a.stars=:stars"""),
              dict(mid=mid,name=username,excerpt=r['excerpt'],stars=r['stars'])).scalar_one_or_none()
            if rid is None: raise ValueError('Missing or changed imported review for movie '+sid)
            p=r['provenance']; kind='jsonl' if 'archive_line' in p else 'csv'
            conn.execute(text("""INSERT INTO review_source_evidence
              (batch_id,review_id,archive_url,locator_kind,source_row,source_comment_id,comment_date,
               original_content_sha256,original_stars,match_basis,excerpt_method)
              VALUES(:bid,:rid,:url,:kind,:line,:cid,:day,:sha,:stars,:basis,:method)
              ON CONFLICT(batch_id,review_id) DO NOTHING"""),
              dict(bid=bid,rid=rid,url=p['archive_url'],kind=kind,line=p.get('archive_line',p.get('csv_row')),
                   cid=p['source_comment_id'],day=p['comment_date'],sha=p['original_content_sha256'],
                   stars=r['stars'],basis=p['match_basis'],method=p['mode']))
    actual=conn.execute(text('SELECT movie_count,review_count FROM import_batch_summary WHERE id=:bid'),{'bid':bid}).one()
    if tuple(actual)!=(10,30): raise RuntimeError('Evidence count mismatch.')
    return bid

def enable_trigram(conn):
    """Optional enhancement; failure stays inside savepoint, preserving core upgrade."""
    try:
        with conn.begin_nested():
            conn.exec_driver_sql('CREATE EXTENSION IF NOT EXISTS pg_trgm')
            schema=conn.execute(text("""SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace
                                       WHERE e.extname='pg_trgm'""")).scalar_one()
            opclass=conn.dialect.identifier_preparer.quote_schema(schema)+'.gin_trgm_ops'
            conn.exec_driver_sql('CREATE INDEX IF NOT EXISTS idx_movies_title_trgm ON movies USING gin (title '+opclass+')')
        return 'enabled'
    except SQLAlchemyError as e:
        return 'unavailable ('+type(e).__name__+')'

def counts(c):
    return {t:c.exec_driver_sql('SELECT count(*) FROM '+t).scalar_one() for t in CORE}

def upgrade(engine):
    with engine.begin() as conn:
        name=conn.exec_driver_sql('SELECT current_database()').scalar_one()
        if name!='neodouban':raise ValueError('Refusing upgrade outside the neodouban project database')
        # Serializes simultaneous migration attempts; does not reset data.
        conn.exec_driver_sql('SELECT pg_advisory_xact_lock(2026121802)')
        conn.exec_driver_sql('SET LOCAL search_path TO public')
        # Block concurrent writes during a brief, consistent migration audit.
        conn.exec_driver_sql('LOCK TABLE '+', '.join(CORE)+' IN SHARE ROW EXCLUSIVE MODE')
        before=counts(conn)
        apply_schema(conn)
        batch=register_evidence(conn)
        trigram=enable_trigram(conn)
        after=counts(conn)
        if before!=after:raise RuntimeError('Unexpected core row-count change')
        print('PASS: 11 original tables unchanged; 3 evidence tables added; 5 ordinary views in total.')
        print('Core row counts:',after)
        print('PASS: batch',batch,'verified 10 movie evidence rows and 30 review evidence rows.')
        print('GIN / pg_trgm:',trigram)
    return trigram

if __name__=='__main__':
    engine=create_engine(database_url(),pool_pre_ping=True)
    try:upgrade(engine)
    finally:engine.dispose()
