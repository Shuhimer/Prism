import json

import pandas as pd
import pytest
from fastapi import HTTPException

from app import accounts, agent, assets, execution, jobs, storage
from app.charts import ChartRequest
from app.cluster.context import scope
from app.features.agent_support.prompt_evidence import authorize_prompt_scope, resolve_prompt_evidence
from app.features.datasets import api as datasets_api
from app.features.metrics import service as metrics
from app.features.metrics.schemas import Definition
from app.features.relationships import service as relationships
from app.features.relationships.schemas import Graph

from ..support.agent import dataset


def request(stage, context, **fields):
    return agent.PromptRequest(contract_version=2, ui_language='en', stage=stage,
                               selection='explicit', context=context, **fields)


def test_exploration_preserves_late_column_and_unknown_statistics(dataset, monkeypatch):
    columns = {f'column {i}': [i, i + 1] for i in range(1000)}
    columns['주문금액'] = [0, 1]
    identifier = storage.save('Wide', pd.DataFrame(columns))['id']
    context = {'page': 'data', 'dataset_id': identifier, 'dataset_version': identifier}
    recommendation = request('dataset_exploration', context, column='주문금액')
    monkeypatch.setattr(execution, 'profile', lambda *args: pytest.fail('Unexpected profile computation'))
    evidence = resolve_prompt_evidence(recommendation)
    assert evidence['label'] == '주문금액'
    assert evidence['facts']['missing_count'] == 0

    with storage.connect() as conn:
        profile = json.loads(conn.execute('SELECT profile_json FROM datasets WHERE id=?', (identifier,)).fetchone()[0])
        profile['columns'][-1].pop('missing')
        profile.pop('statistics_version', None)
        conn.execute('UPDATE datasets SET profile_json=? WHERE id=?', (json.dumps(profile), identifier))
    evidence = resolve_prompt_evidence(recommendation)
    assert evidence['label'] == '주문금액'
    assert evidence['facts']['statistics_available'] is False
    assert 'missing_count' not in evidence['facts']
    assert 'finite_count' not in evidence['facts']


def test_selected_failed_child_excludes_successful_neighbors(dataset):
    context = {'page': 'statistics', 'dataset_id': dataset,
               'visible_analysis': {'job_id': 'batch', 'column_index': 27}}
    successful = {'column': 'secret', 'status': 'succeeded',
                  'result': {'used_rows': 4, 'plot': {'data': ['private row']}}}
    failure = {'column': 'x', 'status': 'failed', 'error':
               'Descriptive distributions require at least one finite observation; empty/invalid columns are not silently plotted.'}
    source = {'dataset_id': dataset, 'method': 'qq', 'provenance': {'physical_version_id': dataset},
              'column_results': [successful] * 27 + [failure]}
    with storage.connect() as conn:
        jobs.create_job(conn, 'batch', 'analysis')
        conn.execute("UPDATE jobs SET status='succeeded',result=? WHERE id='batch'",
                     (json.dumps({'analysis': source}),))
    evidence = resolve_prompt_evidence(request('analysis_result', context))
    assert evidence['state'] == 'failed'
    assert evidence['facts']['failure_reason'] == 'no_finite_observations'
    assert evidence['target']['column_index'] == 27
    assert 'secret' not in json.dumps(evidence)
    assert 'used_rows' not in evidence['facts']

    context['visible_analysis']['column_index'] = 0
    evidence = resolve_prompt_evidence(request('analysis_result', context))
    assert evidence['state'] == 'ready'
    assert evidence['target']['column_index'] == 0
    assert evidence['facts']['used_rows'] == 4
    assert 'private row' not in json.dumps(evidence)


def dashboard_request(dataset, receipt, *, filters=(), state='ready', related=(), revision=None):
    display = {'board_id': 'board', 'widget_id': 'widget', 'dataset_id': dataset,
               'cross_filters': list(filters), 'related_filters': list(related), 'relationship_revision': revision}
    context = {'page': 'dashboard', 'dataset_id': dataset, 'board_id': 'board', 'widget_id': 'widget',
               'dataset_version': dataset, 'chart_display_scope': display}
    return request('dashboard_chart', context, board_revision=1, chart_state=state, chart_receipt=receipt)


def test_widget_receipt_matches_saved_chart_and_exact_filter(dataset, monkeypatch):
    chart = {'kind': 'bar', 'title': 'Orders', 'x': 'group', 'y': 'x',
             'filter_column': 'x', 'filter_op': 'gt', 'filter_value': '0'}
    assets.save_local('board', 'Dashboard', [{'id': 'widget', 'datasetId': dataset, 'config': chart}], None)
    filters = [{'column': 'group', 'operator': 'in', 'values': ['a', 'b']}]
    no_matches = [{'column': 'group', 'operator': 'in', 'values': ['private filter value']}]
    result = execution.chart(dataset, ChartRequest(**chart, cross_filters=filters, prompt_evidence=True))
    empty = execution.chart(dataset, ChartRequest(**chart, cross_filters=no_matches, prompt_evidence=True))
    draft = execution.chart(dataset, ChartRequest(**{**chart, 'filter_value': '100'},
                                                   cross_filters=no_matches, prompt_evidence=True))
    monkeypatch.setattr(execution, '_chart', lambda *args: pytest.fail('Unexpected chart computation'))

    query = dashboard_request(dataset, result['prompt_evidence'], filters=filters)
    evidence = resolve_prompt_evidence(query)
    assert evidence['state'] == 'ready'
    assert evidence['facts']['comparable_groups'] == 2
    assert evidence['facts']['source_rows'] == 3
    assert evidence['facts']['filtered'] is True
    assert evidence['label'] == 'Orders'
    authorize_prompt_scope(query, evidence['target'])
    reordered = [{'column': 'group', 'operator': 'in', 'values': ['b', 'a']}]
    assert resolve_prompt_evidence(dashboard_request(dataset, result['prompt_evidence'], filters=reordered)) == evidence

    zero = resolve_prompt_evidence(dashboard_request(dataset, empty['prompt_evidence'], filters=no_matches))
    assert zero['state'] == 'empty'
    assert zero['facts']['source_rows'] == 0
    assert 'private filter value' not in json.dumps(zero)

    for receipt in (result['prompt_evidence'], draft['prompt_evidence'], empty['prompt_evidence'] + 'z', None):
        wrong = resolve_prompt_evidence(dashboard_request(dataset, receipt, filters=no_matches))
        assert wrong['state'] == 'unconfirmed'
        assert 'source_rows' not in wrong['facts']
    waiting = resolve_prompt_evidence(dashboard_request(dataset, result['prompt_evidence'], state='pending'))
    assert waiting['state'] == 'pending'

    with accounts.connection(write=True) as conn:
        conn.execute('INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',
                     ('local', 'dashboard', 'board', 'Dashboard', accounts.now(), 'local'))
    with pytest.raises(HTTPException) as error:
        authorize_prompt_scope(query, evidence['target'])
    assert error.value.status_code == 410


@pytest.mark.parametrize('saved_relation', [False, True])
def test_related_chart_revalidates_indirect_inputs_and_relationship_revision(dataset, saved_relation):
    source = storage.save('Filter source', pd.DataFrame({'group': ['a', 'b'], 'region': ['east', 'west']}))['id']
    intermediate = storage.save('Relation bridge', pd.DataFrame({'group': ['a', 'b']}))['id']
    keys = [{'source': 'group', 'target': 'group'}]
    graph = relationships.save(Graph(relationships=[
        {'id': 'a', 'source': source, 'target': intermediate, 'keys': keys},
        {'id': 'b', 'source': intermediate, 'target': dataset, 'keys': keys},
    ]))
    chart = {'kind': 'bar', 'title': 'Orders', 'x': 'group', 'y': 'x'}
    related = [{'dataset_id': source, 'filters': [{'column': 'region', 'operator': 'in', 'values': ['east']}]}]
    rendered = {**chart, 'related_filters': related, 'relationship_revision': graph.revision}
    assets.save_local('board', 'Dashboard', [{'id': 'widget', 'datasetId': dataset,
                                              'config': rendered if saved_relation else chart}], None)
    result = execution.chart(dataset, ChartRequest(**rendered, prompt_evidence=True))
    query = dashboard_request(dataset, result['prompt_evidence'], related=[] if saved_relation else related,
                              revision=None if saved_relation else graph.revision)
    evidence = resolve_prompt_evidence(query)
    assert evidence['state'] == 'ready'
    assert evidence['facts']['source_rows'] == 2
    with accounts.connection(write=True) as conn:
        conn.execute('INSERT INTO prism_asset_trash VALUES (?,?,?,?,?,?)',
                     ('local', 'dataset', intermediate, 'Relation bridge', accounts.now(), 'local'))
    with pytest.raises(HTTPException) as error:
        authorize_prompt_scope(query, evidence['target'])
    assert error.value.status_code == 410

    with accounts.connection(write=True) as conn:
        conn.execute('DELETE FROM prism_asset_trash WHERE asset_id=?', (intermediate,))
    relationships.save(graph)
    with pytest.raises(HTTPException) as error:
        authorize_prompt_scope(query, evidence['target'])
    assert error.value.status_code == 409


def test_metric_widget_reuses_its_fixed_filtered_result_without_profile_reads(dataset, monkeypatch):
    metric = metrics.save(Definition(name='Fixed orders', data_policy='snapshot', dataset_id=dataset, measure='x',
                                     filters=[{'column': 'group', 'operator': 'in', 'values': ['a']}]))
    chart = {'kind': 'bar', 'title': 'Orders', 'x': 'group', 'metric': {'id': metric['id'], 'version': 1}}
    assets.save_local('board', 'Dashboard', [{'id': 'widget', 'datasetId': dataset, 'config': chart}], None)
    result = execution.chart(dataset, ChartRequest(**chart, prompt_evidence=True))
    monkeypatch.setattr(storage, 'get', lambda *args, **kwargs: pytest.fail('Unexpected profile read'))

    evidence = resolve_prompt_evidence(dashboard_request(dataset, result['prompt_evidence']))
    assert evidence['state'] == 'ready'
    assert evidence['facts']['filtered'] is True
    assert evidence['facts']['source_rows'] == 2


def test_chart_api_issues_evidence_only_for_opted_in_workspace_and_query(dataset, monkeypatch):
    chart = ChartRequest(x='group', y='x')
    requested = chart.model_copy(update={'prompt_evidence': True})
    monkeypatch.setenv('PRISM_AI_NEXT_QUESTION_WORKSPACES', '')
    assert 'prompt_evidence' not in datasets_api.chart(dataset, requested)
    monkeypatch.setenv('PRISM_AI_NEXT_QUESTION_WORKSPACES', 'local')
    assert 'prompt_evidence' not in datasets_api.chart(dataset, chart)
    assert datasets_api.chart(dataset, requested)['prompt_evidence']


def test_v2_job_transport_verifies_local_actor_and_model_policy(dataset, monkeypatch):
    recommendation = request('dataset_exploration', {'page': 'data', 'dataset_id': dataset}, column='x')
    evidence = resolve_prompt_evidence(recommendation)
    payload = {'spec': recommendation.model_dump(), '_prompt_actor': 'owner', '_prompt_workspace': 'local'}
    reply = {'value': {'items': [{'target': evidence['target']}]}}
    with storage.connect() as conn:
        jobs.create_job(conn, 'suggestions', 'agent_prompts')
        conn.execute('INSERT INTO job_dataset_pins VALUES (?,?)', ('suggestions', json.dumps(payload)))
        conn.execute("UPDATE jobs SET status='succeeded',result=? WHERE id='suggestions'", (json.dumps(reply),))
    monkeypatch.setattr(agent, 'require_prompt_rollout', lambda: None)
    monkeypatch.setattr(agent, 'authorize_prompt_model', lambda request: None)

    with scope('observer', 'local'), pytest.raises(HTTPException) as error:
        jobs.get('suggestions')
    assert error.value.status_code == 404
    with scope('owner', 'local'):
        assert jobs.get('suggestions')['result'] == reply

    def model_revoked(_):
        raise HTTPException(403, 'Model revoked')

    monkeypatch.setattr(agent, 'authorize_prompt_model', model_revoked)
    with scope('owner', 'local'), pytest.raises(HTTPException) as error:
        jobs.get('suggestions')
    assert error.value.status_code == 403

    with storage.connect() as conn:
        conn.execute("UPDATE jobs SET status='running',result=NULL WHERE id='suggestions'")
    with scope('owner', 'local'):
        assert jobs.get('suggestions')['status'] == 'running'


def test_widget_prompt_accepts_only_the_saved_and_interactive_population(dataset):
    saved = {'column': 'group', 'operator': 'in', 'values': ['a']}
    live = {'column': 'x', 'operator': 'range', 'lower': 2}
    chart = {'kind': 'bar', 'x': 'group', 'y': 'x', 'aggregation': 'sum'}
    assets.save_local('board', 'Sales', [{'id': 'widget', 'datasetId': dataset,
                                         'config': {**chart, 'cross_filters': [saved]}}], None)

    def evidence(filters):
        rendered = execution.chart(dataset, ChartRequest(**chart, cross_filters=filters, prompt_evidence=True))
        return resolve_prompt_evidence(dashboard_request(dataset, rendered['prompt_evidence'], filters=[live]))

    full_scope = evidence([saved, live])
    assert full_scope['state'] == 'ready' and full_scope['facts']['source_rows'] == 1
    assert evidence([live])['state'] == 'unconfirmed'
    assert evidence([saved])['state'] == 'unconfirmed'
