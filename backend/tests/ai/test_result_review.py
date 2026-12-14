import json

import pytest

from app.features.agent_support.result_review import review


def _review(method, **receipt):
    return review({'method': method, 'status': 'succeeded', **receipt})


def test_sampled_classifier_distinguishes_missingness_and_selection():
    result = _review(
        'logistic_classification',
        source_rows=1000, used_rows=100, dropped_rows=900,
        filters=[{'column': 'private filter value'}],
        automatic_selection={
            'strategy': 'stratified', 'effective_mode': 'sample', 'population_rows': 1000,
            'eligible_rows': 990, 'selected_rows': 100, 'excluded_invalid_rows': 10,
            'unselected_eligible_rows': 890,
            'groups': [{'label': 'private class name'}],
        },
        evaluation={
            'evaluation_kind': 'holdout', 'assumption_status': 'unverified_assumptions',
            'train_rows': 80, 'test_rows': 20,
        },
        metrics=[{'label': 'Accuracy', 'value': 0.9}, {'label': 'Balanced accuracy', 'value': 0.5}],
    )

    assert result['cohort']['basis'] == 'sample'
    assert result['cohort']['excluded_invalid_rows'] == 10
    assert result['cohort']['unselected_eligible_rows'] == 890
    assert result['cohort']['test_rows'] == 20
    assert {'sample', 'filters', 'exclusions', 'validation', 'class_performance'} <= result['findings'].keys()
    encoded = json.dumps(result)
    assert 'private' not in encoded
    assert len(encoded) < 1500


def test_legacy_drop_count_and_batched_sample_do_not_imply_joint_missingness():
    legacy = _review('descriptive', source_rows=200, used_rows=50, sampled=True, dropped_rows=150)
    assert 'excluded_invalid_rows' not in legacy['cohort']
    assert 'alone cannot establish' in legacy['findings']['exclusions']

    batch = _review(
        'bootstrap_mean_ci', source_rows=200, sample_rows=50, sampled=True,
        column_results=[{'status': 'succeeded'}, {'status': 'failed'}],
        interval_family={'simultaneous': False},
    )
    assert batch['cohort'] == {'basis': 'per_column', 'columns': 2, 'failed_columns': 1}
    assert 'sample' not in batch['findings']
    assert 'pointwise coverage' in batch['findings']['interval_family']


def test_regression_distinguishes_training_from_holdout_metrics():
    metrics = [{'label': '홀드아웃 R²', 'value': -0.05}]
    training = _review('ridge', evaluation={'evaluation_kind': 'training', 'test_rows': 5}, metrics=metrics)
    assert 'reused training' in training['findings']['validation']
    assert 'baseline' not in training['findings']
    assert 'test_rows' not in training['cohort']

    holdout = _review('ridge', evaluation={'evaluation_kind': 'holdout'}, metrics=metrics)
    assert 'nonpositive' in holdout['findings']['baseline']
    assert 'simple deployable baseline' in holdout['recommendations']['baseline']


def test_forecast_uses_recorded_window_baseline_and_validation_horizon():
    result = _review(
        'autoregression',
        automatic_selection={'effective_mode': 'latest', 'population_rows': 80, 'selected_rows': 50},
        evaluation={'evaluation_kind': 'holdout', 'split': 'chronological_one_step'},
        forecast={'prediction_intervals': 'not_computed'},
        metrics=[
            {'label': 'Chronological one-step RMSE', 'value': 3},
            {'label': 'Last-value baseline RMSE', 'value': 3},
        ],
    )
    assert result['cohort']['basis'] == 'latest_window'
    assert 'sample' not in result['findings']
    assert 'one-step' in result['findings']['evaluation_horizon']
    assert 'did not improve' in result['findings']['baseline']
    assert 'without prediction intervals' in result['findings']['uncertainty']
    assert 'multiple ordered origins' in result['recommendations']['forecast']


def test_forecast_bounds_require_the_recorded_interval_columns():
    result = _review('arima', tables=[
        {'title': 'Regular-series forecast', 'columns': ['lower', 'upper', 'interval_level']},
    ])
    assert 'conditional on the fitted model' in result['findings']['uncertainty']
    volatility = _review('garch', tables=[
        {'title': 'Regular-series forecast', 'columns': ['conditional_standard_deviation']},
    ])
    assert 'volatility calibration' in volatility['findings']['uncertainty']


def test_inference_checks_recorded_resolution_and_correction_status():
    bootstrap = _review('bootstrap_mean_ci', bootstrap_interval={'low_tail_resolution': True})
    assert 'low tail resolution' in bootstrap['findings']['uncertainty']
    assert 'more resamples' in bootstrap['recommendations']['uncertainty']
    welch = _review('welch_anova', multiple_testing={'method': 'Holm', 'status': 'no_available_p_values'})
    assert 'multiple_testing' not in welch['findings']


@pytest.mark.parametrize('receipt', [
    {'status': 'failed'}, {'status': 'queued'}, {'column_status': 'failed'},
    {'diagnostic_status': 'available'}, {'scenario_output': {}},
])
def test_secondary_or_unavailable_results_have_no_model_review(receipt):
    assert review({'status': 'succeeded', 'method': 'descriptive', **receipt}) == {}


def test_shared_result_tool_reviews_the_authorized_projection(monkeypatch):
    from app import agent
    from app.features.agent_support import shared_tools

    analysis = {
        'method': 'descriptive', 'used_rows': 40, 'source_rows': 50, 'dropped_rows': 10,
        'automatic_selection': {'effective_mode': 'exact', 'excluded_invalid_rows': 10},
        'plot': {'points': [{'label': 'private observation'}]},
    }

    def get_job(job_id):
        assert job_id == 'analysis-job'
        return {
            'id': job_id, 'kind': 'analysis', 'status': 'succeeded',
            'result': {'analysis': analysis},
        }

    monkeypatch.setattr(agent.jobs, 'get', get_job)
    result = shared_tools.execute(
        'get_analysis_result', agent.AnalysisResultTool(job_id='analysis-job'), deadline=None,
    )

    assert result['quality_review']['cohort']['used_rows'] == 40
    assert result['quality_review']['cohort']['excluded_invalid_rows'] == 10
    assert 'private observation' not in json.dumps(result)
