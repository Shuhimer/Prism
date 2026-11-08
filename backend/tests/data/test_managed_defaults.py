"""New remote SQL defaults; manual and file-backed behavior stay explicit."""
import pytest
from app import managed_sources as m,storage,connectors
from ..support.connectors import configure_connectors

@pytest.fixture
def catalog(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'defaults.sqlite')
    monkeypatch.setenv('PRISM_TEST_DEFAULT_DSN','postgresql://reader:fixture@127.0.0.1:1/example')
    configure_connectors(monkeypatch,{'remote':{'kind':'postgres','dsn_env':'PRISM_TEST_DEFAULT_DSN','tables':['public.facts']},'file':{'kind':'sqlite','dsn_env':'PRISM_TEST_DEFAULT_DSN','tables':['public.facts']}})

def test_remote_sql_omitted_interval_is_sixty_minutes(catalog):
    state=m.create(m.Create(connection='remote',table='public.facts',name='Remote default'))
    assert state['refresh_interval_seconds']==3600 and state['next_due_at']
    assert m.detail(state['id'])['refresh_interval_seconds']==3600

def test_explicit_manual_and_file_defaults_do_not_enable_timer(catalog):
    manual=m.create(m.Create(connection='remote',table='public.facts',name='Manual',refresh_interval_seconds=None))
    file=m.create(m.Create(connection='file',table='public.facts',name='File'))
    assert manual['refresh_interval_seconds'] is None and manual['next_due_at'] is None
    assert file['refresh_interval_seconds'] is None and file['next_due_at'] is None

def test_existing_manual_registration_is_not_migrated_when_another_is_created(catalog):
    manual=m.create(m.Create(connection='remote',table='public.facts',name='Existing',refresh_interval_seconds=None))
    m.create(m.Create(connection='remote',table='public.facts',name='New'))
    assert m.detail(manual['id'])['refresh_interval_seconds'] is None
    assert m.Schedule.model_validate({'refresh_interval_seconds':60}).refresh_interval_seconds==60
