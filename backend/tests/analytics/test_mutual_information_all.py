import json
import time

import numpy as np
import pandas as pd

from app import analysis_runs, jobs, storage
from app.analysis import AnalysisConfig, run
from app.features.datasets.api import analysis, validate_analysis


def _config(**changes):
    return {'method': 'mutual_information', 'target': 'Y "outcome"',
            'algorithm_parameters': {'predictor_scope': 'all_numeric'}, **changes}


def test_wide_mutual_information_keeps_late_features_in_saved_result(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(81)
    target = rng.normal(size=96)
    data = {f'x{i:04d}': rng.normal(size=96) for i in range(1_003)}
    data['x0000'][48:] = np.nan
    data['x0001'][:48] = np.nan
    data['constant'] = 3.
    data['text'] = 'ignored'
    data['Y "outcome"'] = target
    data['late "signal"'] = -2 * target + 3
    dataset = storage.save('Wide numeric source', pd.DataFrame(data))['id']
    checked = validate_analysis(dataset, _config())
    assert checked['valid'], checked
    submission = analysis(dataset, AnalysisConfig(**_config()), background=True)
    assert submission.status_code == 202
    job_id = json.loads(submission.body)['id']
    deadline = time.monotonic() + 30
    job = jobs.get(job_id)
    while job['status'] in {'queued', 'running'} and time.monotonic() < deadline:
        time.sleep(.05)
        job = jobs.get(job_id)
    assert job['status'] == 'succeeded', job
    result = analysis_runs.get(job_id)['result']
    rows = result['tables'][0]['rows']
    assert len(rows) == 1_005
    assert rows[0]['feature'] == 'late "signal"'
    assert rows[0]['fitted_rows'] == 96
    by_name = {row['feature']: row for row in rows}
    assert by_name['x0000']['fitted_rows'] == by_name['x0001']['fitted_rows'] == 48
    assert by_name['constant']['status'] == 'Constant predictor'
    assert by_name['constant']['mutual_information'] is None
    assert 'text' not in by_name and 'Y "outcome"' not in by_name
    assert result['parameters']['features'] == []
    assert result['used_rows'] is None and result['dropped_rows'] is None
    assert len(result['plot']['data']) == 40


def test_sampled_pairwise_mutual_information_is_seeded_and_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')
    rng = np.random.default_rng(242)
    target = rng.normal(size=200)
    first = target.copy()
    first[:100] = np.nan
    second = target * -2
    second[100:] = np.inf
    data = {f'x{i:02d}': rng.normal(size=200) for i in range(33)}
    data.update({'last A': first, 'last B': second, 'Y "outcome"': target})
    frame = pd.DataFrame(data)
    config = AnalysisConfig(**_config(execution_mode='sample', sample_size=50))
    result = run(frame, config)
    rows = result['tables'][0]['rows']
    scores = {row['feature']: row for row in rows}
    assert result['sampled'] and result['automatic_selection']['limit'] == 50
    assert result['automatic_selection']['seed'] == 42
    assert all(row['fitted_rows'] == 50 for row in rows)
    assert scores['last A']['eligible_rows'] == scores['last B']['eligible_rows'] == 100
    assert scores['last A']['mutual_information'] > 1.5
    assert scores['last B']['mutual_information'] > 1.5
    assert run(frame, config)['tables'][0]['rows'] == rows
