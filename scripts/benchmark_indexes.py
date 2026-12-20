"""Isolated synthetic EXPLAIN experiment; never adds rows to the real example database."""
import os,uuid
from sqlalchemy import create_engine
def main():
    url=os.environ['NEODOUBAN_TEST_URL']
    e=create_engine(url)
    schema='bench_'+uuid.uuid4().hex
    with e.begin() as c:
        name=c.exec_driver_sql('SELECT current_database()').scalar_one()
        if not name.endswith('_test'):raise RuntimeError('Use dedicated *_test database')
        c.exec_driver_sql('CREATE SCHEMA '+schema)
    try:
        with e.begin() as c:
            c.exec_driver_sql('SET LOCAL search_path TO '+schema)
            c.exec_driver_sql('CREATE TABLE synthetic_ratings(user_id bigint, movie_id bigint, stars smallint)')
            c.exec_driver_sql('INSERT INTO synthetic_ratings SELECT i, mod(i,5000), (mod(i,5) + 1)::smallint FROM generate_series(1,200000) i')
            c.exec_driver_sql('ANALYZE synthetic_ratings')
            q='EXPLAIN (ANALYZE, BUFFERS) SELECT avg(stars),count(*) FROM synthetic_ratings WHERE movie_id=1234'
            print('Synthetic rows=200000; movie_id=1234; before index:')
            for row in c.exec_driver_sql(q):print(row[0])
            c.exec_driver_sql('CREATE INDEX synthetic_movie_idx ON synthetic_ratings(movie_id)')
            c.exec_driver_sql('ANALYZE synthetic_ratings')
            print('\nAfter B-tree index:')
            for row in c.exec_driver_sql(q):print(row[0])
    finally:
        with e.begin() as c:c.exec_driver_sql('DROP SCHEMA '+schema+' CASCADE')
        e.dispose()
if __name__=='__main__':main()
