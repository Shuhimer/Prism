"""All method contracts traverse the real agent tool wire; decisions are scripted."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.analysis_model_review.cases import CANONICAL, frame, request as method_request
from tools.analysis_model_review.checks import _adapt_features
from app import agent, storage
from ..support.agent import configured, request, tool


@pytest.mark.parametrize('method', CANONICAL)
@pytest.mark.parametrize('profile', [1, 2, 3])
def test_agent_recommendation_and_validation_for_every_method(tmp_path, monkeypatch, configured, method, profile):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'matrix.sqlite3')
    identifier = storage.save('selection contract', frame(profile))['id']
    spec = method_request(method, profile_number=profile)
    phases = []

    def provider(messages, *args):
        receipts = [json.loads(message['content']) for message in messages if message['role'] == 'tool']
        phase = len(phases)
        phases.append(phase)
        if phase == 0:
            return {'tool_calls': [tool('dataset_metadata', {'dataset_id': identifier,
                                                         'columns': list(dict.fromkeys(spec.features + spec.order_keys + [name for name in (spec.target, spec.group, spec.event_column) if name]))})]}
        assert 'error' not in receipts[-1], receipts[-1]
        if phase == 1:
            assert receipts[-1]['statistics_source'] == 'persisted_dataset_version'
            return {'tool_calls': [tool('analysis_catalog', {'methods': [method]})]}
        if phase == 2:
            assert method in receipts[-1]['details']
            assert receipts[-1]['details'][method]['selection_contract']['features']
            return {'tool_calls': [tool('recommend_analysis_features', {'dataset_id': identifier,
                                                                       'config': spec.model_dump()})]}
        if phase == 3:
            result = receipts[-1]
            assert result['roles_complete'] and not result['missing_roles'], result
            selected = result['selected']
            assert len(selected) >= result['minimum_features'], result
            adapted = _adapt_features(spec, selected)
            return {'tool_calls': [tool('validate_analysis', {'dataset_id': identifier, 'config': adapted.model_dump()})]}
        assert receipts[-1]['valid'], receipts[-1]
        return {'content': 'Verified the discovered model inputs; no analysis was executed.'}

    monkeypatch.setattr(agent, 'provider', provider)
    result = agent.chat(request(identifier))
    assert len(phases) == 5
    assert result['analysis_jobs'] == []
    assert all(not receipt['summary'].startswith('Rejected') for receipt in result['tools'])
