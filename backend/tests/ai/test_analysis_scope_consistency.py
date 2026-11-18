"""Agent analysis tools honor the screen's filters and pinned dataset version."""
import json
import sqlite3

import pytest
from fastapi import HTTPException

from app import agent, managed_sources, storage
from app.features.agent_support import context as agent_context
from app.features.agent_support import analysis_validation
from app.features.agent_support.analysis_validation import (
    require_dataset_version,
    require_screen_analysis_scope,
)
from ..support.agent import configured, dataset, request, tool
from ..support.managed_sources import create, refresh, source


def _filter(value):
    return {'column': 'group', 'operator': 'in', 'values': [value]}


@pytest.mark.parametrize('tool_name', ['validate_analysis', 'run_analysis'])
@pytest.mark.parametrize('tool_filters', [[], [_filter('b')]], ids=['omitted', 'different'])
def test_analysis_tool_dispatch_rejects_screen_filter_mismatch(
        dataset, configured, monkeypatch, tool_name, tool_filters):
    calls = []
    receipts = []

    def provider(messages, *_):
        calls.append(messages)
        if len(calls) == 1:
            return {'tool_calls': [tool(tool_name, {
                'dataset_id': dataset,
                'config': {'method': 'descriptive', 'features': ['x']},
                'filters': tool_filters,
            })]}
        receipts.extend(json.loads(message['content']) for message in messages
                        if message.get('role') == 'tool')
        return {'content': 'The filters must match the selected dataset scope.'}

    monkeypatch.setattr(agent, 'provider', provider)
    monkeypatch.setattr(analysis_validation, 'assess',
                        lambda *_: pytest.fail('mismatched scope reached preflight'))
    monkeypatch.setattr(agent, 'submit_analysis',
                        lambda *_: pytest.fail('mismatched scope submitted a job'))
    body = request(dataset)
    body['context'] = {
        'page': 'builder', 'dataset_id': dataset,
        'chart': {'kind': 'bar', 'x': 'group', 'y': 'x',
                  'cross_filters': [_filter('a')]},
    }

    agent.chat(body)

    assert len(calls) == 2
    assert len(receipts) == 1
    assert receipts[0]['status'] == 422


@pytest.mark.parametrize(('tool_name', 'result'), [
    ('validate_analysis', {'valid': True, 'errors': [], 'warnings': []}),
    ('run_analysis', {'id': 'job-1', 'kind': 'analysis', 'status': 'queued'}),
])
def test_analysis_tool_dispatch_accepts_matching_screen_filters(
        dataset, configured, monkeypatch, tool_name, result):
    calls = []
    receipts = []

    def provider(messages, *_):
        calls.append(messages)
        if len(calls) == 1:
            return {'tool_calls': [tool(tool_name, {
                'dataset_id': dataset,
                'config': {'method': 'descriptive', 'features': ['x']},
                'filters': [_filter('a')],
            })]}
        receipts.extend(json.loads(message['content']) for message in messages
                        if message.get('role') == 'tool')
        return {'content': 'The selected filter scope was used.'}

    monkeypatch.setattr(agent, 'provider', provider)
    if tool_name == 'validate_analysis':
        monkeypatch.setattr(analysis_validation, 'assess', lambda *_: result)
    else:
        monkeypatch.setattr(agent, 'submit_analysis', lambda *_: result)
    body = request(dataset)
    body['context'] = {
        'page': 'builder', 'dataset_id': dataset,
        'chart': {'kind': 'bar', 'x': 'group', 'y': 'x',
                  'cross_filters': [_filter('a')]},
    }

    reply = agent.chat(body)

    assert len(calls) == 2
    assert len(receipts) == 1
    assert receipts[0] == result
    if tool_name == 'run_analysis':
        assert reply['analysis_jobs'] == [result]


def test_other_dataset_analysis_can_use_its_own_filters(dataset):
    context = agent.ScreenContext(
        page='builder', dataset_id=dataset,
        chart={'kind': 'bar', 'x': 'group', 'y': 'x',
               'cross_filters': [_filter('a')]},
    )
    args = agent.AnalysisExecutionTool(
        dataset_id='another-authorized-dataset',
        config={'method': 'descriptive', 'features': ['x']},
        filters=[_filter('b')],
    )

    # Screen filters describe the selected dataset only.
    require_screen_analysis_scope(context, args, context.chart.cross_filters)


def test_stale_managed_version_is_rejected_before_overview_or_provider(
        source, configured, monkeypatch):
    managed = create()
    assert refresh(managed['id'])['status'] == 'succeeded'
    displayed_version = managed_sources.detail(managed['id'])['current_version_id']
    with sqlite3.connect(source) as connection:
        connection.execute("INSERT INTO facts VALUES (3, 'c', 4.0)")
    assert refresh(managed['id'])['status'] == 'succeeded'
    assert managed_sources.detail(managed['id'])['current_version_id'] != displayed_version

    overview_calls = []
    monkeypatch.setattr(agent_context, 'overview', lambda *_: overview_calls.append(True))
    monkeypatch.setattr(agent, 'provider', lambda *_: pytest.fail('stale request reached provider'))
    body = request(managed['id'])
    body['context']['dataset_version'] = displayed_version

    with pytest.raises(HTTPException) as error:
        agent.chat(body)

    assert error.value.status_code == 409
    assert overview_calls == []


def test_screen_dataset_version_remains_pinned_across_midchat_refresh(
        source, configured, monkeypatch):
    managed = create()
    assert refresh(managed['id'])['status'] == 'succeeded'
    displayed_version = managed_sources.detail(managed['id'])['current_version_id']
    receipts = []
    rounds = 0

    def provider(messages, *_):
        nonlocal rounds
        tool_results = [json.loads(message['content']) for message in messages
                        if message.get('role') == 'tool']
        if rounds == 0:
            rounds += 1
            return {'tool_calls': [tool('dataset_metadata', {
                'dataset_id': managed['id'], 'columns': ['value'],
            }, 'first-metadata')]}
        if rounds == 1:
            receipts.append(tool_results[-1])
            with sqlite3.connect(source) as connection:
                connection.execute("INSERT INTO facts VALUES (3, 'c', 4.0)")
            assert refresh(managed['id'])['status'] == 'succeeded'
            assert managed_sources.detail(managed['id'])['current_version_id'] != displayed_version
            rounds += 1
            return {'tool_calls': [tool('dataset_metadata', {
                'dataset_id': managed['id'], 'columns': ['value'],
            }, 'second-metadata')]}
        receipts.append(tool_results[-1])
        return {'content': 'Metadata was read from the screen dataset version.'}

    monkeypatch.setattr(agent, 'provider', provider)
    body = request(managed['id'])
    body['context']['dataset_version'] = displayed_version
    agent.chat(body)

    assert len(receipts) == 2
    assert [receipt['physical_version_id'] for receipt in receipts] == [
        displayed_version, displayed_version,
    ]
    assert [receipt['source_rows'] for receipt in receipts] == [2, 2]


def test_legacy_screen_without_dataset_version_is_allowed(dataset):
    context = agent.ScreenContext(page='data', dataset_id=dataset)

    # Older clients omit this field and retain the existing lazy-pin behavior.
    require_dataset_version(context)
