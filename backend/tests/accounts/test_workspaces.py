import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'workspace.sqlite3')
    with TestClient(app) as value: yield value


def test_local_directory_creation_and_isolated_assets(client):
    assert client.get('/api/workspaces').json()['workspaces']==[{'id':'local','name':'local','available':True}]
    created=client.post('/api/workspaces',json={'name':'Research'})
    assert created.status_code==201
    identifier=created.json()['id'];suffix='?__workspace='+identifier
    assert client.get('/api/me'+suffix).json()['workspace']==identifier
    dataset=client.post('/api/datasets'+suffix,files={'file':('a.csv',b'x,y\n1,2\n3,4\n','text/csv')})
    assert dataset.status_code==200,dataset.text
    dataset_id=dataset.json()['id']
    assert client.get('/api/datasets').json()==[]
    assert client.get('/api/datasets/'+dataset_id).status_code==404
    assert client.get('/api/datasets/'+dataset_id+suffix).status_code==200
    assert client.get('/api/datasets/'+dataset_id+'/export'+suffix+'&format=csv').status_code==200
    assert client.put('/api/dashboards/same-id'+suffix,json={'name':'Research report','widgets':[]}).status_code==200
    assert client.get('/api/dashboards').json()==[]
    assert client.put('/api/dashboards/same-id',json={'name':'Local report','widgets':[]}).status_code==200
    assert client.get('/api/dashboards'+suffix).json()[0]['name']=='Research report'
    assert client.get('/api/dashboards').json()[0]['name']=='Local report'
    assert client.get('/api/workspaces').json()['workspaces'][1]['id']==identifier


def test_unknown_workspace_cannot_select_paths_or_create_assets(client):
    for target in ['not-a-member','../other','/tmp/escape']:
        assert client.get('/api/datasets',params={'__workspace':target}).status_code==403
        assert client.put('/api/dashboards/forbidden',params={'__workspace':target},json={'name':'Denied','widgets':[]}).status_code==403
    assert client.get('/api/me?__workspace=local&__workspace=other').status_code==400
    assert client.post('/api/workspaces',json={'name':' '}).status_code==422
    assert client.post('/api/workspaces',json={'name':'local'}).status_code==409


def test_selection_is_request_local_not_a_shared_browser_cookie(client):
    other=client.post('/api/workspaces',json={'name':'Second'}).json()['id']
    for workspace in [other,'local',other,'local']:
        response=client.get('/api/me',params={'__workspace':workspace})
        assert response.json()['workspace']==workspace
        assert 'set-cookie' not in response.headers


def test_local_schedules_iterate_isolated_catalogs(client,monkeypatch):
    from app import managed_sources,activity,report_delivery,workspaces
    from app.cluster.context import identity
    created=client.post('/api/workspaces',json={'name':'Scheduled space'}).json()['id']
    seen=[];retained=[]
    monkeypatch.setattr(managed_sources,'tick',lambda:seen.append((identity().workspace,storage.catalog_path())))
    monkeypatch.setattr(activity,'tick',lambda:retained.append(identity().workspace))
    monkeypatch.setattr(report_delivery,'tick',lambda:None)
    class Stop:
        calls=0
        def wait(self,seconds):
            self.calls+=1
            return self.calls>1
        def is_set(self):return False
    managed_sources.local_scheduler(Stop(),storage.DB_PATH)
    assert set(seen)=={('local',storage.DB_PATH),(created,workspaces.local_catalog(created))}
    assert set(retained)=={'local',created}


def test_suspended_default_does_not_block_other_spaces(client):
    from app import accounts
    other=client.post('/api/workspaces',json={'name':'Available'}).json()['id']
    with accounts.connection(write=True) as conn:
        conn.execute("UPDATE prism_accounts SET status='suspended' WHERE workspace='local' AND subject='local'")
    assert client.get('/api/me').status_code==403
    directory=client.get('/api/workspaces')
    assert directory.status_code==200
    assert next(w for w in directory.json()['workspaces'] if w['id']=='local')['available'] is False
    assert client.get('/api/me?__workspace='+other).status_code==200
