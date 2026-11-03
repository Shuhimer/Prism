import pytest
from fastapi import HTTPException
from app.cluster import uploads


@pytest.mark.parametrize('parts',[
    [{'PartNumber':1,'Size':5,'ETag':'a'}],
    [{'PartNumber':1,'Size':4,'ETag':'a'},{'PartNumber':2,'Size':5,'ETag':'b'}],
    [{'PartNumber':1,'Size':5,'ETag':'a'},{'PartNumber':3,'Size':5,'ETag':'b'}],
])
def test_finalize_never_trusts_invalid_server_parts(parts,monkeypatch):
    class Client:
        def list_parts(self,**kwargs): return {'Parts':parts}
    monkeypatch.setattr(uploads.blobs,'client',lambda *args:Client())
    monkeypatch.setattr(uploads.blobs,'bucket',lambda:'bucket')
    with pytest.raises(HTTPException) as invalid:
        uploads.verified_parts({'expected_size':10,'part_size':5,'object_key':'k','upload_id':'u'})
    assert invalid.value.status_code==409


def test_parts_are_sorted_from_server_etags_not_client_manifest(monkeypatch):
    class Client:
        def list_parts(self,**kwargs): return {'Parts':[{'PartNumber':2,'Size':5,'ETag':'b'},{'PartNumber':1,'Size':5,'ETag':'a'}]}
    monkeypatch.setattr(uploads.blobs,'client',lambda *args:Client())
    monkeypatch.setattr(uploads.blobs,'bucket',lambda:'bucket')
    assert uploads.verified_parts({'expected_size':10,'part_size':5,'object_key':'k','upload_id':'u'}) == [{'PartNumber':1,'ETag':'a'},{'PartNumber':2,'ETag':'b'}]
