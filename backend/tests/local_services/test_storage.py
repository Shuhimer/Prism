"""Real object-store SDKs: MinIO, plus GCS and Azure protocol emulators."""
import base64
import pytest
from ..support.local_services import container,eventually,job,password,port as available_port

DATA=b'id,amount\n1,1.5\n2,2.5\n'


def exercise(client,spec):
    response=client.post('/api/admin/connections',json=spec)
    assert response.status_code==200,response.text
    job(client,client.post('/api/admin/connections/'+spec['alias']+'/test',json={'revision':response.json()['revision']}))
    endpoint='s3' if spec['kind']=='s3' else 'object'
    result=job(client,client.post('/api/connectors/'+endpoint,json={'connection':spec['alias'],'key':'orders.csv','name':'Real SDK '+spec['kind']}))
    assert result['rows']==2


@pytest.mark.parametrize('kind',['s3','gcs','azure'])
def test_object_store(client,tmp_path,monkeypatch,kind):
    if kind=='s3':
        import boto3
        secret=password()
        with container(tmp_path,'quay.io/minio/minio:RELEASE.2025-04-22T22-12-26Z',9000,environment={'MINIO_ROOT_USER':'localqa','MINIO_ROOT_PASSWORD':secret},command=('server','/data')) as (_,port):
            endpoint=f'http://127.0.0.1:{port}'
            sdk=boto3.client('s3',endpoint_url=endpoint,aws_access_key_id='localqa',aws_secret_access_key=secret,region_name='us-east-1')
            eventually(lambda:sdk.list_buckets())
            sdk.create_bucket(Bucket='local-qa');sdk.put_object(Bucket='local-qa',Key='reports/orders.csv',Body=DATA)
            exercise(client,{'alias':'qa_s3','kind':'s3','settings':{'bucket':'local-qa','prefix':'reports/','endpoint_url':endpoint,'region':'us-east-1'},'secrets':{'access_key_id':'localqa','secret_access_key':secret}})
            sdk.close()
    elif kind=='gcs':
        from google.cloud import storage
        external_port=available_port()
        with container(tmp_path,'fsouza/fake-gcs-server:1.52.1',4443,outside_port=external_port,command=('-scheme','http','-port','4443','-external-url',f'http://127.0.0.1:{external_port}')) as (_,port):
            monkeypatch.setenv('STORAGE_EMULATOR_HOST',f'http://127.0.0.1:{port}')
            monkeypatch.setenv('GOOGLE_CLOUD_PROJECT','local-qa')
            sdk=storage.Client()
            eventually(lambda:list(sdk.list_buckets()))
            bucket=sdk.create_bucket('local-qa');bucket.blob('reports/orders.csv').upload_from_string(DATA)
            exercise(client,{'alias':'qa_gcs','kind':'gcs','settings':{'bucket':'local-qa','prefix':'reports/'}})
            sdk.close()
    else:
        from azure.storage.blob import BlobServiceClient
        key=base64.b64encode(b'local-qa-key-for-disposable-emulator-only').decode()
        with container(tmp_path,'mcr.microsoft.com/azure-storage/azurite:3.35.0',10000,environment={'AZURITE_ACCOUNTS':'localqa:'+key},command=('azurite-blob','--blobHost','0.0.0.0','--skipApiVersionCheck')) as (_,port):
            uri=f'DefaultEndpointsProtocol=http;AccountName=localqa;AccountKey={key};BlobEndpoint=http://127.0.0.1:{port}/localqa;'
            sdk=BlobServiceClient.from_connection_string(uri)
            eventually(lambda:list(sdk.list_containers()))
            sdk.create_container('reports');sdk.get_blob_client('reports','team/orders.csv').upload_blob(DATA)
            exercise(client,{'alias':'qa_azure','kind':'azure','settings':{'container':'reports','prefix':'team/'},'secrets':{'connection_string':uri}})
            sdk.close()
