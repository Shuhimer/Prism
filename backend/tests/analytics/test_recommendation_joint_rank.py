"""Recommendations for the sequential review fixture should pass rank preflight."""
import sys
from pathlib import Path

import pytest
from app import storage
from app.features.analytics.feature_candidates import recommend
from app.features.analytics.preflight import check


ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / 'tools') not in sys.path:
    sys.path.insert(0, str(ROOT / 'tools'))
from analysis_model_review.cases import frame as review_frame, request as review_request


@pytest.fixture(autouse=True)
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'catalog.sqlite')


@pytest.mark.parametrize('method', ['hotelling', 'mixed_effects', 'fast_ica'])
def test_auto_recommendation_passes_joint_rank_preflight(method):
    dataset = storage.save('rank review ' + method, review_frame(1))
    request = review_request(method)

    recommendation = recommend(dataset['id'], request)
    selected = recommendation['selected']
    configured = request.model_copy(update={'features': selected})
    preflight = check(dataset['id'], configured)

    assert selected
    if method == 'mixed_effects':
        assert 'mixed_y' not in selected
        assert 'mixed_group4' not in selected
    assert preflight['valid'], preflight['errors']


def test_joint_screening_is_unit_invariant_and_caps_source_rows(tmp_path):
    import pandas as pd

    base = review_frame(1)
    requests = review_request('hotelling')
    selected_by_scale = []
    results = []
    for scale in (1.0, 1e200):
        source = base.copy()
        for name in source.select_dtypes(include='number').columns:
            source[name] = source[name] * scale
        dataset = storage.save(f'scaled rank review {scale}', source)
        result = recommend(dataset['id'], requests)
        selected_by_scale.append(result['selected'])
        results.append(result)

    assert selected_by_scale[0] == selected_by_scale[1]
    assert results[0]['joint_screening']['basis'] == results[1]['joint_screening']['basis']
    assert not {'a', 'event'} <= set(results[0]['selected'])
    assert not {'order', 'customer_id'} <= set(results[0]['selected'])

    oversized = pd.concat([base] * 12, ignore_index=True)
    dataset = storage.save('bounded joint review', oversized)
    result = recommend(dataset['id'], requests)

    assert result['joint_screening']['rows'] <= 2000
    assert result['joint_screening']['row_limit'] == 2000


def test_joint_screening_reaches_independent_predictor_beyond_first_batch():
    import numpy as np
    import pandas as pd
    from app.analysis import AnalysisConfig

    x = np.arange(100, dtype=float)
    independent = np.random.default_rng(6).normal(size=100)
    independent[:20] = np.nan
    frame = pd.DataFrame({f'proxy_{index:02}': x for index in range(65)})
    frame['independent'] = independent
    dataset = storage.save('wide correlated inputs', frame)['id']
    request = AnalysisConfig(method='hotelling')

    result = recommend(dataset, request)
    assert result['selected'] == ['proxy_00', 'independent']
    assert result['joint_screening']['candidate_columns'] == 66
    assert check(dataset, request.model_copy(update={'features': result['selected']}))['valid']
