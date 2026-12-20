from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import database_url
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

if __name__ == '__main__':
    engine = create_engine(database_url())
    try:
        with engine.connect() as conn:
            db, version = conn.execute(text('SELECT current_database(), version()')).one()
            print('PASS: Connected to', db)
            print(version)
    except SQLAlchemyError:
        print('FAIL: Check PostgreSQL service, database name, username and password. No secrets printed.')
        sys.exit(1)
    finally:
        engine.dispose()
