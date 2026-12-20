"""Reproduce native PostgreSQL TCP verification in a disposable Linux cluster.
Optional dependency: pip install pgserver. No root privileges or existing DB needed."""
import os,subprocess,sys,tempfile,socket
from pathlib import Path
from pgserver._commands import POSTGRES_BIN_PATH
ROOT=Path(__file__).resolve().parents[1]
def run(args,env=None,out=None):
    subprocess.run([str(a) for a in args],cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT if out else None,check=True)
def main():
    with tempfile.TemporaryDirectory(prefix='neo-verify-') as tmp:
        d=Path(tmp)/'pg';d.mkdir()
        with socket.socket(socket.AF_INET) as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        bin=Path(POSTGRES_BIN_PATH)
        run([bin/'initdb','-D',d,'-U','tester','-A','trust','--no-locale','-E','UTF8'])
        run([bin/'pg_ctl','-D',d,'-l',Path(tmp)/'server.log','-o',f"-h 127.0.0.1 -p {port} -k ''",'start'])
        try:
            for db in ('neodouban','neodouban_test'):
                run([bin/'createdb','-h','127.0.0.1','-p',str(port),'-U','tester',db])
            env={**os.environ,'DB_USER':'tester','DB_PASSWORD':'','DB_NAME':'neodouban','DB_HOST':'127.0.0.1','DB_PORT':str(port),
                 'NEODOUBAN_TEST_URL':f'postgresql+psycopg://tester@127.0.0.1:{port}/neodouban_test','PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1'}
            for path in ('check_db.py','init_db.py','import_data.py','import_data.py'):
                run([sys.executable,'scripts/'+path],env)
            run([sys.executable,'-m','pytest','-v'],env)
            run([sys.executable,'scripts/benchmark_indexes.py'],env)
        finally:run([bin/'pg_ctl','-D',d,'stop','-m','fast'])
if __name__=='__main__':main()
