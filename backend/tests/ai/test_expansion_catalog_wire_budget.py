"""All discovery tools must return useful data through the actual tool wire cap."""
import json

import pandas as pd

from app import agent, storage
from ..support.agent import configured, request, tool


def test_actual_provider_catalog_tools_fit_existing_wire_budget(tmp_path, monkeypatch, configured):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog-wire.sqlite3')
    dataset = storage.save('catalog context', pd.DataFrame({'value': [1., 2.]}))['id']
    captured = {}
    def provider(messages, tools, deadline):
        receipts = {message['tool_call_id']: json.loads(message['content'])
                    for message in messages if message['role'] == 'tool'}
        if not receipts:
            return {'tool_calls': [tool(name, {}, name) for name in (
                'chart_catalog', 'analysis_catalog', 'supported_features')]}
        captured.update(receipts)
        return {'content': 'Read the authoritative discovery tools.'}
    monkeypatch.setattr(agent, 'provider', provider)
    agent.chat(request(dataset))
    assert set(captured) == {'chart_catalog', 'analysis_catalog', 'supported_features'}
    for name, result in captured.items():
        assert 'error' not in result, (name, result)
        assert len(json.dumps(result, ensure_ascii=False)) < 64000, name
    assert captured['chart_catalog']['charts']
    assert captured['analysis_catalog']['categories']
    features = captured['supported_features']
    assert features['features'] and features['navigation']
    assert features['catalog_tools']['charts'] == 'chart_catalog'
    assert features['catalog_tools']['analyses'] == 'analysis_catalog'
    assert features['capabilities']['chart_count'] == len(captured['chart_catalog']['charts'])
    assert features['capabilities']['analysis_categories'] == [
        {key: category[key] for key in ('id', 'label', 'methods')}
        for category in captured['analysis_catalog']['categories']]
    assert 'chart_catalog' not in features and 'analysis_catalog' not in features
