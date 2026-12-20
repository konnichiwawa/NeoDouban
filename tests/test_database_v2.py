"""Extra PostgreSQL integration tests; uses original isolated-schema fixtures."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from scripts.upgrade_database import apply_schema,register_evidence,RAW
from scripts.clean_data import clean
from scripts.import_data import import_data

@pytest.fixture
def v2db(db):
    with db.begin() as c: apply_schema(c)
    return db

@pytest.fixture
def sourced(v2db):
    rows=json.loads(RAW.read_text(encoding='utf-8'))
    import_data(v2db,clean(rows))
    with v2db.begin() as c: register_evidence(c)
    return v2db

def scalar(db,stmt,**args):
    with db.connect() as c:return c.execute(text(stmt),args).scalar_one()

def add_users(db,n=5):
    with db.begin() as c:
        return [c.execute(text("INSERT INTO users(username,password_hash,nickname) VALUES(:u,'test-hash',:u) RETURNING id"),{'u':'v2_user_'+str(i)}).scalar_one() for i in range(n)]

def expect_error(db,stmt,**args):
    with pytest.raises(IntegrityError):
        with db.begin() as c:c.execute(text(stmt),args)

def test_v2_schema_objects(v2db):
    assert scalar(v2db,"SELECT count(*) FROM information_schema.tables WHERE table_schema=current_schema() AND table_type='BASE TABLE'")==14
    assert scalar(v2db,"SELECT count(*) FROM information_schema.views WHERE table_schema=current_schema()")==5

def test_v2_archive_all_fields(sourced):
    assert scalar(sourced,"SELECT count(*) FROM movies WHERE source_subject_id IS NOT NULL AND title<>'' AND release_year IS NOT NULL AND director<>'' AND synopsis<>'' AND source_rating IS NOT NULL")==10
    assert scalar(sourced,"SELECT count(DISTINCT m.id) FROM movies m JOIN movie_tags mt ON mt.movie_id=m.id WHERE m.source_subject_id IS NOT NULL")==10
    assert scalar(sourced,"SELECT count(*) FROM review_source_evidence e JOIN reviews r ON r.id=e.review_id JOIN ratings a ON a.user_id=r.user_id AND a.movie_id=r.movie_id WHERE a.stars=e.original_stars")==30

def test_v2_import_idempotence(sourced):
    with sourced.begin() as c:
        first=register_evidence(c); second=register_evidence(c)
        assert first==second
        assert tuple(c.exec_driver_sql('SELECT movie_count,review_count FROM import_batch_summary').one())==(10,30)
    assert scalar(sourced,'SELECT count(*) FROM import_batches')==1

def test_v2_source_fk(sourced):
    expect_error(sourced,'UPDATE review_source_evidence SET review_id=-1')

def test_v2_source_hash(sourced):
    expect_error(sourced,"UPDATE review_source_evidence SET original_content_sha256='bad'")

def test_v2_source_stars(sourced):
    expect_error(sourced,'UPDATE review_source_evidence SET original_stars=6')

def test_v2_source_locator(sourced):
    expect_error(sourced,"UPDATE review_source_evidence SET locator_kind='csv',source_comment_id=999")

def test_v2_source_locator_uniqueness(sourced):
    expect_error(sourced,"UPDATE review_source_evidence SET archive_url='https://example.invalid',source_row=1")

def test_v2_source_cascade(sourced):
    with sourced.begin() as c:
        rid=c.exec_driver_sql('SELECT min(review_id) FROM review_source_evidence').scalar_one()
        c.execute(text('DELETE FROM reviews WHERE id=:id'),{'id':rid})
    assert scalar(sourced,'SELECT count(*) FROM review_source_evidence')==29

def test_v2_review_owner_guard(v2db):
    a,b=add_users(v2db,2)
    with v2db.begin() as c:
        rid=c.execute(text("INSERT INTO reviews(user_id,movie_id,content) VALUES(:u,1,'a') RETURNING id"),{'u':a}).scalar_one()
        c.execute(text('INSERT INTO review_likes(user_id,review_id) VALUES(:b,:r)'),{'b':b,'r':rid})
    expect_error(v2db,'UPDATE reviews SET user_id=:b WHERE id=:r',b=b,r=rid)
    expect_error(v2db,'UPDATE reviews SET movie_id=2 WHERE id=:r',r=rid)
    with v2db.begin() as c:c.execute(text("UPDATE reviews SET content='edited' WHERE id=:r"),{'r':rid})
    assert scalar(v2db,'SELECT content FROM reviews WHERE id=:r',r=rid)=='edited'

def test_v2_full_star_distribution(v2db):
    u=add_users(v2db)
    def stats():
        with v2db.connect() as c:return tuple(c.exec_driver_sql('SELECT average_rating,rating_count,stars_1,stars_2,stars_3,stars_4,stars_5 FROM movie_rating_stats WHERE movie_id=1').one())
    assert stats()==(None,0,0,0,0,0,0)
    with v2db.begin() as c:
        for i,uid in enumerate(u,1):c.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,:s)'),{'u':uid,'s':i})
    assert stats()==(3,5,1,1,1,1,1)
    with v2db.begin() as c:c.execute(text('UPDATE ratings SET stars=5 WHERE user_id=:u AND movie_id=1'),{'u':u[0]})
    assert float(stats()[0])==3.8 and stats()[1:]==(5,0,1,1,1,2)
    with v2db.begin() as c:c.exec_driver_sql('DELETE FROM ratings WHERE movie_id=1')
    assert stats()==(None,0,0,0,0,0,0)

def test_v2_rating_origin(sourced):
    mid=scalar(sourced,"SELECT id FROM movies WHERE source_subject_id='1292052'")
    uid=add_users(sourced,1)[0]
    with sourced.begin() as c:c.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,:m,5)'),{'u':uid,'m':mid})
    with sourced.connect() as c:
        assert tuple(c.execute(text('SELECT imported_count,imported_average,local_count,local_average FROM movie_rating_origin_stats WHERE movie_id=:m'),{'m':mid}).one())==(3,4,1,5)

def test_v2_genre_ranking(v2db):
    uid=add_users(v2db,1)[0]
    with v2db.begin() as c:
        c.exec_driver_sql('INSERT INTO movie_tags VALUES(2,1)')
        for mid in (1,2):c.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,:m,5)'),{'u':uid,'m':mid})
        assert c.exec_driver_sql('SELECT genre_rank FROM genre_rating_rank WHERE tag_id=1 ORDER BY movie_id').scalars().all()==[1,1]
        c.exec_driver_sql('UPDATE ratings SET stars=3 WHERE movie_id=2')
        assert c.exec_driver_sql('SELECT genre_rank FROM genre_rating_rank WHERE tag_id=1 ORDER BY movie_id').scalars().all()==[1,2]

def test_v2_concurrent_rating(v2db):
    uid=add_users(v2db,1)[0]
    def write(s):
        with v2db.begin() as c:c.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,:s) ON CONFLICT(user_id,movie_id) DO UPDATE SET stars=excluded.stars'),{'u':uid,'s':s})
    with ThreadPoolExecutor(4) as pool:list(pool.map(write,[1,2,4,5]))
    assert scalar(v2db,'SELECT count(*) FROM ratings')==1
    assert scalar(v2db,'SELECT stars FROM ratings') in (1,2,4,5)
    assert scalar(v2db,'SELECT rating_count FROM movie_rating_stats WHERE movie_id=1')==1

def test_v2_concurrent_follow(v2db):
    a,b=add_users(v2db,2)
    def write(_):
        with v2db.begin() as c:c.execute(text('INSERT INTO follows(follower_id,followed_id) VALUES(:a,:b) ON CONFLICT DO NOTHING'),{'a':a,'b':b})
    with ThreadPoolExecutor(4) as pool:list(pool.map(write,range(4)))
    assert scalar(v2db,'SELECT count(*) FROM follows')==1

@pytest.mark.parametrize('level,expected',[('READ COMMITTED',5),('REPEATABLE READ',2)])
def test_v2_transaction_snapshots(v2db,level,expected):
    uid=add_users(v2db,1)[0]
    with v2db.begin() as c:c.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,2)'),{'u':uid})
    with v2db.connect().execution_options(isolation_level=level) as reader:
        with reader.begin():
            assert reader.exec_driver_sql('SELECT stars FROM ratings').scalar_one()==2
            with v2db.begin() as writer:writer.exec_driver_sql('UPDATE ratings SET stars=5')
            assert reader.exec_driver_sql('SELECT stars FROM ratings').scalar_one()==expected
    assert scalar(v2db,'SELECT stars FROM ratings')==5

def test_v2_materialized_refresh(v2db):
    uid=add_users(v2db,1)[0]
    with v2db.begin() as c:
        c.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,2)'),{'u':uid})
        c.exec_driver_sql('CREATE MATERIALIZED VIEW mv_test AS SELECT * FROM movie_rating_stats')
        c.exec_driver_sql('UPDATE ratings SET stars=5')
        assert c.exec_driver_sql('SELECT average_rating FROM movie_rating_stats WHERE movie_id=1').scalar_one()==5
        assert c.exec_driver_sql('SELECT average_rating FROM mv_test WHERE movie_id=1').scalar_one()==2
        c.exec_driver_sql('REFRESH MATERIALIZED VIEW mv_test')
        assert c.exec_driver_sql('SELECT average_rating FROM mv_test WHERE movie_id=1').scalar_one()==5

def test_v2_ddl_reapply(sourced):
    with sourced.begin() as c:apply_schema(c)
    assert scalar(sourced,'SELECT count(*) FROM review_source_evidence')==30

def test_v2_nonnull_and_range(v2db):
    uid=add_users(v2db,1)[0]
    expect_error(v2db,'INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,NULL)',u=uid)
    expect_error(v2db,'INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,0)',u=uid)

def test_v2_serializable_predicate_conflict(v2db):
    """A toy capacity=1 policy demonstrates why SERIALIZABLE needs retries."""
    from sqlalchemy.exc import DBAPIError
    a,b=add_users(v2db,2)
    with v2db.connect().execution_options(isolation_level='SERIALIZABLE') as left, v2db.connect().execution_options(isolation_level='SERIALIZABLE') as right:
        lt=left.begin(); rt=right.begin()
        failed=[]
        try:
            assert left.exec_driver_sql('SELECT count(*) FROM ratings WHERE movie_id=1').scalar_one()==0
            assert right.exec_driver_sql('SELECT count(*) FROM ratings WHERE movie_id=1').scalar_one()==0
            left.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,4)'),{'u':a})
            right.execute(text('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:u,1,5)'),{'u':b})
            for tx in (lt,rt):
                try:tx.commit()
                except DBAPIError as exc:
                    failed.append(exc.orig.sqlstate)
            assert failed==['40001']
        finally:
            if lt.is_active:lt.rollback()
            if rt.is_active:rt.rollback()
    assert scalar(v2db,'SELECT count(*) FROM ratings WHERE movie_id=1')==1

def test_v2_evidence_backfill_atomic(sourced,tmp_path):
    rows=json.loads(RAW.read_text(encoding='utf-8'))
    rows[-1]['reviews'][-1]['excerpt']+=' invalid test'
    invalid=tmp_path/'invalid.json'
    invalid.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    with pytest.raises(ValueError):
        with sourced.begin() as c:register_evidence(c,invalid)
    assert scalar(sourced,'SELECT count(*) FROM import_batches')==1
    assert scalar(sourced,'SELECT count(*) FROM movie_source_evidence')==10
    assert scalar(sourced,'SELECT count(*) FROM review_source_evidence')==30
