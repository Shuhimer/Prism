import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import accounts,storage
from app.main import app
from app.cluster.context import scope

@pytest.fixture
def catalog(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'workspace.sqlite3')


def test_profile_persistence_revision_and_strict_fields(catalog):
    with TestClient(app) as client:
        original=client.get('/api/me').json()
        assert original['subject']=='local' and original['can_manage_accounts']
        assert original['preferences']['default_page']=='management'
        body={'display_name':'분석가','preferences':{'theme':'dark','timezone':'UTC','default_page':'modeler','auto_recommend':True},'revision':original['revision']}
        updated=client.patch('/api/me',json=body)
        assert updated.status_code==200 and updated.json()['revision']==2
        saved=client.get('/api/me').json()['preferences']
        assert saved['theme']=='dark' and saved['default_page']=='modeler'
        assert client.patch('/api/me',json=body).status_code==409
        assert client.patch('/api/me',json={**body,'role':'admin'}).status_code==422
        assert client.patch('/api/me',json={**body,'preferences':{'timezone':'invalid/not-a-zone'}}).status_code==422
        audit=client.get('/api/admin/audit').json()['events']
        assert audit[0]['action']=='profile.update'
        assert '분석가' not in str(audit[0]['detail'])
        assert client.post('/api/admin/accounts',json={'subject':'other','display_name':'Other'}).status_code==409
        assert client.patch('/api/admin/accounts/local',json={'role':'member','status':'active','revision':2}).status_code==409


def test_workspace_isolation_and_member_denial(catalog):
    with scope('alice','a'):
        first=accounts.me()
        assert first['role']=='member'
        with pytest.raises(HTTPException) as exc:accounts.members()
        assert exc.value.status_code==403
        accounts.update_me(accounts.ProfileUpdate(display_name='Alice A',preferences=accounts.Preferences(theme='dark'),revision=first['revision']))
    with scope('alice','b'):
        second=accounts.me()
        assert second['display_name']=='로컬 사용자' and second['preferences']['theme']=='system'
    with scope('alice','a'):
        assert accounts.me()['display_name']=='Alice A'


def test_suspension_denies_profile_and_worker_publication(catalog):
    with scope('alice','a'):
        accounts.me()
        with accounts.connection(write=True) as conn:
            accounts.execute(conn,"UPDATE prism_accounts SET status='suspended' WHERE workspace=? AND subject=?",('a','alice'))
        with pytest.raises(HTTPException):accounts.me()
        with accounts.connection() as conn:
            with pytest.raises(HTTPException):accounts.assert_active(conn)


def test_admin_configuration_excludes_connection_secrets(catalog,monkeypatch):
    from app import connectors,python_preparation
    monkeypatch.setattr(connectors,'catalog',lambda:[{'name':'warehouse','kind':'postgresql','tables':['sales'],'password':'do-not-return','dsn':'private-host'}])
    monkeypatch.setattr(python_preparation,'configuration',lambda:{'enabled':True,'image':'internal-image'})
    with TestClient(app) as client:
        result=client.get('/api/admin/configuration')
        assert result.status_code==200
        assert result.json()['connections']==[{'name':'warehouse','kind':'postgresql','table_count':1}]
        assert result.json()['connection_management']=='workspace_admin'
        assert result.json()['jdbc_management']=='deployment'
        assert 'do-not-return' not in result.text and 'private-host' not in result.text
    with scope('member','a'):
        with pytest.raises(HTTPException) as exc:accounts.configuration()
        assert exc.value.status_code==403


def test_navigation_preferences_are_exclusive_persistent_and_validated(catalog):
    with TestClient(app) as client:
        original=client.get('/api/me').json()
        assert original['preferences']['navigation_position']=='top'
        assert original['preferences']['show_library'] is True
        for position,visible in [('top',False),('left',False),('top',True)]:
            current=client.get('/api/me').json()
            preferences={**current['preferences'],'navigation_position':position,'show_library':visible,'default_page':'management'}
            response=client.patch('/api/me',json={'display_name':current['display_name'],'preferences':preferences,'revision':current['revision']})
            assert response.status_code==200,response.text
            saved=client.get('/api/me').json()['preferences']
            assert saved['navigation_position']==position
            assert saved['show_library'] is visible
            assert saved['default_page']=='management'
        current=client.get('/api/me').json()
        response=client.patch('/api/me',json={'display_name':current['display_name'],'preferences':{**current['preferences'],'navigation_position':'both'},'revision':current['revision']})
        assert response.status_code==422
        assert client.get('/api/me').json()['preferences']['navigation_position']=='top'
