"""Catalog lineage never executes data or exposes unavailable parent metadata."""
import json

import pytest

from app.dataset_catalog import MAX_PARENTS, enrich, metadata


VISIBLE = {'a': {'name': 'Source A'}, 'b': {'name': 'Source B'}}


@pytest.mark.parametrize('definition,classification,operation,parents,status', [
    ({'kind': 'file', 'path': '/private/source'}, 'source', None, [], 'complete'),
    (None, 'unknown', None, [], 'unknown'),
    ({'kind': 'future'}, 'unknown', None, [], 'unknown'),
    ({'kind': 'join', 'left_id': 'a', 'right_id': 'b'}, 'derived', 'join', ['a', 'b'], 'complete'),
    ({'kind': 'pivot', 'source_id': 'a'}, 'derived', 'pivot', ['a'], 'complete'),
    ({'kind': 'file', 'preparation': {'source_id': 'a', 'source_version': 'a', 'recipe': {'secret': 'private'}}}, 'derived', 'preparation', ['a'], 'complete'),
    ({'kind': 'join', 'left_id': 'a', 'right_id': 'forbidden'}, 'derived', 'join', ['a'], 'partial'),
    ({'kind': 'pivot', 'source_id': 'missing'}, 'derived', 'pivot', [], 'partial'),
    ({'kind': 'join'}, 'derived', 'join', [], 'partial'),
])
def test_classification_and_immediate_parents(definition, classification, operation, parents, status):
    result = metadata(definition, VISIBLE)
    assert result['classification'] == classification
    assert result['lineage'] == {'operation': operation, 'parents': [{'id': p, 'name': VISIBLE[p]['name']} for p in parents], 'status': status}
    assert 'private' not in json.dumps(result)
    assert 'forbidden' not in json.dumps(result)
    assert 'missing' not in json.dumps(result)


def test_online_versions_resolve_to_logical_parents_without_exposing_pins():
    definition = {'kind': 'join', 'left_id': 'physical-a', 'right_id': 'b',
                  'pinned_dependencies': [{'dataset_id': 'a', 'version_id': 'physical-a'}]}
    result = metadata(definition, VISIBLE)
    assert [p['id'] for p in result['lineage']['parents']] == ['a', 'b']
    assert 'physical-a' not in json.dumps(result)
    assert metadata(None, VISIBLE, managed=True)['classification'] == 'source'


def test_preparation_dag_multiple_parents_and_bounded_output():
    pins = [{'dataset_id': 'a', 'version_id': 'a'}, {'dataset_id': 'b', 'version_id': 'b'}]
    definition = {'kind': 'file', 'preparation': {'source_id': 'a'}, 'pinned_dependencies': pins}
    assert [p['id'] for p in metadata(definition, VISIBLE)['lineage']['parents']] == ['a', 'b']
    definition['pinned_dependencies'] = pins * (MAX_PARENTS + 1)
    assert metadata(definition, VISIBLE)['lineage']['status'] == 'partial'


def test_enrichment_strips_definitions_and_uses_only_visible_inventory():
    values = [{'id': 'a', 'name': 'Source A', '_catalog_definition': {'kind': 'file', 'path': 'secret'}},
              {'id': 'child', 'name': 'Child', '_catalog_definition': {'kind': 'join', 'left_id': 'a', 'right_id': 'forbidden'}}]
    result = enrich(values)
    assert result[1]['lineage']['parents'] == [{'id': 'a', 'name': 'Source A'}]
    assert result[1]['lineage']['status'] == 'partial'
    assert '_catalog_definition' not in json.dumps(result)
    assert 'secret' not in json.dumps(result)
    assert 'forbidden' not in json.dumps(result)


def test_local_listing_reads_metadata_only(tmp_path, monkeypatch):
    from app import storage
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.db')
    with storage.connect() as conn:
        conn.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)',
                     ('a', 'Source A', '2026-01-01', 2, 1, b'', json.dumps({'kind': 'file', 'path': 'must-not-open'}), '{}'))
    monkeypatch.setattr(storage, 'get', lambda *_: pytest.fail('listing must not profile datasets'))
    values = storage._list_datasets()
    assert enrich(values)[0]['classification'] == 'source'


def test_listing_authorization_precedes_parent_name_resolution(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app import accounts, assets, managed_sources, storage

    @contextmanager
    def connection(**kwargs):
        yield object()

    empty = SimpleNamespace(fetchall=lambda: [])
    monkeypatch.setattr(accounts, 'connection', connection)
    monkeypatch.setattr(managed_sources, 'connection', connection)
    monkeypatch.setattr(managed_sources, 'identity', lambda: SimpleNamespace(workspace='test'))
    monkeypatch.setattr(managed_sources, 'execute', lambda *args: empty)
    monkeypatch.setattr(assets, 'execute', lambda *args: empty)
    monkeypatch.setattr(managed_sources, 'listing', lambda: [])
    monkeypatch.setattr(storage, '_list_datasets', lambda: [
        {'id': 'denied', 'name': 'Confidential parent', '_catalog_definition': {'kind': 'file'}},
        {'id': 'child', 'name': 'Visible child', '_catalog_definition': {'kind': 'pivot', 'source_id': 'denied'}}])

    def authorize(payload):
        if payload['identifier'] == 'denied':
            raise HTTPException(403, 'Forbidden')

    monkeypatch.setattr(storage, 'authorize_payload', authorize)
    result = storage.list_datasets()
    assert [item['id'] for item in result] == ['child']
    assert result[0]['lineage'] == {'operation': 'pivot', 'parents': [], 'status': 'partial'}
    assert 'Confidential' not in json.dumps(result)
    assert 'denied' not in json.dumps(result)


def test_renewable_preparation_keeps_derived_origin_and_authorized_parents():
    managed={'source_kind':'preparation','preparation_source':'source','last_input_versions':{'source':'physical-a','hidden':'physical-b'}}
    values=[{'id':'source','name':'SQL sales','managed_source':{'source_kind':'postgres'}},
            {'id':'renewable','name':'Prepared sales','managed_source':managed}]
    result=enrich(values)
    assert result[0]['classification']=='source'
    assert result[1]['classification']=='derived'
    assert result[1]['lineage']=={'operation':'preparation','parents':[{'id':'source','name':'SQL sales'}],'status':'partial'}
    # Public lineage must never reveal an inaccessible parent or physical pin.
    assert 'physical-' not in json.dumps(result[1]['lineage'])
    assert 'hidden' not in json.dumps(result[1]['lineage'])


def test_model_snapshots_and_outputs_are_derived_with_authorized_source_only():
    definition={'kind':'file','path':'secret','lineage':{'source_dataset_id':'a','source_snapshot_dataset_id':'hidden','model_id':'private'}}
    assert metadata(definition,VISIBLE)=={'classification':'derived','lineage':{'operation':'model','parents':[{'id':'a','name':'Source A'}],'status':'complete'}}
    definition['lineage']['source_dataset_id']='hidden'
    assert metadata(definition,VISIBLE)['lineage']=={'operation':'model','parents':[],'status':'partial'}
