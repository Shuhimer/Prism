"""JWT boundary tests do not require external infrastructure."""
import time
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from fastapi import HTTPException
from app.cluster.auth import verify


@pytest.fixture
def signing(monkeypatch,tmp_path):
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    file=tmp_path/'public.pem';file.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setenv('PRISM_JWT_PUBLIC_KEY_FILE',str(file));monkeypatch.setenv('PRISM_JWT_ISSUER','https://issuer.test');monkeypatch.setenv('PRISM_JWT_AUDIENCE','prism')
    def sign(_omit_workspace=False,**changes):
        claims={'sub':'user','workspace':'team','iss':'https://issuer.test','aud':'prism','exp':int(time.time())+60,**changes}
        if _omit_workspace: claims.pop('workspace',None)
        return 'Bearer '+jwt.encode(claims,key,algorithm='RS256')
    return sign


def test_signed_workspace_and_personal_fallback(signing):
    assert verify(signing())==('user','team')
    assert verify(signing(_omit_workspace=True))==('user','user')
    assert verify(signing(workspace='another-team'))==('user','another-team')


@pytest.mark.parametrize('claims',[{'exp':0},{'aud':'other'},{'iss':'https://evil.test'},{'workspace':['team']},{'sub':''}])
def test_invalid_identity_rejected(signing,claims):
    with pytest.raises(HTTPException) as denied: verify(signing(**claims))
    assert denied.value.status_code==401


def test_shared_secret_algorithm_rejected(signing):
    token=jwt.encode({'sub':'user','workspace':'admin','iss':'https://issuer.test','aud':'prism','exp':int(time.time())+60},'insecure'*8,algorithm='HS256')
    with pytest.raises(HTTPException) as denied: verify('Bearer '+token)
    assert denied.value.status_code==401
