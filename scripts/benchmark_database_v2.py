"""Reproducible experiments in private temporary schema of dedicated *_test database."""
import json, os, statistics, time, uuid, sys
from pathlib import Path
from sqlalchemy import create_engine,text
from sqlalchemy.exc import SQLAlchemyError
ROOT=Path(__file__).resolve().parents[1]
def explain(c,q,args=None):
    plan=c.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+q),args or {}).scalar_one()[0]
    return plan
def nodes(p):
    return [p['Node Type']]+[k for child in p.get('Plans',[]) for k in nodes(child)]
def measure(c,q,args=None,repeats=7):
    explain(c,q,args) # warmup
    plans=[explain(c,q,args) for _ in range(repeats)]
    t=[p['Execution Time'] for p in plans]
    return dict(median_ms=statistics.median(t),all_ms=t,plan_nodes=nodes(plans[-1]['Plan']),last_plan=plans[-1])
def timed(c,stmt):
    start=time.perf_counter();c.exec_driver_sql(stmt)
    return round((time.perf_counter()-start)*1000,3)
def run(engine):
    schema='bench_v2_'+uuid.uuid4().hex
    output={'synthetic_only':True,'repetitions':7,'ratings':[],'title_search':[]}
    with engine.begin() as c:
        name=c.exec_driver_sql('SELECT current_database()').scalar_one()
        if not name.endswith('_test'):raise ValueError('Must use dedicated *_test database')
        output['version']=c.exec_driver_sql('SELECT version()').scalar_one()
        output['lc_ctype'],output['lc_collate']=c.exec_driver_sql('SELECT datctype,datcollate FROM pg_database WHERE datname=current_database()').one()
        c.exec_driver_sql('CREATE SCHEMA '+schema)
    try:
        with engine.begin() as c:
            c.exec_driver_sql('SET LOCAL search_path TO '+schema+',public')
            c.exec_driver_sql('CREATE TABLE synthetic_ratings(user_id bigint,movie_id bigint,stars smallint)')
            q='SELECT avg(stars),count(*) FROM synthetic_ratings WHERE movie_id=1234'
            for n in (20000,200000):
                c.exec_driver_sql('TRUNCATE synthetic_ratings')
                c.execute(text('INSERT INTO synthetic_ratings SELECT i,mod(i,5000),(mod(i,5)+1)::smallint FROM generate_series(1,:n) i'),{'n':n})
                c.exec_driver_sql('ANALYZE synthetic_ratings')
                expected=tuple(c.exec_driver_sql(q).one())
                before=measure(c,q)
                c.exec_driver_sql('CREATE INDEX syn_rating_movie ON synthetic_ratings(movie_id)')
                c.exec_driver_sql('ANALYZE synthetic_ratings')
                after=measure(c,q)
                assert tuple(c.exec_driver_sql(q).one())==expected
                output['ratings'].append(dict(rows=n,matches=expected[1],before=before,after=after))
                c.exec_driver_sql('DROP INDEX syn_rating_movie')
            c.exec_driver_sql('CREATE TABLE synthetic_titles(id bigint PRIMARY KEY,title text NOT NULL)')
            opclass=None
            try:
                # Install in public only if available and user authorized; rollback after lab if newly created.
                with c.begin_nested():
                    c.exec_driver_sql('CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public')
                    ns=c.exec_driver_sql("SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname='pg_trgm'").scalar_one()
                    opclass=c.dialect.identifier_preparer.quote_schema(ns)+'.gin_trgm_ops'
            except SQLAlchemyError as e:output['trigram_status']='Unavailable: '+type(e).__name__
            if opclass:
                output['trigram_status']='Available'
                # Show the tokenization responsible for different locale-dependent plans.
                output['trigram_examples']={word:c.execute(text('SELECT '+c.dialect.identifier_preparer.quote_schema(ns)+'.show_trgm(:word)'),{'word':word}).scalar_one() for word in ('interstellar','星际穿越','星际')}
            q='SELECT count(*) FROM synthetic_titles WHERE title ILIKE :pattern'
            for n in (30000,100000):
                c.exec_driver_sql('TRUNCATE synthetic_titles')
                c.execute(text("""INSERT INTO synthetic_titles
                   SELECT i,CASE WHEN mod(i,1000)=0 THEN '星际穿越 interstellar '||i
                                WHEN mod(i,5)=0 THEN '星际探索 space '||i ELSE '电影 title '||i END
                   FROM generate_series(1,:n) i"""),{'n':n})
                c.exec_driver_sql('ANALYZE synthetic_titles')
                patterns=['%interstellar%','%星际穿越%','%星际%']
                cases=[]
                for p in patterns:
                    args={'pattern':p}
                    cases.append(dict(pattern=p,matches=c.execute(text(q),args).scalar_one(),no_index=measure(c,q,args)))
                c.exec_driver_sql('CREATE INDEX syn_title_btree ON synthetic_titles(title)')
                c.exec_driver_sql('ANALYZE synthetic_titles')
                for case in cases:case['btree']=measure(c,q,{'pattern':case['pattern']})
                if opclass:
                    try:
                        with c.begin_nested():
                            c.exec_driver_sql('CREATE INDEX syn_title_gin ON synthetic_titles USING gin(title '+opclass+')')
                            c.exec_driver_sql('ANALYZE synthetic_titles')
                            for case in cases:
                                args={'pattern':case['pattern']}
                                assert c.execute(text(q),args).scalar_one()==case['matches']
                                case['gin']=measure(c,q,args)
                            c.exec_driver_sql('DROP INDEX syn_title_gin')
                    except SQLAlchemyError as e:output['trigram_status']='Index/experiment unavailable: '+type(e).__name__
                c.exec_driver_sql('DROP INDEX syn_title_btree')
                output['title_search'].append(dict(rows=n,cases=cases))
            c.exec_driver_sql('CREATE VIEW live_stats AS SELECT movie_id,avg(stars) AS avg_stars,count(*) AS n FROM synthetic_ratings GROUP BY movie_id')
            c.exec_driver_sql('CREATE MATERIALIZED VIEW cached_stats AS SELECT * FROM live_stats')
            output['view_comparison']={'rows':200000,
                'live':measure(c,'SELECT * FROM live_stats'),
                'materialized':measure(c,'SELECT * FROM cached_stats')}
            before=c.exec_driver_sql('SELECT avg_stars FROM cached_stats WHERE movie_id=1234').scalar_one()
            c.exec_driver_sql('UPDATE synthetic_ratings SET stars=1 WHERE movie_id=1234')
            live=c.exec_driver_sql('SELECT avg_stars FROM live_stats WHERE movie_id=1234').scalar_one()
            stale=c.exec_driver_sql('SELECT avg_stars FROM cached_stats WHERE movie_id=1234').scalar_one()
            assert live!=stale and stale==before
            refresh_ms=timed(c,'REFRESH MATERIALIZED VIEW cached_stats')
            refreshed=c.exec_driver_sql('SELECT avg_stars FROM cached_stats WHERE movie_id=1234').scalar_one()
            assert refreshed==live
            output['view_comparison'].update(before=float(before),live_after_update=float(live),
                cached_before_refresh=float(stale),cached_after_refresh=float(refreshed),refresh_ms=refresh_ms)
            # Roll back all experimental writes and optional extension creation.
            c.rollback()
    finally:
        with engine.begin() as c:c.exec_driver_sql('DROP SCHEMA '+schema+' CASCADE')
    return output
if __name__=='__main__':
    e=create_engine(os.environ['NEODOUBAN_TEST_URL'])
    try:
        result=run(e)
        print(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    finally:e.dispose()
