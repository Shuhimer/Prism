"""A tested SQL preview cannot be confirmed against a replaced connection."""
from contextlib import contextmanager
import sqlite3,time
import pytest
from fastapi import HTTPException
from app.features.connections.query import execution
from ..support.database_files import client,database


def upload(client,path,revision=0):
    result=client.post('/api/admin/connections/files',data={'alias':'guarded','kind':'sqlite','revision':str(revision)},files={'file':(path.name,path.read_bytes())})
    assert result.status_code==200,result.text
    return result.json()


def update(path,value):
    with sqlite3.connect(path) as db:db.execute('UPDATE sales SET amount=? WHERE id=2',(value,))


def test_stale_preview_cannot_test_import_or_create_online_source(client,tmp_path):
    path=database(tmp_path,'sqlite');upload(client,path)
    spec={'connection':'guarded','name':'Guarded query','sql':'SELECT * FROM main.sales ORDER BY id','expected_connection_revision':1}
    preview=execution.run(spec,True);assert preview['connection_revision']==1 and preview['rows'][1]['amount']==30.5
    update(path,300.5);upload(client,path,1)
    for endpoint in ['/api/connectors/query/test','/api/connectors/query','/api/managed-sources']:
        result=client.post(endpoint,json=spec)
        assert result.status_code==409,(endpoint,result.text)
        assert result.headers['X-Prism-Error-Code']=='connection_revision_changed'
    assert client.get('/api/managed-sources').json()==[]
    assert client.get('/api/datasets').json()==[]
    spec['expected_connection_revision']=2
    assert execution.run(spec,True)['rows'][1]['amount']==300.5
    created=client.post('/api/managed-sources',json=spec);assert created.status_code==200,created.text
    identifier=created.json()['id'];assert 'expected_connection_revision' not in created.json()
    assert client.post(f'/api/managed-sources/{identifier}/refresh',json={}).status_code==202
    def amount():
        result=client.post(f'/api/datasets/{identifier}/query',json={'columns':['id','amount'],'sort':[{'column':'id','direction':'asc'}]})
        return result.json().get('rows',[{},{}])[-1].get('amount') if result.status_code==200 else None
    deadline=time.monotonic()+30
    while amount()!=300.5 and time.monotonic()<deadline:time.sleep(.05)
    assert amount()==300.5
    # The one-time confirmation fence must not freeze normal online refreshes.
    update(path,400.5);upload(client,path,2)
    deadline=time.monotonic()+30
    while amount()!=400.5 and time.monotonic()<deadline:time.sleep(.05)
    assert amount()==400.5


@pytest.mark.parametrize('preview',[False,True])
def test_change_during_read_is_rejected_before_publication(client,tmp_path,monkeypatch,preview):
    path=database(tmp_path,'sqlite');upload(client,path)
    original=execution.rows;changed=[]
    @contextmanager
    def racing(*args,**kwargs):
        with original(*args,**kwargs) as (names,fetch,declared):
            def race_fetch(count):
                batch=fetch(count)
                if not changed:
                    changed.append(True);update(path,123.);upload(client,path,1)
                return batch
            yield names,race_fetch,declared
    monkeypatch.setattr(execution,'rows',racing)
    with pytest.raises(HTTPException) as error:
        execution.run({'connection':'guarded','sql':'SELECT * FROM main.sales','expected_connection_revision':1},preview)
    assert error.value.status_code==409
    assert client.get('/api/datasets').json()==[]


def test_revision_guard_is_optional_for_existing_api_clients(client,tmp_path):
    path=database(tmp_path,'sqlite');upload(client,path)
    result=execution.run({'connection':'guarded','sql':'SELECT * FROM main.sales'},True)
    assert result['connection_revision']==1 and len(result['rows'])==2
