"""AI tool-loop coverage for evidence-led, version-pinned connected analysis."""
import json
import time

import pandas as pd
import pytest

from ..support.agent import configured, request, tool
from app import agent, storage
from app.features.relationships import service
from app.features.relationships.schemas import Graph, Relationship, Key


@pytest.fixture
def connected_sources(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'workspace.sqlite3')
    customers = storage.save('customers', pd.DataFrame({'customer_id': [1, 2], 'region': ['N', 'S']}))['id']
    orders = storage.save('orders', pd.DataFrame({'order_id': [10, 11, 12], 'customer_id': [1, 1, 2], 'amount': [3., 5., 8.]}))['id']
    service.save(Graph(relationships=[Relationship(
        id='customer-orders', source=customers, target=orders,
        keys=[Key(source='customer_id', target='customer_id')],
        direction='both', cardinality='one_to_many',
    )]))
    return customers, orders


@pytest.mark.parametrize('changes,continuing', [(False, True), (True, False)])
def test_connected_execution_tool_is_not_advertised_without_both_guards(
        connected_sources, configured, monkeypatch, changes, continuing):
    _, dataset_id = connected_sources
    seen = {}
    def provider(messages, schemas, deadline):
        seen['names'] = {item['function']['name'] for item in schemas}
        return {'content': 'Ready.'}
    monkeypatch.setattr(agent, 'provider', provider)
    agent.chat({**request(dataset_id), 'apply_changes': changes, 'continue_analysis': continuing})
    assert 'run_connected_analysis' not in seen['names']
    assert 'plan_connected_analysis' in seen['names']


def test_agent_runs_discover_inspect_plan_execute_and_returns_real_continuation_job(
        connected_sources, configured, monkeypatch):
    customers, orders = connected_sources
    relation = {
        'id': 'customer-orders', 'source': customers, 'target': orders,
        'keys': [{'source': 'customer_id', 'target': 'customer_id'}],
        'direction': 'both', 'cardinality': 'one_to_many',
    }
    calls, advertised = [], []
    def provider(messages, schemas, deadline):
        advertised.append({item['function']['name'] for item in schemas})
        step = len(calls)
        calls.append(step)
        if step == 0:
            return {'tool_calls': [tool('discover_workspace_relationships', {'offset': 0, 'limit': 20, 'refresh': True}, 'discover')]}
        if step == 1:
            return {'tool_calls': [tool('inspect_relationship', {'relationship': relation, 'max_rows': 10000}, 'inspect')]}
        if step == 2:
            return {'tool_calls': [tool('plan_connected_analysis', {
                'base_id': orders, 'dataset_ids': [customers], 'revision': 1, 'name': 'Order analysis',
            }, 'plan')]}
        if step == 3:
            result = next(json.loads(item['content']) for item in messages
                          if item.get('role') == 'tool' and item.get('tool_call_id') == 'plan')
            args = result['execution']['arguments']
            return {'tool_calls': [tool('run_connected_analysis', args, 'execute')]}
        return {'content': 'Preparation submitted.'}

    monkeypatch.setattr(agent, 'provider', provider)
    value = agent.chat({**request(orders), 'message': 'Analyze orders with customer region.',
                        'apply_changes': True, 'continue_analysis': True})
    names = [item['name'] for item in value['tools']]
    assert names == ['discover_workspace_relationships', 'inspect_relationship',
                     'plan_connected_analysis', 'run_connected_analysis']
    assert all('run_connected_analysis' in nameset for nameset in advertised)
    assert len(value['analysis_jobs']) == 1
    job = value['analysis_jobs'][0]
    assert job['id'] and job['kind'] == 'prepare' and job['status'] in {'queued', 'running', 'succeeded'}
    assert value['continuation']['job_ids'] == [job['id']]
    refs = value['task_references']['references']
    assert any(item['kind'] == 'job' and item['id'] == job['id'] for item in refs)
    assert {customers, orders} <= {item['id'] for item in refs if item['kind'] == 'dataset'}
    from app import jobs
    deadline = time.monotonic() + 10
    completed = jobs.get(job['id'])
    while completed['status'] in {'queued', 'running'} and time.monotonic() < deadline:
        time.sleep(.05)
        completed = jobs.get(job['id'])
    assert completed['status'] == 'succeeded', completed
    assert storage.get(completed['result']['dataset_id'])['rows'] == 3


def test_connected_analysis_version_mismatch_is_a_rejected_tool_without_job(
        connected_sources, configured, monkeypatch):
    customers, orders = connected_sources
    args = {'base_id': orders, 'dataset_ids': [customers], 'revision': 1,
            'versions': {orders: 'stale-version', customers: storage.resolve_identifier(customers)}}
    replies = iter([{'tool_calls': [tool('run_connected_analysis', args, 'stale-execute')]},
                    {'content': 'The source changed; please plan again.'}])
    def provider(*args):
        return next(replies, {'content': 'The source changed; please plan again.'})
    monkeypatch.setattr(agent, 'provider', provider)
    value = agent.chat({**request(orders), 'message': 'Continue the connected analysis.',
                        'apply_changes': True, 'continue_analysis': True})
    assert value['analysis_jobs'] == []
    assert any(item['name'] == 'run_connected_analysis'
               and item['summary'].startswith('Rejected') for item in value['tools'])
