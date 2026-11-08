import json
import pandas as pd
import pytest
from app import storage


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'workspace.sqlite3')
    return storage.save('sensitive test', pd.DataFrame({'x': [1., 2., 3., None], 'group': ['a', 'a', 'b', 'b'], 'secret': ['private row'] * 4}))['id']


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv('PRISM_AI_BASE_URL', 'https://provider.invalid/v1')
    monkeypatch.setenv('PRISM_AI_API_KEY', 'secret-key')
    monkeypatch.setenv('PRISM_AI_MODEL', 'test-model')

def request(dataset):
    return {'message': 'Analyze', 'context': {'page': 'dataset', 'dataset_id': dataset, 'text': 'Current dataset'}}


def tool(name, arguments, identifier=None):
    from uuid import uuid4
    identifier=uuid4().hex if identifier is None else identifier
    return {'id': identifier, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(arguments)}}
