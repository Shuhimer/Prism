"""Full requested contrast families survive API execution and saved artifacts."""
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy import stats

from app import storage
from app.main import app
from ..support.analysis_jobs import complete


def contrast_source():
    return pd.DataFrame({
        'group': ['A'] * 4 + ['B'] * 4 + ['C'] * 4,
        'x': [1., 2., 4., 5., 4., 8., 9., 12., None, None, None, None],
        'z': [1., 2., 3., 4., 7., 9., 11., 14., 2., 5., 10., 12.],
        'constant': [7.] * 12, 'private_note': ['not a feature'] * 12,
    })


@pytest.mark.parametrize('engine', ['duckdb', 'polars'])
def test_mixed_eligibility_full_family_saved_table_and_independent_adjustment(tmp_path, monkeypatch, engine):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', engine)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / f'contrast-{engine}.sqlite')
    frame = contrast_source()
    with TestClient(app) as client:
        identifier = storage.save('omnibus unavailable but valid pairs', frame)['id']
        config = {'method': 'welch_anova', 'features': ['x', 'z', 'constant'], 'group': 'group',
                  'welch_contrasts': 'all_pairs', 'confidence_level': .9, 'execution_mode': 'exact',
                  'observation_unit': 'independent'}
        checked = client.post(f'/api/datasets/{identifier}/analysis/validate', json=config)
        assert checked.status_code == 200, checked.text
        assert checked.json()['valid'], checked.text
        job = complete(client, client.post(f'/api/datasets/{identifier}/analysis?background=true', json=config))
        result = job['result']['analysis']
        receipt = result['welch_contrasts']
        assert receipt['requested_comparisons'] == 9
        assert receipt['available_p_values'] == 4 and receipt['unavailable_comparisons'] == 5
        assert receipt['coverage'] == 'pointwise' and receipt['confidence_level'] == .9
        table = next(table for table in result['tables'] if table['title'] == 'Welch pairwise contrasts')
        rows = table['rows']
        assert len(rows) == 9
        available = [row for row in rows if row['p_value'] is not None]
        previous = 0.
        for i, row in enumerate(sorted(available, key=lambda row: row['p_value'])):
            first = frame.loc[frame.group.eq(row['first_group']), row['feature']].dropna()
            second = frame.loc[frame.group.eq(row['second_group']), row['feature']].dropna()
            reference = stats.ttest_ind(first, second, equal_var=False)
            bounds = reference.confidence_interval(.9)
            assert row['p_value'] == pytest.approx(reference.pvalue)
            assert [row['ci_lower'], row['ci_upper']] == pytest.approx([bounds.low, bounds.high])
            previous = max(previous, min(1., reference.pvalue * (9 - i)))
            assert row['p_value_holm'] == pytest.approx(previous)
        assert all(row['p_value_holm'] is None for row in rows if row['p_value'] is None)
        widget = {'id': 'pairs', 'kind': 'analysis', 'datasetId': identifier, 'runId': job['id'],
                  'view': 'table', 'tableIndex': result['tables'].index(table),
                  'config': {'kind': 'bar', 'title': 'Requested nine comparisons'}}
        saved = client.put('/api/dashboards/contrast-family', json={'name': 'Contrast family', 'widgets': [widget]})
        assert saved.status_code == 200, saved.text
        board = next(item for item in client.get('/api/dashboards').json() if item['id'] == 'contrast-family')
        assert board['widgets'][0]['runId'] == job['id']
        assert board['widgets'][0]['tableIndex'] == result['tables'].index(table)
        json.dumps(result, allow_nan=False)
