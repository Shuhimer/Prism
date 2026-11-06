import json
import pytest
from fastapi import HTTPException
from app.cluster.context import scope
from app.features.connections import repository as registry

@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    monkeypatch.delenv('PRISM_CONNECTOR_IDENTITY_POLICY',raising=False)
    row={'enabled':True,'kind':'s3','settings':json.dumps({'bucket':'tenant-a','prefix':'approved/'})}
    monkeypatch.setattr(registry,'get',lambda alias:row)
    monkeypatch.setattr(registry,'public',lambda value:{'settings':json.loads(value['settings'])})
    monkeypatch.setattr(registry,'decrypt',lambda value:{})
    return row,{'kind':'s3','bucket':'tenant-a','prefix':'approved/','_registry_alias':'source'}

def test_ambient_identity_denied_without_matching_workspace_resource(cloud,monkeypatch):
    row,entry=cloud
    with scope('admin','a'):
        with pytest.raises(HTTPException,match='403'):registry.aws_credentials(entry)
        approval={'kind':'s3','settings':json.loads(row['settings'])}
        monkeypatch.setenv('PRISM_CONNECTOR_IDENTITY_POLICY',json.dumps({'a':{'source':approval}}))
        assert registry.aws_credentials(entry)=={}
        with scope('admin','b'):
            with pytest.raises(HTTPException):registry.aws_credentials(entry)
        with pytest.raises(HTTPException):registry.aws_credentials({**entry,'endpoint_url':'http://unexpected.internal'})
        changed={**entry,'bucket':'tenant-b'}
        with pytest.raises(HTTPException):registry.aws_credentials(changed)
        row['settings']=json.dumps({'bucket':'tenant-b','prefix':'approved/'})
        with pytest.raises(HTTPException):registry.aws_credentials(changed)

def test_explicit_s3_credentials_preserve_private_endpoint_support(cloud,monkeypatch):
    _,entry=cloud
    entry['endpoint_url']='http://private-storage.internal:9000'
    monkeypatch.setattr(registry,'decrypt',lambda row:{'access_key_id':'synthetic','secret_access_key':'synthetic'})
    assert registry.aws_credentials(entry)=={'aws_access_key_id':'synthetic','aws_secret_access_key':'synthetic'}

@pytest.mark.parametrize('kind',['gcs','bigquery','athena','delta','iceberg'])
def test_other_ambient_cloud_drivers_fail_closed(kind,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    monkeypatch.delenv('PRISM_CONNECTOR_IDENTITY_POLICY',raising=False)
    with pytest.raises(HTTPException):registry.require_cloud_access({'kind':kind,'_registry_alias':'source'})
