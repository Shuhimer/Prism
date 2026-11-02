"""Read-only production preflight. Reports check names/statuses, never config values.

Run in a deployment-equivalent environment with runtime Secret injected. Default
is offline; --live permits bounded HTTPS GET and read-only S3/PostgreSQL checks.
No Kubernetes mutation, credentials creation, upload, or query-job submission.
"""
import argparse
import json
import os
from urllib.parse import urlsplit, parse_qs

REQUIRED = ('PRISM_DATABASE_URL','PRISM_BROKER_URL','PRISM_MODEL_SIGNING_KEY',
            'PRISM_PUBLIC_ORIGIN','PRISM_JWT_ISSUER','PRISM_JWT_AUDIENCE',
            'PRISM_JWKS_URL','PRISM_S3_BUCKET','AWS_DEFAULT_REGION')


def secure_url(value):
    try:
        p=urlsplit(value)
        return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password and not p.fragment and not p.query
    except ValueError: return False


def cors_allows(rules, origin):
    return any(origin in r.get('AllowedOrigins',[]) and 'PUT' in r.get('AllowedMethods',[])
               and ('*' in r.get('AllowedHeaders',[]) or 'content-type' in [h.lower() for h in r.get('AllowedHeaders',[])])
               for r in rules)


def run(env, live=False):
    checks=[]
    def add(name,status,detail): checks.append({'check':name,'status':status,'detail':detail})
    for key in REQUIRED:
        add('config.'+key,'pass' if env.get(key) else 'blocked','present' if env.get(key) else 'not configured')
    # These values are inspected in memory only. Never emit URL, exception, SDK
    # response, token, Secret contents, signing-key length, or connection strings.
    for key in ('PRISM_PUBLIC_ORIGIN','PRISM_JWT_ISSUER','PRISM_JWKS_URL'):
        if env.get(key): add('tls.'+key,'pass' if secure_url(env[key]) else 'fail','HTTPS without embedded credentials/query required')
    dburl=env.get('PRISM_DATABASE_URL','')
    if dburl:
        add('tls.postgres-config','pass' if parse_qs(urlsplit(dburl).query).get('sslmode')==['verify-full'] else 'fail','sslmode=verify-full required')
    if env.get('PRISM_BROKER_URL'):
        add('tls.broker-config','pass' if urlsplit(env['PRISM_BROKER_URL']).scheme=='amqps' else 'fail','amqps required; CA verification must also be configured')
    for key in ('PRISM_S3_ENDPOINT','PRISM_S3_PUBLIC_ENDPOINT'):
        if env.get(key): add('tls.'+key,'pass' if secure_url(env[key]) else 'fail','HTTPS endpoint required')
    network_names=['https.jwks','https.readiness','https.anonymous-denied','s3.bucket','s3.versioning','s3.encryption','postgres.read-only']
    direct=env.get('PRISM_DIRECT_UPLOAD_ENABLED','false').lower()=='true'
    if direct: network_names.append('s3.cors')
    if not live:
        for name in network_names: add(name,'blocked','offline mode; rerun --live in deployment network')
        return checks
    def probe(name, action):
        try:
            ok=action()
            add(name,'pass' if ok else 'fail','read-only check satisfied' if ok else 'policy or response check failed')
        except Exception:
            add(name,'blocked','unavailable or permission denied; inspect privately in deployment environment')
    import httpx
    with httpx.Client(timeout=10,follow_redirects=False,verify=True) as client:
        def get_json(url):
            with client.stream('GET',url,headers={'Accept':'application/json'}) as response:
                response.raise_for_status();body=bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body)>1024*1024: raise ValueError('response limit')
                return json.loads(body)
        jwks_url=env.get('PRISM_JWKS_URL','')
        if secure_url(jwks_url):
            def valid_jwks():
                import jwt
                keys=get_json(jwks_url).get('keys',[])
                return bool(keys) and any(jwt.PyJWK.from_dict(k).algorithm_name in {'RS256','ES256'} for k in keys if k.get('use','sig')=='sig')
            probe('https.jwks',valid_jwks)
        else: add('https.jwks','blocked','valid HTTPS JWKS URL required')
        origin=env.get('PRISM_PUBLIC_ORIGIN','').rstrip('/')
        if secure_url(origin):
            probe('https.readiness',lambda: client.get(origin+'/api/ready').status_code==200)
            probe('https.anonymous-denied',lambda: client.get(origin+'/api/datasets').status_code==401)
        else:
            for name in ('https.readiness','https.anonymous-denied'): add(name,'blocked','valid HTTPS origin required')
    if env.get('PRISM_S3_BUCKET'):
        import boto3
        from botocore.config import Config
        options={'config':Config(connect_timeout=5,read_timeout=10,retries={'max_attempts':1},s3={'addressing_style':env.get('PRISM_S3_ADDRESSING_STYLE','auto')}),'region_name':env.get('AWS_DEFAULT_REGION')}
        if env.get('PRISM_S3_ENDPOINT'): options['endpoint_url']=env['PRISM_S3_ENDPOINT']
        if options.get('endpoint_url') and not secure_url(options['endpoint_url']):
            for name in network_names:
                if name.startswith('s3.'): add(name,'blocked','valid HTTPS S3 endpoint required')
        else:
            s3=boto3.client('s3',**options);bucket=env['PRISM_S3_BUCKET']
            probe('s3.bucket',lambda: s3.head_bucket(Bucket=bucket)['ResponseMetadata']['HTTPStatusCode']==200)
            probe('s3.versioning',lambda: s3.get_bucket_versioning(Bucket=bucket).get('Status')=='Enabled')
            probe('s3.encryption',lambda: bool(s3.get_bucket_encryption(Bucket=bucket).get('ServerSideEncryptionConfiguration',{}).get('Rules')))
            if direct: probe('s3.cors',lambda: cors_allows(s3.get_bucket_cors(Bucket=bucket).get('CORSRules',[]),env.get('PRISM_PUBLIC_ORIGIN','')))
    else:
        for name in network_names:
            if name.startswith('s3.'): add(name,'blocked','bucket configuration required')
    if dburl and parse_qs(urlsplit(dburl).query).get('sslmode')==['verify-full']:
        def database():
            import psycopg
            with psycopg.connect(dburl,connect_timeout=5,options='-c default_transaction_read_only=on -c statement_timeout=5000') as conn:
                return conn.execute('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()').fetchone()==(True,) and conn.execute('SELECT version FROM prism_schema WHERE version=3').fetchone()==(3,)
        probe('postgres.read-only',database)
    else: add('postgres.read-only','blocked','TLS-verified database configuration required')
    return checks


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--live',action='store_true');args=parser.parse_args()
    try: checks=run(os.environ,args.live)
    except Exception: checks=[{'check':'preflight','status':'blocked','detail':'configuration or SDK initialization unavailable; inspect privately'}]
    print(json.dumps({'mode':'live-read-only' if args.live else 'offline','checks':checks,'scope':'No deployment approval; authenticated role tests, browser CORS, broker CA verification, HA and restore drill require operator acceptance.'},indent=2))
    return 1 if any(c['status']=='fail' for c in checks) else 2 if any(c['status']=='blocked' for c in checks) else 0


if __name__=='__main__': raise SystemExit(main())
