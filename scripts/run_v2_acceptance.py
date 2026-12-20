"""One command for local migration, read-only SQL audit, full tests, and isolated benchmark."""
import os,sys,subprocess
from pathlib import Path
from sqlalchemy import create_engine,text
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.config import database_url

def run_logged(args,path,env):
    print('Running:', ' '.join(str(s) for s in args[1:]),flush=True)
    with path.open('w',encoding='utf-8') as out:
        p=subprocess.run([str(s) for s in args],cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT)
    if p.returncode:
        print(path.read_text(encoding='utf-8',errors='replace')[-8000:])
        raise RuntimeError('Failed; full output: '+str(path))
    print('PASS:',path.relative_to(ROOT),flush=True)

def main():
    url=database_url()
    if url.database!='neodouban':raise ValueError('Expected .env DB_NAME=neodouban')
    test=url.set(database='neodouban_test')
    e=create_engine(test,pool_pre_ping=True)
    try:
        with e.connect() as c:
            if c.exec_driver_sql('SELECT current_database()').scalar_one()!='neodouban_test':
                raise RuntimeError('Wrong database')
            if c.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")).scalar_one():
                raise RuntimeError('The test database public schema must have no business tables. No tables have been deleted.')
    finally:e.dispose()
    env={**os.environ,'PYTHONUTF8':'1','PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1',
         'NEODOUBAN_TEST_URL':test.render_as_string(hide_password=False)}
    result=ROOT/'results';result.mkdir(exist_ok=True)
    run_logged([sys.executable,'scripts/upgrade_database.py'],result/'v2_local_migration.txt',env)
    print((result/'v2_local_migration.txt').read_text(encoding='utf-8',errors='replace'))
    run_logged([sys.executable,'scripts/query_database_v2.py'],result/'v2_local_query_audit.json',env)
    run_logged([sys.executable,'-m','pytest','-v','--junitxml=results/v2_local_test_results.xml'],result/'v2_local_test_results.txt',env)
    print((result/'v2_local_test_results.txt').read_text(encoding='utf-8',errors='replace').splitlines()[-1])
    run_logged([sys.executable,'scripts/benchmark_database_v2.py'],result/'v2_local_benchmark.json',env)
    import json
    bench=json.loads((result/'v2_local_benchmark.json').read_text(encoding='utf-8'))
    print('Trigram benchmark:',bench['trigram_status'])
    for r in bench['ratings']: print(f"Rating rows {r['rows']}: median {r['before']['median_ms']} -> {r['after']['median_ms']} ms")
    print('PASS: local migration, query audit, automated tests and isolated benchmark all completed.')
if __name__=='__main__':main()
