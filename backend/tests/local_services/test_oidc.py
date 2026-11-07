"""Actual OIDC issuer discovery, password-grant token and API JWT verification."""
from uuid import uuid4
import httpx,jwt
from cryptography.hazmat.primitives import serialization
from ..support.local_services import container,eventually,password


def test_keycloak_issued_token(tmp_path,monkeypatch):
    from app.cluster.auth import verify
    secret=password();workspace='oidc-'+uuid4().hex
    with container(tmp_path,'quay.io/keycloak/keycloak:26.2',8080,environment={'KC_BOOTSTRAP_ADMIN_USERNAME':'qa_admin','KC_BOOTSTRAP_ADMIN_PASSWORD':secret},command=('start-dev',),memory='1g') as (_,port):
        base=f'http://127.0.0.1:{port}'
        with httpx.Client(timeout=5,trust_env=False) as client:
            def ready():
                r=client.get(base+'/realms/master/.well-known/openid-configuration');r.raise_for_status()
            eventually(ready)
            response=client.post(base+'/realms/master/protocol/openid-connect/token',data={'grant_type':'password','client_id':'admin-cli','username':'qa_admin','password':secret})
            response.raise_for_status();headers={'Authorization':'Bearer '+response.json()['access_token']}
            realm={'realm':'qa','enabled':True,'sslRequired':'none','clients':[{'clientId':'prism','publicClient':True,'directAccessGrantsEnabled':True,'protocolMappers':[{'name':'workspace','protocol':'openid-connect','protocolMapper':'oidc-hardcoded-claim-mapper','config':{'claim.name':'workspace','claim.value':workspace,'jsonType.label':'String','access.token.claim':'true'}},{'name':'audience','protocol':'openid-connect','protocolMapper':'oidc-audience-mapper','config':{'included.client.audience':'prism','access.token.claim':'true'}}]}],'users':[{'username':'analyst','enabled':True,'firstName':'Local','lastName':'QA','email':'analyst@prism.test','emailVerified':True,'credentials':[{'type':'password','value':secret,'temporary':False}]}]}
            response=client.post(base+'/admin/realms',headers=headers,json=realm);assert response.status_code==201
            discovery=client.get(base+'/realms/qa/.well-known/openid-configuration').json()
            keys=client.get(discovery['jwks_uri']).json()['keys']
            response=client.post(discovery['token_endpoint'],data={'grant_type':'password','client_id':'prism','username':'analyst','password':secret});assert response.status_code==200,response.text
            token=response.json()['access_token'];kid=jwt.get_unverified_header(token)['kid']
            key=jwt.PyJWK(next(k for k in keys if k['kid']==kid)).key
            public=tmp_path/'issuer.pem';public.write_bytes(key.public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
            monkeypatch.setenv('DATA_VIZ_MODE','cluster');monkeypatch.setenv('PRISM_JWT_PUBLIC_KEY_FILE',str(public));monkeypatch.setenv('PRISM_JWT_ISSUER',discovery['issuer']);monkeypatch.setenv('PRISM_JWT_AUDIENCE','prism')
            assert verify('Bearer '+token)[1]==workspace
            from fastapi import HTTPException
            import pytest
            with pytest.raises(HTTPException) as error:verify(None)
            assert error.value.status_code==401
            monkeypatch.delenv('PRISM_JWT_PUBLIC_KEY_FILE')
            monkeypatch.setenv('PRISM_JWKS_URL',discovery['jwks_uri'])
            assert verify('Bearer '+token)[1]==workspace
            monkeypatch.setenv('PRISM_JWT_AUDIENCE','wrong-audience')
            with pytest.raises(HTTPException) as error:verify('Bearer '+token)
            assert error.value.status_code==401
