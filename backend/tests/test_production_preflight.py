import importlib.util
import json
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('preflight',Path(__file__).resolve().parents[2]/'tools/production_preflight.py')
preflight=importlib.util.module_from_spec(spec);spec.loader.exec_module(preflight)


def configured():
    return {'PRISM_DATABASE_URL':'postgresql://user:SECRET_NEVER_OUTPUT@db/prism?sslmode=verify-full',
            'PRISM_BROKER_URL':'amqps://user:SECRET_NEVER_OUTPUT@broker',
            'PRISM_MODEL_SIGNING_KEY':'SECRET_NEVER_OUTPUT',
            'PRISM_PUBLIC_ORIGIN':'https://app.example.com','PRISM_JWT_ISSUER':'https://id.example.com',
            'PRISM_JWT_AUDIENCE':'prism','PRISM_JWKS_URL':'https://id.example.com/jwks',
            'PRISM_S3_BUCKET':'private-bucket','AWS_DEFAULT_REGION':'us-east-1'}


def test_offline_never_connects_or_exposes_configuration(monkeypatch):
    import httpx,boto3
    monkeypatch.setattr(httpx,'Client',lambda **_: pytest.fail('offline network access'))
    monkeypatch.setattr(boto3,'client',lambda *a,**k: pytest.fail('offline S3 access'))
    result=preflight.run(configured())
    assert not any(c['status']=='fail' for c in result)
    assert any(c['status']=='blocked' for c in result)
    serialized=json.dumps(result)
    for sensitive in ('SECRET_NEVER_OUTPUT','private-bucket','db/prism','app.example.com'): assert sensitive not in serialized


def test_insecure_configuration_and_missing_secret_are_not_passed():
    env=configured();del env['PRISM_MODEL_SIGNING_KEY']
    env['PRISM_DATABASE_URL']='postgresql://db/prism?sslmode=require'
    env['PRISM_BROKER_URL']='amqp://broker';env['PRISM_JWKS_URL']='http://id/jwks'
    result={r['check']:r['status'] for r in preflight.run(env)}
    assert result['config.PRISM_MODEL_SIGNING_KEY']=='blocked'
    assert result['tls.postgres-config']==result['tls.broker-config']==result['tls.PRISM_JWKS_URL']=='fail'


def test_cors_requires_exact_origin_and_put_headers():
    origin='https://app.example.com'
    assert preflight.cors_allows([{'AllowedOrigins':[origin],'AllowedMethods':['PUT'],'AllowedHeaders':['*']}],origin)
    assert not preflight.cors_allows([{'AllowedOrigins':['*'],'AllowedMethods':['PUT'],'AllowedHeaders':['*']}],origin)
    assert not preflight.cors_allows([{'AllowedOrigins':[origin],'AllowedMethods':['GET'],'AllowedHeaders':['*']}],origin)


@pytest.mark.parametrize('url',['http://app.example.com','https://user:password@app.example.com','https://app.example.com?token=secret','https://app.example.com#fragment'])
def test_rejects_insecure_or_credential_bearing_https_urls(url):
    assert not preflight.secure_url(url)


def test_live_checks_use_read_only_clients_and_redact_errors(monkeypatch):
    import httpx,boto3,psycopg,jwt
    from types import SimpleNamespace
    calls=[]
    class Client:
        def __init__(self,**kwargs): assert kwargs['verify'] and not kwargs['follow_redirects']
        def __enter__(self): return self
        def __exit__(self,*_): pass
        def stream(self,method,url,**kwargs):
            assert method=='GET'
            class Response:
                def __enter__(self): return self
                def __exit__(self,*_): pass
                def raise_for_status(self): pass
                def iter_bytes(self): yield b'{"keys":[{"kty":"RSA","kid":"test"}]}'
            return Response()
        def get(self,url): return SimpleNamespace(status_code=401 if url.endswith('/datasets') else 200)
    class S3:
        def head_bucket(self,**_): calls.append('head');return {'ResponseMetadata':{'HTTPStatusCode':200}}
        def get_bucket_versioning(self,**_): return {'Status':'Enabled'}
        def get_bucket_encryption(self,**_): raise RuntimeError('SECRET_NEVER_OUTPUT')
        def get_bucket_cors(self,**_): return {'CORSRules':[{'AllowedOrigins':['https://app.example.com'],'AllowedMethods':['PUT'],'AllowedHeaders':['*']}]}
    class Database:
        def __enter__(self): return self
        def __exit__(self,*_): pass
        def execute(self,sql):
            assert sql.startswith('SELECT ');calls.append(sql)
            return SimpleNamespace(fetchone=lambda:(True,) if 'pg_stat_ssl' in sql else (3,))
    def connect(*args,**kwargs):
        assert 'default_transaction_read_only=on' in kwargs['options']
        return Database()
    monkeypatch.setattr(httpx,'Client',Client);monkeypatch.setattr(boto3,'client',lambda *a,**k:S3())
    monkeypatch.setattr(psycopg,'connect',connect)
    monkeypatch.setattr(jwt.PyJWK,'from_dict',lambda _:SimpleNamespace(algorithm_name='RS256'))
    env=configured();env['PRISM_DIRECT_UPLOAD_ENABLED']='true'
    result=preflight.run(env,live=True)
    statuses={r['check']:r['status'] for r in result}
    assert statuses['https.jwks']==statuses['https.anonymous-denied']==statuses['s3.cors']==statuses['postgres.read-only']=='pass'
    assert statuses['s3.encryption']=='blocked'
    assert 'SECRET_NEVER_OUTPUT' not in json.dumps(result)
    assert len(calls)==3
