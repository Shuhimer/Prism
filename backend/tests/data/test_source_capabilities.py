"""Caller-specific refresh policy stays aligned with server enforcement."""
import pytest
from fastapi import HTTPException
from app import accounts, connectors, managed_sources as m, storage
from app.cluster.context import scope
from ..support.managed_sources import source, create, refresh


def promote(subject, workspace='team'):
    with scope(subject, workspace): accounts.ensure_member()
    with scope('local', workspace), accounts.connection(write=True) as conn:
        accounts.execute(conn,"UPDATE prism_accounts SET role='admin' WHERE workspace=? AND subject=?",(workspace,subject))


def test_owner_member_promoted_admin_and_delegate(source, monkeypatch):
    with scope('owner','team'):
        state=create(); identifier=state['id']
        assert state['can_refresh'] and state['can_edit_schedule']
        assert refresh(identifier)['status']=='succeeded'
    with scope('member','team'):
        assert not m.detail(identifier)['can_refresh']
        assert not m.listing()[0]['can_edit_schedule']
        with pytest.raises(HTTPException):m.schedule(identifier,m.Schedule())
        with pytest.raises(HTTPException):m.submit_refresh(identifier)
    promote('member')
    with scope('member','team'):
        assert m.detail(identifier)['can_refresh']
        assert m.schedule(identifier,m.Schedule())['can_edit_schedule']
        assert storage.get(identifier)['managed_source']['can_refresh']
        assert storage.list_datasets()[0]['managed_source']['can_refresh']
        assert refresh(identifier)['status']=='succeeded'
        # Promotion grants refresh/schedule without extending sensitive manage.
        with pytest.raises(HTTPException):m.authorize(m.detail(identifier),True)
    with scope('delegate','team'):
        monkeypatch.setenv('PRISM_MANAGED_SOURCE_ADMINS','["delegate"]')
        assert m.detail(identifier)['can_refresh']
        assert m.schedule(identifier,m.Schedule())['can_edit_schedule']
        assert refresh(identifier)['status']=='succeeded'
    with scope('member','other'):
        with pytest.raises(HTTPException):m.detail(identifier)
    with scope('viewer','team'):
        assert not storage.list_datasets()[0]['managed_source']['can_refresh']
    with scope('local','team'), accounts.connection(write=True) as conn:
        accounts.execute(conn,"UPDATE prism_accounts SET status='suspended' WHERE workspace=? AND subject=?",('team','member'))
    with scope('member','team'):
        assert not m.detail(identifier)['can_refresh']
        with pytest.raises(HTTPException):m.schedule(identifier,m.Schedule())


def test_capability_scope_batches_roles_and_isolates_callers(source, monkeypatch):
    with scope('owner','team'):
        first=create();create()
    calls=[]
    original=accounts.row
    def counted(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)
    monkeypatch.setattr(accounts,'row',counted)
    with scope('viewer','team'):
        assert len(m.listing())==2
        assert len(calls)==1
    promote('viewer')
    with scope('viewer','team'):
        assert all(item['can_refresh'] for item in m.listing())
    with scope('owner','team'):
        state=m.detail(first['id'])
        monkeypatch.setattr(connectors,'source',lambda *_: (_ for _ in ()).throw(HTTPException(403,'scope revoked')))
        assert m.capabilities(state)=={'can_refresh':False,'can_edit_schedule':False}
        with pytest.raises(HTTPException):m.authorize(state,refresh=True)


def test_preparation_delegates_do_not_gain_refresh(source, monkeypatch):
    monkeypatch.setenv('PRISM_MANAGED_SOURCE_ADMINS','["delegate"]')
    state={'source_kind':'preparation','owner':'owner'}
    with scope('delegate','team'):assert not m.refresh_allowed(state)
    promote('delegate')
    with scope('delegate','team'):assert m.refresh_allowed(state)
    with scope('owner','team'):assert m.refresh_allowed(state)


def test_authorized_responses_do_not_repeat_source_checks(source, monkeypatch):
    with scope('owner','team'):
        state=create(); identifier=state['id']
        assert refresh(identifier)['status']=='succeeded'
        calls=[]
        original=connectors.source
        def checked(*args, **kwargs):
            calls.append(args[0])
            return original(*args, **kwargs)
        monkeypatch.setattr(connectors,'source',checked)
        assert m.listing()[0]['can_refresh']
        assert calls==['source']
        calls.clear()
        assert m.detail(identifier)['can_refresh']
        assert calls==['source']
        calls.clear()
        assert m.resolve(identifier)[1]['can_refresh']
        assert calls==['source']
        calls.clear()
        assert m.schedule(identifier,m.Schedule())['can_refresh']
        assert calls==['source']
        with m.connection() as conn:
            state=m.read(conn,identifier)
            state.update(source_kind='preparation',preparation_source='parent',recipe={'graph':[]})
            m.write(conn,state)
        parents=[]
        def reader(parent):
            parents.append(parent)
            return {'id':parent}
        # A supplied metadata reader must remain the only parent traversal.
        assert m.resolve(identifier,dataset_reader=reader)[1]['can_refresh']
        assert parents==['parent']
        monkeypatch.setattr(storage,'get',reader)
        parents.clear()
        assert m.detail(identifier)['can_refresh']
        assert parents==['parent']
        parents.clear()
        assert m.listing()[0]['can_refresh']
        assert parents==['parent']


def test_cluster_transaction_role_check_reuses_connection(monkeypatch):
    transaction=object()
    monkeypatch.setattr(m,'enabled',lambda:True)
    monkeypatch.setattr(accounts,'bootstrap',lambda:False)
    def row(conn):
        assert conn is transaction
        return {'role':'admin','status':'active'}
    monkeypatch.setattr(accounts,'row',row)
    monkeypatch.setattr(accounts,'connection',lambda:pytest.fail('must reuse source transaction'))
    with scope('promoted','team'):
        assert m.refresh_allowed({'owner':'owner'},conn=transaction)
