"""Transactional, repeatable import of documented public records, not fabricated ratings."""
import argparse,json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from sqlalchemy import create_engine,text
from app.config import database_url

def import_data(engine,records):
    with engine.begin() as conn:
        def run(q,**p): return conn.execute(text(q),p)
        for r in records:
            mid=run("""INSERT INTO movies(title,release_year,director,synopsis,source_subject_id,source_url,source_rating,source_fetched_at)
                VALUES(:title,:release_year,:director,:synopsis,:source_subject_id,:source_url,:source_rating,:source_fetched_at)
                ON CONFLICT(source_subject_id) DO UPDATE SET title=excluded.title,release_year=excluded.release_year,
                director=excluded.director,synopsis=COALESCE(NULLIF(excluded.synopsis,''),movies.synopsis),
                source_rating=excluded.source_rating,source_fetched_at=excluded.source_fetched_at RETURNING id""",
                **{k:r[k] for k in ('title','release_year','director','synopsis','source_subject_id','source_url','source_rating','source_fetched_at')}).scalar_one()
            for tag in r['tags']:
                tid=run('INSERT INTO tags(name) VALUES(:tag) ON CONFLICT(name) DO UPDATE SET name=excluded.name RETURNING id',tag=tag).scalar_one()
                run('INSERT INTO movie_tags(movie_id,tag_id) VALUES(:mid,:tid) ON CONFLICT DO NOTHING',mid=mid,tid=tid)
            for comment in r['reviews']:
                # Stable anonymous identity per source excerpt, no actual reviewer identity retained.
                digest=hashlib.sha256((r['source_subject_id']+'|'+comment['excerpt']+'|'+str(comment['stars'])).encode()).hexdigest()[:32]
                name='import_'+digest
                uid=run("""INSERT INTO users(username,password_hash,nickname,is_imported)
                   VALUES(:name,'!disabled','豆瓣匿名示例',true) ON CONFLICT(username) DO UPDATE SET username=excluded.username
                   WHERE users.is_imported RETURNING id""",name=name).scalar_one()
                run('INSERT INTO reviews(user_id,movie_id,content,source_url) VALUES(:uid,:mid,:c,:url) ON CONFLICT(user_id,movie_id) DO NOTHING',uid=uid,mid=mid,c=comment['excerpt'],url=r['source_url'])
                if comment['stars'] is not None:
                    run('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:uid,:mid,:s) ON CONFLICT DO NOTHING',uid=uid,mid=mid,s=comment['stars'])
        return {table:run(f'SELECT count(*) FROM {table}').scalar_one() for table in ('movies','tags','movie_tags','ratings','reviews')}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=ROOT/'data/processed/movies.json')
    args=p.parse_args();engine=create_engine(database_url(),pool_pre_ping=True)
    try:print(import_data(engine,json.loads(args.input.read_text(encoding='utf-8'))))
    finally:engine.dispose()
