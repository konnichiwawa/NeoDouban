from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import database_url
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    engine = create_engine(database_url())
    try:
        with engine.begin() as conn:
            name = conn.execute(text('SELECT current_database()')).scalar_one()
            if name in ('postgres', 'template0', 'template1'):
                raise RuntimeError('Refusing to initialize a maintenance database.')
            exists = conn.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar_one()
            if exists:
                raise RuntimeError('users table already exists; use a new database or review migration manually.')
            # Driver executes trusted local SQL with no bound parameters; each file is a SQL batch.
            for file in ('schema.sql', 'indexes.sql', 'views.sql'):
                sql = (ROOT / 'database' / file).read_text(encoding='utf-8')
                conn.exec_driver_sql(sql, execution_options={"no_parameters": True})
            tables = conn.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' AND table_name IN ('users','movies','tags','movie_tags','ratings','reviews','watch_status','collections','collection_items','review_likes','follows')")).scalar_one()
            if tables != 11:
                raise RuntimeError(f'Expected 11 tables, got {tables}')
        print('PASS: initialized 11 core tables, indexes and views in', name)
    except (SQLAlchemyError, RuntimeError) as exc:
        # Avoid dumping connection details or secrets.
        print('FAIL: initialization rolled back. Error type:', type(exc).__name__)
        if isinstance(exc, RuntimeError):
            print(str(exc))
        sys.exit(1)
    finally:
        engine.dispose()
