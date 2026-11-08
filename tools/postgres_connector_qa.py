"""Run real PostgreSQL + UI acceptance in disposable local services; clean up both.

Requires Docker on the local socket, built frontend, psycopg and Playwright.
Does not use deployment credentials or an existing database.
"""
import argparse,json,os,secrets,socket,subprocess,sys,tempfile,time,uuid
from pathlib import Path
import httpx,psycopg
from psycopg import sql

ROOT=Path(__file__).resolve().parents[1]
def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'.tools/acceptance/postgres-connector')
    parser.add_argument('--incremental-test',action='store_true',help='Also run the opt-in PostgreSQL append/reconciliation regression')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    if not (ROOT/'frontend/dist/index.html').exists():parser.error('Run npm run build --prefix frontend first')
    docker_env={key:value for key,value in os.environ.items() if key not in {'DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH'}}
    docker=['docker','--host=unix:///var/run/docker.sock']
    subprocess.run(docker+['info','--format','{{.ServerVersion}}'],env=docker_env,check=True,stdout=subprocess.DEVNULL)
    name='prism-postgres-qa-'+uuid.uuid4().hex[:10]
    db_port,api_port=free_port(),free_port()
    api=None;created=False
    with tempfile.TemporaryDirectory(prefix='prism-pg-qa-') as directory:
        root=Path(directory);password=secrets.token_urlsafe(24);reader_password=secrets.token_urlsafe(24)
        env_file=root/'postgres.env';env_file.write_text(f'POSTGRES_DB=prism_qa\nPOSTGRES_USER=postgres\nPOSTGRES_PASSWORD={password}\n');env_file.chmod(0o600)
        reader=root/'reader.json';reader.write_text(json.dumps({'dsn':f'postgresql://prism_reader:{reader_password}@127.0.0.1:{db_port}/prism_qa'}));reader.chmod(0o600)
        try:
            subprocess.run(docker+['run','--detach','--rm','--name',name,'--memory','512m','--cpus','1','--publish',f'127.0.0.1:{db_port}:5432','--tmpfs','/var/lib/postgresql/data','--env-file',str(env_file),'postgres:17-alpine'],env=docker_env,check=True,stdout=subprocess.DEVNULL)
            created=True
            for _ in range(300):
                try:
                    connection=psycopg.connect(host='127.0.0.1',port=db_port,dbname='prism_qa',user='postgres',password=password,autocommit=True,connect_timeout=1);break
                except psycopg.OperationalError:time.sleep(.1)
            else:raise RuntimeError('QA PostgreSQL did not start')
            with connection:
                connection.execute(sql.SQL('CREATE ROLE prism_reader LOGIN PASSWORD {}').format(sql.Literal(reader_password)))
                connection.execute("CREATE TABLE orders AS SELECT i::bigint AS order_id, timestamptz '2026-01-01 00:00:00+00' + i * interval '1 hour' AS ordered_at, (date '2026-01-01' + (i % 90)::int) AS order_date, (ARRAY['Seoul','Tokyo','Berlin','Madrid'])[1+i%4] AS region, (100 + i%1000*1.25)::double precision AS revenue, (i%5=0) AS priority, CASE WHEN i%10=0 THEN NULL ELSE (i%17)::numeric(12,2) END AS discount, CASE WHEN i%11=0 THEN NULL ELSE 'order '||i END AS note FROM generate_series(1,12000) AS i")
                connection.execute('GRANT USAGE ON SCHEMA public TO prism_reader')
                connection.execute('GRANT SELECT ON orders TO prism_reader')
            if args.incremental_test:
                test_env={**os.environ,'PRISM_TEST_DATABASE_URL':f'postgresql://postgres:{password}@127.0.0.1:{db_port}/prism_qa'}
                subprocess.run([sys.executable,'-m','pytest','backend/tests/data/test_incremental_sources.py','-k','postgres','-q'],cwd=ROOT,env=test_env,check=True)
            with (args.output/'api.log').open('w') as log:
                env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(root/'data'),'PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
                api=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--host','127.0.0.1','--port',str(api_port)],cwd=ROOT,env=env,stdout=log,stderr=log)
                url=f'http://127.0.0.1:{api_port}'
                with httpx.Client(trust_env=False,timeout=2) as client:
                    for _ in range(200):
                        if api.poll() is not None:raise RuntimeError('Disposable QA API failed to start')
                        try:
                            if client.get(url+'/api/ready').is_success:break
                        except httpx.HTTPError:pass
                        time.sleep(.1)
                    else:raise RuntimeError('QA API did not become ready')
                subprocess.run([sys.executable,str(ROOT/'tools/postgres_connector_acceptance.py'),'--url',url,'--reader-file',str(reader),'--admin-env-file',str(env_file),'--output',str(args.output)],cwd=ROOT,check=True,env=env)
        finally:
            if api:
                api.terminate()
                try:api.wait(timeout=10)
                except subprocess.TimeoutExpired:api.kill();api.wait()
            if created:subprocess.run(docker+['stop','-t','5',name],env=docker_env,check=True,stdout=subprocess.DEVNULL)
    print('Disposable QA API and PostgreSQL removed; results:',args.output)

if __name__=='__main__':main()
