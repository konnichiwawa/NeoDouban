"""Read-only examples of source segregation, CTE and window ranking, no credentials printed."""
import json,sys
from pathlib import Path
from sqlalchemy import create_engine,text
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.config import database_url
QUERIES={
    'database_objects':"""SELECT
        (SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE') AS tables,
        (SELECT count(*) FROM information_schema.views WHERE table_schema='public') AS views,
        (SELECT count(*) FROM pg_indexes WHERE schemaname='public' AND tablename='movies' AND indexname='idx_movies_title_trgm') AS title_gin""",
    'registered_batches':"""SELECT id,dataset_name,dataset_sha256,movie_count,review_count FROM import_batch_summary ORDER BY id""",
    'origin_comparison':"""SELECT m.title,m.source_rating,s.average_rating,s.rating_count,o.imported_count,
        o.imported_average,o.local_count,o.local_average FROM movies m JOIN movie_rating_stats s ON s.movie_id=m.id
        JOIN movie_rating_origin_stats o ON o.movie_id=m.id ORDER BY m.id""",
    'genre_top3':"""WITH ranked AS (SELECT * FROM genre_rating_rank)
        SELECT tag_name,title,average_rating,rating_count,genre_rank FROM ranked WHERE genre_rank<=3
        ORDER BY tag_name,genre_rank,movie_id""",
    'source_match_quality':"""SELECT locator_kind,count(*) AS evidence_count,count(source_comment_id) AS comment_ids
        FROM review_source_evidence GROUP BY locator_kind ORDER BY locator_kind""",
    'rating_invariants':"""SELECT count(*) AS inconsistent_movies FROM movie_rating_stats s
        JOIN movie_rating_origin_stats o ON o.movie_id=s.movie_id
        WHERE s.rating_count<>s.stars_1+s.stars_2+s.stars_3+s.stars_4+s.stars_5
        OR s.rating_count<>o.imported_count+o.local_count"""
}
def main():
    e=create_engine(database_url(),pool_pre_ping=True)
    try:
        with e.connect() as c:
            with c.begin():
                c.exec_driver_sql('SET TRANSACTION READ ONLY')
                c.exec_driver_sql('SET LOCAL search_path TO public')
                result={k:[dict(r) for r in c.execute(text(q)).mappings()] for k,q in QUERIES.items()}
        assert result['rating_invariants'][0]['inconsistent_movies']==0
        print(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    finally:e.dispose()
if __name__=='__main__':main()
