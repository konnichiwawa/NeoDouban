import os,tempfile
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from app import create_app
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture(scope='session')
def engine():
    url=os.getenv('NEODOUBAN_TEST_URL')
    server=None
    if not url:
        try: import pgserver
        except ImportError: pytest.fail('Set NEODOUBAN_TEST_URL to a dedicated empty PostgreSQL test database, or install pgserver on Linux')
        folder=tempfile.TemporaryDirectory(prefix='neodouban_pg_')
        server=pgserver.get_server(folder.name,cleanup_mode='stop')
        url=server.get_uri().replace('postgresql://','postgresql+psycopg://',1)
    e=create_engine(url,pool_pre_ping=True)
    with e.connect() as c:
        name=c.exec_driver_sql('SELECT current_database()').scalar_one()
        if server is None and not name.endswith('_test'): pytest.fail('Test database name must end with _test')
        if c.exec_driver_sql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'").scalar_one(): pytest.fail('Test database must be empty (will not delete existing tables)')
    yield e
    e.dispose()
    if server is not None: server.cleanup();folder.cleanup()
@pytest.fixture
def db(engine):
    # each test uses private schema, only dropped after testing.
    import uuid
    schema='t_'+uuid.uuid4().hex
    with engine.begin() as c:c.exec_driver_sql('CREATE SCHEMA '+schema)
    e=create_engine(engine.url,connect_args={'options':f'-c search_path={schema}'})
    with e.begin() as c:
        for name in ('schema.sql','indexes.sql','views.sql'):
            c.exec_driver_sql((ROOT/'database'/name).read_text(encoding='utf-8'), execution_options={'no_parameters':True})
        # Run all original regression cases against the upgraded schema as well.
        from scripts.upgrade_database import apply_schema
        apply_schema(c)
        c.exec_driver_sql("INSERT INTO movies(title,release_year,director,synopsis) VALUES('测试电影甲',2020,'测试导演','测试简介'),('测试电影乙',2021,'测试导演','测试简介')")
        c.exec_driver_sql("INSERT INTO tags(name) VALUES('剧情'),('科幻'); INSERT INTO movie_tags VALUES(1,1),(2,2)")
    yield e
    e.dispose()
    with engine.begin() as c:c.exec_driver_sql('DROP SCHEMA '+schema+' CASCADE')
@pytest.fixture
def app(db):return create_app(db,{'TESTING':True,'SECRET_KEY':'test-only-secret'})
@pytest.fixture
def client(app):return app.test_client()
