"""Regression coverage for workspace relationship discovery and connected analysis."""
import pytest
import pandas as pd
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import analysis, preparation, storage
from app.analysis import AnalysisConfig
from app.features.relationships import service
from app.features.relationships.discovery import _cache
from app.features.relationships.schemas import Graph
from app.main import app

client = TestClient(app)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'workspace.sqlite3')
    with _cache_lock():
        _cache.clear()
    yield
    with _cache_lock():
        _cache.clear()


def _cache_lock():
    from app.features.relationships import discovery
    return discovery._lock


def upload(name, text):
    response = client.post('/api/datasets', files={'file': (name, text.encode())})
    assert response.status_code == 200, response.text
    return response.json()['id']


def edge(source, target, source_key, target_key, cardinality='one_to_many', identifier=None):
    return {'id': identifier or f'{source}-{target}', 'source': source, 'target': target,
            'keys': [{'source': source_key, 'target': target_key}],
            'direction': 'both', 'cardinality': cardinality}


def saved(edges):
    response = client.put('/api/relationships', json={'revision': 0, 'relationships': edges})
    assert response.status_code == 200, response.text
    return response.json()['revision']


def discovery(offset=0, limit=30, refresh=False):
    response = client.post('/api/relationships/discovery', json={
        'offset': offset, 'limit': limit, 'refresh': refresh,
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_discovery_finds_unplaced_alias_candidate_and_excludes_disjoint_ranges(workspace):
    customers = upload('customers.csv', 'id,order_key,spend\n1,1,10\n2,2,20\n')
    orders = upload('orders.csv', 'customer_id,order_key,amount\n1,1,5\n2,2,7\n')
    far = upload('archive.csv', 'order_key,amount\n50,3\n60,4\n')

    result = discovery()
    assert {item['dataset_id'] for item in result['datasets']} == {customers, orders, far}
    assert all(not item['in_model'] for item in result['datasets'])
    assert result['recommendations'], (storage.get(customers), storage.get(orders))
    alias = next((item for item in result['recommendations']
                  if {item['source'], item['target']} == {customers, orders}
                  and any({key['source'], key['target']} == {'id', 'customer_id'} for key in item['keys'])),
                 result['recommendations'])
    schemas = [[(item['name'], item['dtype'], item.get('unique'), item.get('missing'))
                for item in storage.metadata_profile(identifier)['columns']]
               for identifier in (customers, orders)]
    assert isinstance(alias, dict), (schemas, result['recommendations'])
    assert alias['score'] < 90
    assert alias['warning'] and 'not verified' in alias['warning']
    assert not any({item['source'], item['target']} == {customers, far}
                   and any('order_key' in (key['source'], key['target']) for key in item['keys'])
                   for item in result['recommendations'])
    assert result['value_overlap_verified'] is False


def test_approximate_unique_never_becomes_verified_unique_recommendation(monkeypatch):
    profiles = {
        'a': {'id': 'a', 'name': 'a', 'rows': 100001,
              'columns': [{'name': 'customer_id', 'dtype': 'BIGINT', 'unique': 100001,
                           'missing': 0, 'unique_approximate': True}], 'summary': []},
        'b': {'id': 'b', 'name': 'b', 'rows': 100001,
              'columns': [{'name': 'customer_id', 'dtype': 'BIGINT', 'unique': 100001,
                           'missing': 0, 'unique_approximate': True}], 'summary': []},
    }
    monkeypatch.setattr(storage, 'metadata_profile', lambda identifier: profiles[identifier])
    monkeypatch.setattr(service, 'read', lambda: Graph())
    suggestion = service.recommend(['a', 'b'])[0]
    assert suggestion['score'] == 65
    assert suggestion['cardinality'] == 'many_to_many'
    assert any('not verified' in reason for reason in suggestion['reasons'])


def test_bare_generic_identifiers_and_numeric_measures_are_not_relationship_evidence(monkeypatch):
    profiles = {
        'a': {'id': 'a', 'name': 'left.csv', 'rows': 3, 'columns': [
            {'name': 'id', 'dtype': 'BIGINT', 'unique': 3, 'missing': 0},
            {'name': 'amount', 'dtype': 'BIGINT', 'unique': 3, 'missing': 0}], 'summary': []},
        'b': {'id': 'b', 'name': 'right.csv', 'rows': 3, 'columns': [
            {'name': 'id', 'dtype': 'BIGINT', 'unique': 3, 'missing': 0},
            {'name': 'amount', 'dtype': 'BIGINT', 'unique': 3, 'missing': 0}], 'summary': []},
    }
    monkeypatch.setattr(storage, 'metadata_profile', lambda identifier: profiles[identifier])
    monkeypatch.setattr(service, 'read', lambda: Graph())
    assert service.recommend(['a', 'b']) == []


def test_discovery_paginates_invalidates_on_catalog_and_revision_and_hides_unavailable(monkeypatch, workspace):
    a = upload('left.csv', 'id,label\n1,a\n')
    b = upload('right.csv', 'id,label\n1,b\n')
    original = storage.metadata_profile
    calls = []
    def counted(identifier):
        calls.append(identifier)
        return original(identifier)
    monkeypatch.setattr(storage, 'metadata_profile', counted)
    first = discovery(limit=1)
    second = discovery(offset=1, limit=1)
    assert len(calls) == 2  # A second page reuses the cached workspace profile build.
    assert first['total'] == second['total'] == 2
    assert first['next_offset'] == 1 and second['next_offset'] is None
    assert first['datasets'][0]['dataset_id'] != second['datasets'][0]['dataset_id']

    c = upload('third.csv', 'id,label\n1,c\n')
    expanded = discovery(limit=2)
    assert expanded['total'] == 3 and expanded['revision'] == 0
    assert len(calls) == 5  # A new catalog version invalidates discovery.
    saved([edge(a, b, 'id', 'id')])
    revised = discovery(limit=2)
    assert revised['revision'] == 1 and revised['relationship_count'] == 1
    assert revised['connected_datasets'] == 2
    assert len(calls) == 8  # Graph revisions invalidate saved relationship evidence.
    assert c in {item['dataset_id'] for item in revised['datasets']}

    secret_name = 'hidden-sensitive-dataset'
    hidden = upload(secret_name + '.csv', 'id,private\n1,secret\n')
    def guarded(identifier):
        if identifier == hidden:
            raise HTTPException(403, 'not visible')
        return original(identifier)
    monkeypatch.setattr(storage, 'metadata_profile', guarded)
    response = client.post('/api/relationships/discovery', json={'refresh': True})
    assert response.status_code == 200, response.text
    assert response.json()['unavailable_count'] == 1
    assert hidden not in response.text and secret_name not in response.text and 'secret' not in response.text


def test_evidence_full_population_reports_composite_null_duplicates_and_overlap(workspace):
    left = upload('left.csv', 'a,b\n1,x\n1,y\n2,x\n,z\n3,z\n')
    right = upload('right.csv', 'c,d\n1,x\n1,x\n2,x\n9,z\n')
    relation = edge(left, right, 'a', 'c', cardinality='many_to_many')
    relation['keys'].append({'source': 'b', 'target': 'd'})
    response = client.post('/api/relationships/evidence', json={'relationship': relation, 'max_rows': 100})
    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence['scope'] == 'full'
    assert evidence['source']['total_rows'] == evidence['source']['examined_rows'] == 5
    assert evidence['source']['null_key_rows'] == 1
    assert evidence['source']['distinct_keys'] == 4
    assert evidence['source']['duplicate_key_rows'] == 0
    assert evidence['source']['matched_rows'] == 2
    assert evidence['source']['unmatched_rows'] == 2
    assert evidence['target']['duplicate_key_rows'] == 1
    assert evidence['business_meaning_verified'] is False


def test_evidence_sample_is_explicit_and_does_not_claim_full_cardinality(workspace):
    left_rows = '\n'.join(f'{i},left' for i in range(120))
    right_rows = '\n'.join(f'{i},right' for i in range(120))
    left = upload('left.csv', 'id,label\n' + left_rows + '\n')
    right = upload('right.csv', 'id,label\n' + right_rows + '\n')
    response = client.post('/api/relationships/evidence', json={
        'relationship': edge(left, right, 'id', 'id'), 'max_rows': 100,
    })
    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence['scope'] == 'first_rows'
    assert evidence['source']['total_rows'] == 120
    assert evidence['source']['examined_rows'] == 100
    assert evidence['source']['matched_rows'] == 100
    assert evidence['cardinality'] is None
    assert 'not population coverage' in evidence['warning']


def connected_fixture(workspace):
    regions = upload('regions.csv', 'region_id,region\n1,North\n2,South\n')
    customers = upload('customers.csv', 'customer_id,region_id,name\n10,1,Ada\n20,2,Bo\n')
    products = upload('products.csv', 'product_id,family,d1__family\n100,Tools,new\n200,Books,used\n')
    orders = upload('orders.csv', 'order_id,customer_id,product_id,amount,family,d1__family\n'
                    '1,10,100,5,legacy,older\n2,10,200,7,legacy,old\n3,20,100,9,legacy,old\n')
    revision = saved([
        edge(regions, customers, 'region_id', 'region_id'),
        edge(customers, orders, 'customer_id', 'customer_id'),
        edge(products, orders, 'product_id', 'product_id'),
    ])
    return regions, customers, products, orders, revision


def test_connected_plan_multihop_and_branch_is_m1_with_collision_safe_aliases(workspace):
    regions, customers, products, orders, revision = connected_fixture(workspace)
    response = client.post('/api/relationships/analysis-plan', json={
        'base_id': orders, 'dataset_ids': [regions, customers, products],
        'revision': revision, 'name': 'Order analysis',
    })
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan['preserves_base_rows'] is True and plan['base_rows'] == 3
    assert plan['source_datasets_unchanged'] is True
    assert {item['dataset_id'] for item in plan['datasets']} == {orders, customers, products, regions}
    assert len(plan['steps']) == 3
    assert all(step['join'] == 'left' and step['validation'] == 'm:1' for step in plan['steps'])
    names = {item['output'] for item in plan['column_map']}
    assert {'family', 'd1__family', 'd2__family', 'd2__d1__family'} <= names
    assert len(names) == len(plan['column_map'])
    assert plan['recipe']['mode'] == 'dag'
    assert plan['recipe']['expected_version'] == storage.resolve_identifier(orders)
    assert all(node.get('source_version') for node in plan['recipe']['graph'] if node.get('dataset_id'))


def test_connected_plan_rejects_stale_revision_unlinked_and_fanout(workspace):
    regions, customers, products, orders, revision = connected_fixture(workspace)
    stale = client.post('/api/relationships/analysis-plan', json={
        'base_id': orders, 'dataset_ids': [customers], 'revision': revision - 1,
    })
    assert stale.status_code == 409

    isolated = upload('isolated.csv', 'id,label\n1,x\n')
    unlinked = client.post('/api/relationships/analysis-plan', json={
        'base_id': orders, 'dataset_ids': [isolated], 'revision': revision,
    })
    assert unlinked.status_code == 422 and 'path' in unlinked.json()['detail'].lower()

    # Reverse traversal from an entity to its many-side facts would fan out.
    fanout = client.post('/api/relationships/analysis-plan', json={
        'base_id': customers, 'dataset_ids': [orders], 'revision': revision,
    })
    assert fanout.status_code == 422 and 'multiply' in fanout.json()['detail'].lower()

    from app.features.relationships.planning import submit
    from app.features.relationships.schemas import ExecuteAnalysisPlanRequest
    mismatched = ExecuteAnalysisPlanRequest(base_id=orders, dataset_ids=[customers], revision=revision,
                                            versions={orders: 'old-base', customers: 'old-customer'})
    with pytest.raises(HTTPException) as changed:
        submit(mismatched)
    assert changed.value.status_code == 409


def test_agent_plan_bounds_large_column_map_without_serializing_recipe(workspace):
    from app.features.relationships.planning import agent_plan
    from app.features.relationships.schemas import AnalysisPlanRequest
    base = storage.save('facts', pd.DataFrame({'id': [1, 2], 'measure': [3, 4]}))['id']
    columns = {'id': [1, 2], **{f'attribute_{i}': [i, i + 1] for i in range(300)}}
    dimension = storage.save('dimension', pd.DataFrame(columns))['id']
    revision = saved([edge(dimension, base, 'id', 'id')])
    result = agent_plan(AnalysisPlanRequest(base_id=base, dataset_ids=[dimension], revision=revision, name='Wide plan'))
    import json
    assert result['column_map_total'] == 303
    assert result['column_map_truncated'] is True
    assert len(result['column_map']) == 40
    assert 'recipe' not in result
    assert len(json.dumps(result)) < 64_000


def test_planned_dag_runs_and_output_works_for_query_chart_and_descriptive(workspace):
    regions, customers, products, orders, revision = connected_fixture(workspace)
    plan_response = client.post('/api/relationships/analysis-plan', json={
        'base_id': orders, 'dataset_ids': [customers, products, regions],
        'revision': revision, 'name': 'Order analysis',
    })
    assert plan_response.status_code == 200, plan_response.text
    recipe = plan_response.json()['recipe']
    output = preparation.run(orders, recipe)
    dataset_id = output['id']
    profile = storage.get(dataset_id)
    assert profile['rows'] == 3
    assert {'region', 'd2__family', 'amount', 'family', 'd1__family',
            'd2__d1__family'}.issubset({c['name'] for c in profile['columns']})
    query = client.post(f'/api/datasets/{dataset_id}/query', json={})
    assert query.status_code == 200, query.text
    assert query.json()['total_rows'] == 3
    chart = client.post(f'/api/datasets/{dataset_id}/chart', json={
        'kind': 'bar', 'x': 'd2__family', 'y': 'amount', 'aggregation': 'sum',
    })
    assert chart.status_code == 200, chart.text
    frame = storage.load(dataset_id)[2]
    result = analysis.run(frame, AnalysisConfig(method='descriptive', features=['amount', 'd2__family']))
    assert result['method'] == 'descriptive'
    assert result['source_rows'] == 3 and result['used_rows'] == 3
    assert result['tables'] and result['tables'][0]['rows']
    http_result = client.post(f'/api/datasets/{dataset_id}/analysis', json={
        'method': 'descriptive', 'features': ['amount', 'd2__family'],
    })
    assert http_result.status_code == 200, http_result.text
    assert http_result.json()['source_rows'] == 3
    assert http_result.json()['tables'] and http_result.json()['tables'][0]['rows']


def test_execution_rejects_late_duplicate_despite_declared_unique_dimension_without_output(workspace):
    base = storage.save('orders', pd.DataFrame({'order_id': [1, 2], 'customer_id': [1, 2]}))['id']
    # The first 100 rows look unique; the duplicate arrives after the evidence sample.
    dimension_frame = pd.DataFrame({'customer_id': list(range(1, 101)) + [1],
                                    'region': [f'R{i}' for i in range(100)] + ['late duplicate']})
    dimension = storage.save('customers', dimension_frame)['id']
    revision = saved([edge(dimension, base, 'customer_id', 'customer_id', cardinality='one_to_many')])
    request = {
        'base_id': base, 'dataset_ids': [dimension], 'revision': revision,
        'name': 'Must validate full dimension',
    }
    exact = client.post('/api/relationships/analysis-plan', json=request)
    assert exact.status_code == 422 and 'unique' in exact.json()['detail'].lower()

    # Large-source approximate uniqueness is inconclusive, so allow the plan
    # and rely on the full execution-time cardinality check below.
    original = storage.metadata_profile
    def approximate(identifier):
        profile = original(identifier)
        if identifier != dimension:
            return profile
        return {**profile, 'columns': [{**column, 'unique_approximate': True}
                                       if column['name'] == 'customer_id' else column
                                       for column in profile['columns']]}
    storage.metadata_profile = approximate
    try:
        response = client.post('/api/relationships/analysis-plan', json=request)
    finally:
        storage.metadata_profile = original
    assert response.status_code == 200, response.text
    recipe = response.json()['recipe']
    sample = client.post('/api/relationships/evidence', json={
        'relationship': edge(dimension, base, 'customer_id', 'customer_id'), 'max_rows': 100,
    })
    assert sample.status_code == 200, sample.text
    assert sample.json()['scope'] == 'first_rows'
    assert sample.json()['source']['duplicate_key_rows'] == 0
    before_ids = {item['id'] for item in storage.list_datasets()}
    output_folder = storage.catalog_path().parent / 'files'
    before_files = set(output_folder.glob('*.parquet')) if output_folder.exists() else set()
    with pytest.raises(HTTPException) as duplicate:
        preparation.run(base, recipe)
    assert duplicate.value.status_code == 422
    assert {item['id'] for item in storage.list_datasets()} == before_ids
    after_files = set(output_folder.glob('*.parquet')) if output_folder.exists() else set()
    assert after_files == before_files


def test_agent_relationship_tools_are_registered_and_references_are_scoped(workspace):
    from app.agent import TOOLS
    from app.features.agent_support.references import record_tool_references
    assert {'dataset_relationships', 'recommend_relationships'} <= set(TOOLS)
    assert {'discover_workspace_relationships', 'inspect_relationship', 'plan_connected_analysis'} <= set(TOOLS)
    ledger = record_tool_references(None, 'discover_workspace_relationships', {
        'datasets': [{'dataset_id': 'visible-dataset', 'version_id': 'source-v3'}],
    })
    assert ledger['references'] == [{
        'kind': 'dataset', 'id': 'visible-dataset', 'version_id': 'source-v3',
    }]
