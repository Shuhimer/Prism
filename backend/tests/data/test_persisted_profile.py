"""Saved availability metadata must retain ACLs without upgrading source data."""
import json
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app import accounts, assets, engine, execution, managed_sources, storage
from app.features.datasets.persisted_profile import read


def profile(rows=3):
    return {'rows': rows, 'statistics_version': 1,
            'columns': [{'name': 'x', 'dtype': 'DOUBLE', 'numeric': True,
                         'missing': 0, 'unique': rows, 'unique_approximate': False}],
            'summary': [{'column': 'x', 'count': rows, 'mean': 2., 'min': 1.,
                         'max': 3., 'std': 1., 'median': 2., 'non_binary': 2,
                         'unique_finite': rows, 'unique_approximate': False}]}


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite3')

    def add(identifier, stored=None, definition=None, rows=3):
        with storage.connect() as conn:
            conn.execute('INSERT INTO datasets(id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)',
                         (identifier, identifier, '2026-11-17T00:00:00+00:00', rows, 1, b'legacy untouched',
                          json.dumps(definition) if definition is not None else None,
                          json.dumps(stored) if stored is not None else None))

    return add


def forbid_data_access(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Persisted metadata reads must not scan, upgrade or migrate data.')

    from app.features.datasets import statistics
    from app.features.tables import preview
    for owner, name in [(storage, 'get'), (storage, '_local_definition'), (storage, 'metadata_profile'),
                        (execution, 'profile'), (engine, 'session'), (engine, 'source'),
                        (statistics, 'ensure'), (preview, 'ensure_decimal_preview')]:
        monkeypatch.setattr(owner, name, forbidden)


def test_cached_and_missing_profiles_never_upgrade_or_migrate(catalog, monkeypatch):
    catalog('complete', profile())
    catalog('missing', rows=50)
    forbid_data_access(monkeypatch)
    cached = read('complete')
    assert cached['rows'] == 3 and cached['statistics_available']
    assert cached['version_id'] == 'complete'
    missing = read('missing')
    assert missing['rows'] == 50
    assert missing['columns'] == missing['summary'] == []
    assert not missing['statistics_available'] and not missing['profile_available']
    assert not (storage.catalog_path().parent / 'files').exists()
    with storage.connect() as conn:
        assert tuple(conn.execute('SELECT definition,profile_json,content FROM datasets WHERE id=?', ('missing',)).fetchone()) == (None, None, b'legacy untouched')


def test_required_parent_visibility_and_missing_id_are_preserved(catalog, monkeypatch):
    catalog('parent', profile())
    catalog('child', profile(), {'kind': 'pivot', 'source_id': 'parent'})
    forbid_data_access(monkeypatch)
    original = assets.visible

    def visible(kind, identifier):
        if kind == 'dataset' and identifier == 'parent':
            raise HTTPException(410, 'Parent is in trash.')
        return original(kind, identifier)

    monkeypatch.setattr(assets, 'visible', visible)
    with pytest.raises(HTTPException) as denied:
        read('child')
    assert denied.value.status_code == 410
    with pytest.raises(HTTPException) as missing:
        read('not-registered')
    assert missing.value.status_code == 404


def test_shared_and_cyclic_frozen_dependencies_terminate(catalog, monkeypatch):
    catalog('a', profile(), {'kind': 'join', 'left_id': 'b', 'right_id': 'b'})
    catalog('b', profile(), {'kind': 'pivot', 'source_id': 'a'})
    forbid_data_access(monkeypatch)
    assert read('a')['id'] == 'a'


def install_preparation_alias(identifier, physical, parent):
    state = {'id': identifier, 'name': 'Prepared alias', 'owner': 'local',
             'source_kind': 'preparation', 'preparation_source': parent,
             'recipe': {'graph': []}, 'current_version_id': physical}
    with managed_sources.connection() as conn:
        managed_sources.execute(conn, 'INSERT INTO prism_managed_sources VALUES (?,?,?)',
                                ('local', identifier, json.dumps(state)))
        managed_sources.execute(conn, 'INSERT INTO prism_managed_versions VALUES (?,?,?)',
                                ('local', physical, identifier))
    return state


def test_managed_preparation_authorizes_parents_without_get_and_preserves_pin(catalog, monkeypatch):
    for identifier in ['parent', 'old', 'new']:
        catalog(identifier, profile(3 if identifier != 'new' else 10))
    state = install_preparation_alias('alias', 'old', 'parent')
    monkeypatch.setattr(accounts, 'ensure_member', lambda: {'role': 'admin'})
    forbid_data_access(monkeypatch)
    with storage.pin_scope():
        assert read('alias')['version_id'] == 'old'
        state['current_version_id'] = 'new'
        with managed_sources.connection() as conn:
            managed_sources.write(conn, state)
        assert read('alias')['version_id'] == 'old'
    assert read('alias')['version_id'] == 'new'


def test_managed_preparation_parent_denial_survives_callback(catalog, monkeypatch):
    catalog('version', profile())
    install_preparation_alias('alias', 'version', 'missing-parent')
    monkeypatch.setattr(accounts, 'ensure_member', lambda: {'role': 'admin'})
    forbid_data_access(monkeypatch)
    with pytest.raises(HTTPException) as denied:
        read('alias')
    assert denied.value.status_code == 404


def test_cyclic_managed_preparation_is_bounded(catalog, monkeypatch):
    catalog('version', profile())
    install_preparation_alias('alias', 'version', 'alias')
    monkeypatch.setattr(accounts, 'ensure_member', lambda: {'role': 'admin'})
    forbid_data_access(monkeypatch)
    with pytest.raises(HTTPException) as denied:
        read('alias')
    assert denied.value.status_code == 422


def test_cluster_reader_keeps_repository_authorization_and_profile_isolation(monkeypatch):
    from app.cluster import repository
    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    monkeypatch.setattr(assets, 'visible', lambda kind, identifier: None)
    monkeypatch.setattr(storage, 'resolve_identifier', lambda identifier, **kwargs: identifier)
    stored = profile()
    calls = []

    def row(identifier, *, dataset_reader=None):
        calls.append(identifier)
        assert callable(dataset_reader)
        return {'name': 'cluster', 'created_at': datetime(2026, 11, 17, tzinfo=timezone.utc),
                'definition': {'kind': 'file'}, 'profile': stored}

    monkeypatch.setattr(repository, 'dataset_row', row)
    forbid_data_access(monkeypatch)
    result = read('cluster-id')
    result['summary'][0]['mean'] = 999
    assert calls == ['cluster-id'] and stored['summary'][0]['mean'] == 2
