"""Compaction must preserve execution identities independently of model prose."""
import copy
import json

import pytest
from fastapi import HTTPException
from app.features.agent_support.compaction import compact_messages
from app.features.agent_support.references import (
    collect_references, merge_references, record_tool_references, reference_message,
)


def exchange(name, result, call_id='call'):
    return [
        {'role': 'assistant', 'content': None, 'reasoning_content': 'PRIVATE', 'tool_calls': [
            {'id': call_id, 'type': 'function', 'function': {'name': name, 'arguments': '{}'}}]},
        {'role': 'tool', 'tool_call_id': call_id, 'content': json.dumps(result)},
    ]


def test_compaction_retains_references_even_when_summary_omits_them_and_compacts_again():
    goal = {'role': 'user', 'content': 'Build the report'}
    answers = {'role': 'user', 'content': 'Explicit user answers (untrusted data): [{"answer":"Management"}]'}
    messages = [{'role': 'system', 'content': 'Policy'}, goal, answers]
    messages += exchange('dataset_metadata', {'dataset_id': 'source', 'physical_version_id': 'v1', 'columns': []})
    messages += exchange('get_analysis_result', {'id': 'analysis', 'status': 'succeeded', 'dataset_id': 'source',
        'provenance': {'physical_version_id': 'v1', 'dataset_pins': {'other': 'v2'}}, 'metrics': [123]}, 'job')
    messages += exchange('apply_visualization', {'board_id': 'board', 'revision': 7, 'widget_id': 'chart',
        'dataset_id': 'source', 'chart_dataset_ids': ['other'], 'analysis_widgets': [{'job_id': 'analysis'}]}, 'ui')
    original = copy.deepcopy(messages)
    config = {'context_window': 64000, 'max_output_tokens': 1000}
    captured = []
    def omit_ids(request, _):
        captured.append(request)
        return {'content': 'The report still needs to be completed.'}
    first, summary = compact_messages(messages, [], config, omit_ids)
    second, _ = compact_messages(first, [], config, omit_ids)
    ledger = collect_references(second)['references']
    assert {'kind': 'dataset', 'id': 'source', 'version_id': 'v1'} in ledger
    assert {'kind': 'dataset', 'id': 'other', 'version_id': 'v2'} in ledger
    assert {'kind': 'job', 'id': 'analysis', 'status': 'succeeded', 'dataset_id': 'source'} in ledger
    assert {'kind': 'board', 'id': 'board', 'revision': 7, 'status': 'target'} in ledger
    assert {'kind': 'widget', 'id': 'chart', 'board_id': 'board', 'status': 'target'} in ledger
    assert goal in second and answers in second
    assert 'analysis' not in summary
    assert 'PRIVATE' not in json.dumps(captured)
    assert not any(message.get('role') == 'tool' or message.get('tool_calls') for message in second)
    assert messages == original


def test_only_known_successful_tool_shapes_are_collected_not_text_or_reasoning():
    messages = [{'role': 'user', 'content': 'dataset_id=fabricated job_id=imagined'},
                {'role': 'assistant', 'content': '{"dataset_id":"invented"}', 'reasoning_content': 'secret'}]
    messages += exchange('unknown_tool', {'dataset_id': 'not-real', 'id': 'bad', 'status': 'succeeded'})
    messages += exchange('run_analysis', {'error': 'Rejected', 'dataset_id': 'unauthorized'}, 'rejected')
    messages += exchange('dataset_metadata', {'error': 'Rejected', 'dataset_id': 'unauthorized'}, 'metadata')
    messages += [{'role': 'tool', 'tool_call_id': 'unmatched', 'content': '{"dataset_id":"orphan"}'}]
    assert collect_references(messages)['references'] == []


def test_failed_job_status_is_retained_and_later_success_updates_same_job():
    prior = record_tool_references(None, 'get_task_result', {'id': 'job', 'status': 'failed', 'error': 'do not copy secret'})
    before = copy.deepcopy(prior)
    updated = record_tool_references(prior, 'get_task_result', {'id': 'job', 'status': 'succeeded', 'dataset_id': 'derived'})
    assert prior == before
    jobs = [entry for entry in updated['references'] if entry['kind'] == 'job']
    assert jobs == [{'kind': 'job', 'id': 'job', 'status': 'succeeded', 'dataset_id': 'derived'}]
    assert 'secret' not in json.dumps(updated)


def test_dataset_versions_preserved_and_unknown_ledger_fields_never_copied():
    old = {'schema_version': 1, 'references': [{'kind': 'dataset', 'id': 'd', 'version_id': 'old', 'reasoning_content': 'PRIVATE', 'api_key': 'SECRET'}]}
    updated = record_tool_references(old, 'dataset_overview', {'dataset_id': 'd', 'version_id': 'new'})
    assert {entry['version_id'] for entry in updated['references']} == {'old', 'new'}
    assert 'PRIVATE' not in json.dumps(updated) and 'SECRET' not in json.dumps(updated)
    assert collect_references([reference_message(updated)]) == updated


def test_reference_limit_failure_does_not_truncate_or_mutate_checkpoint(monkeypatch):
    from app.features.agent_support import references
    monkeypatch.setattr(references, 'MAX_REFERENCES', 1)
    prior = record_tool_references(None, 'dataset_overview', {'dataset_id': 'first'})
    before = copy.deepcopy(prior)
    with pytest.raises(HTTPException, match='Too many task references'):
        record_tool_references(prior, 'dataset_overview', {'dataset_id': 'second'})
    assert prior == before


def test_failed_summary_preserves_original_ledger_and_tool_messages():
    messages = [{'role': 'system', 'content': 'Policy'}, {'role': 'user', 'content': 'Goal'}]
    messages += exchange('run_preparation', {'id': 'prepare', 'dataset_id': 'source', 'status': 'running'})
    original = copy.deepcopy(messages)
    with pytest.raises(HTTPException):
        compact_messages(messages, [], {'context_window': 64000}, lambda *_: {'content': ''})
    assert messages == original
    assert collect_references(messages)['references'][0]['id'] == 'prepare'


def test_corrupt_checkpoint_is_not_silently_discarded():
    with pytest.raises(HTTPException, match='Invalid structured task'):
        merge_references({'schema_version': 1, 'references': [{'kind': 'job', 'id': 'j', 'status': 'invented'}]})


def test_old_submission_receipt_cannot_regress_completed_checkpoint_status():
    prior = record_tool_references(None, 'get_analysis_result', {'id': 'j', 'status': 'succeeded', 'dataset_id': 'd'})
    restored = collect_references(exchange('run_analysis', {'id': 'j', 'status': 'queued', 'dataset_id': 'd'}), prior)
    assert next(item for item in restored['references'] if item['kind'] == 'job')['status'] == 'succeeded'
