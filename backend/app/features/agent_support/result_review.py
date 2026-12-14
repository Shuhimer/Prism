"""Interpret authorized aggregate analysis receipts without rereading the dataset."""

from math import isfinite

from ..analytics.methodology import CATEGORIES

CATEGORIES_BY_METHOD = {
    method: category['id'] for category in CATEGORIES for method in category['methods']
}
FORECASTS = {'autoregression', 'arima', 'sarima', 'holt_winters', 'ets', 'prophet', 'garch'}


def _counts(source, *keys):
    return {key: source[key] for key in keys if type(source.get(key)) is int and source[key] >= 0}


def _cohort(result, findings, recommendations):
    if result.get('filters'):
        findings['filters'] = 'Interpret results within the recorded filters.'
    if result.get('column_results'):
        columns = result['column_results']
        findings['column_accounting'] = 'Each column has its own cohort and result status.'
        recommendations['column_accounting'] = 'Read the selected column receipt before comparing estimates or exclusions.'
        return {'basis': 'per_column', 'columns': len(columns),
                'failed_columns': sum(column.get('status') == 'failed' for column in columns)}

    selection = result.get('automatic_selection') or {}
    mode = selection.get('effective_mode')
    cohort = {
        **_counts(result, 'source_rows', 'used_rows', 'population_rows', 'sample_rows', 'dropped_rows'),
        **_counts(selection, 'population_rows', 'eligible_rows', 'selected_rows',
                  'excluded_invalid_rows', 'unselected_eligible_rows'),
    }
    if mode == 'latest':
        cohort['basis'] = 'latest_window'
        findings['window'] = 'Estimates describe the latest ordered window. Earlier observations are outside that window.'
    elif mode == 'sample' or result.get('sampled') is True:
        cohort['basis'] = 'sample'
        findings['sample'] = 'Estimates describe the selected observations. Treat whole-cohort generalizations as uncertain.'
        if selection.get('strategy') == 'stratified':
            findings['sample'] += ' Stratified selection can change the class or group mix.'
    elif mode == 'exact':
        cohort['basis'] = 'exact_selection'
    if cohort.get('excluded_invalid_rows', 0):
        findings['exclusions'] = 'The selection excluded invalid observations, which can include missing or nonfinite required inputs.'
        recommendations['exclusions'] = 'Check whether exclusions are concentrated in important groups or periods before generalizing.'
    elif 'excluded_invalid_rows' not in cohort and cohort.get('dropped_rows', 0):
        findings['exclusions'] = 'The dropped-row count alone cannot establish how many observations were missing or invalid.'
    return cohort


def _metrics(result):
    return {
        metric['label']: metric['value']
        for metric in (result.get('metrics') or [])[:30]
        if isinstance(metric.get('label'), str) and type(metric.get('value')) in (int, float)
        and isfinite(metric['value'])
    }


def _predictive(result, category, metrics, findings, recommendations):
    evaluation = result.get('evaluation') or {}
    kind = evaluation.get('evaluation_kind')
    if kind != 'holdout':
        findings['validation'] = ('The evaluation reused training observations.' if kind == 'training'
                                  else 'The receipt provides no held-out performance evidence.')
        recommendations['validation'] = 'Validate on a separate cohort before relying on predictions.'
        return
    if evaluation.get('assumption_status') == 'unverified_assumptions':
        findings['validation'] = 'Holdout interpretation depends on observation independence, which is unspecified.'
        recommendations['validation'] = 'Check for repeated groups and temporal dependence. Use an appropriate grouped or chronological split if present.'
    if category == 'classification':
        accuracy = metrics.get('Accuracy')
        balanced = metrics.get('Balanced accuracy')
        if accuracy is not None and balanced is not None and accuracy >= balanced + 0.1:
            findings['class_performance'] = 'Overall accuracy substantially exceeds mean per-class recall.'
        recommendations['class_performance'] = 'Review the confusion matrix and per-class support against the costs of each type of error.'
    elif result.get('method') == 'regression_compare':
        recommendations['comparison'] = 'Compare errors on the shared holdout using the metric that reflects the decision cost. Verify rankings on a separate cohort before selecting a model.'
    else:
        r_squared = next((metrics[key] for key in ('Holdout R²', '홀드아웃 R²', 'R²') if key in metrics), None)
        if r_squared is not None and r_squared <= 0:
            findings['baseline'] = 'Holdout R² is nonpositive relative to the holdout mean benchmark.'
            recommendations['baseline'] = 'Compare against a simple deployable baseline before using the fitted model.'
        elif any(entry.get('key') == 'residual_vs_fitted' and entry.get('status') == 'available'
                 for entry in (result.get('available_diagnostics') or [])):
            recommendations['residuals'] = 'Read the residual-versus-fitted diagnostic to check for systematic errors.'


def _forecast(result, metrics, findings, recommendations):
    evaluation = result.get('evaluation') or {}
    if evaluation.get('split') == 'chronological_one_step':
        findings['evaluation_horizon'] = 'The chronological holdout tests one-step predictions. Recursive forecast errors can accumulate across future steps.'
    model_rmse = next((metrics[key] for key in ('Chronological one-step RMSE', 'Chronological holdout RMSE') if key in metrics), None)
    baseline = next((metrics[key] for key in ('Last-value baseline RMSE', 'Last-observation baseline RMSE') if key in metrics), None)
    if model_rmse is not None and baseline is not None and model_rmse >= baseline:
        findings['baseline'] = 'Model holdout RMSE did not improve on the recorded last-value baseline.'
    recommendations['forecast'] = 'Backtest at the intended forecast horizon across multiple ordered origins and compare with a simple baseline.'
    if result.get('method') == 'garch':
        findings['uncertainty'] = 'Conditional volatility is a model estimate. Mean forecast error does not measure volatility calibration.'
    elif any(table.get('title') == 'Regular-series forecast'
             and {'lower', 'upper', 'interval_level'}.issubset(table.get('columns') or [])
             for table in (result.get('tables') or [])):
        findings['uncertainty'] = 'Forecast intervals are conditional on the fitted model. Check empirical coverage at the decision horizon.'
    elif (result.get('forecast') or {}).get('prediction_intervals') == 'not_computed' or result.get('method') in {'ets', 'holt_winters', 'prophet'}:
        findings['uncertainty'] = 'The forecast provides point estimates without prediction intervals.'


def _inference(result, findings, recommendations):
    correction = result.get('multiple_testing') or {}
    if correction and correction.get('status') != 'no_available_p_values':
        findings['multiple_testing'] = 'Use the recorded adjusted results for conclusions across the tested family.'
    if (result.get('interval_family') or {}).get('simultaneous') is False:
        findings['interval_family'] = 'The interval family provides pointwise coverage for individual estimates.'
    if (result.get('bootstrap_interval') or {}).get('low_tail_resolution') is True:
        findings['uncertainty'] = 'The bootstrap interval has low tail resolution at the requested confidence level.'
        recommendations['uncertainty'] = 'Consider more resamples where the analysis budget allows and check sensitivity to the interval method.'
    elif (result.get('mean_inference') or {}).get('interval_status') == 'degenerate_empirical':
        findings['uncertainty'] = 'The recorded mean interval is degenerate because the fitted standard error is zero.'
    else:
        recommendations['inference'] = 'Interpret the effect size and available interval alongside any test statistic or p-value. Check the study design assumptions.'


def review(result):
    """Return a compact review of a successful primary analysis projection."""
    if (result.get('status') != 'succeeded' or result.get('column_status') == 'failed'
            or 'diagnostic_status' in result or 'scenario_output' in result):
        return {}
    method = result.get('method')
    category = CATEGORIES_BY_METHOD.get(method)
    findings, recommendations = {}, {}
    cohort = _cohort(result, findings, recommendations)
    evaluation = result.get('evaluation') or {}
    if evaluation.get('evaluation_kind') == 'holdout':
        cohort.update(_counts(evaluation, 'train_rows', 'test_rows'))
    metrics = _metrics(result)
    if category in {'prediction', 'classification'}:
        _predictive(result, category, metrics, findings, recommendations)
    elif method in FORECASTS:
        _forecast(result, metrics, findings, recommendations)
    elif category == 'testing':
        _inference(result, findings, recommendations)
    elif category == 'clustering':
        silhouette = next((value for label, value in metrics.items() if label.startswith('Silhouette')), None)
        if silhouette is not None and silhouette <= 0:
            findings['separation'] = 'The recorded silhouette is nonpositive, indicating weak separation on its evaluation cohort.'
        if metrics.get('Noise fraction', 0) >= 0.5:
            findings['noise'] = 'At least half the fitted observations were marked as noise.'
        recommendations['clustering'] = 'Check sensitivity to feature scaling and model settings before treating clusters as stable segments.'
    elif category in {'relationships', 'patterns'}:
        findings['interpretation'] = 'Interpret the recorded relationships as associations.'
    elif method == 'kaplan_meier':
        if (result.get('survival') or {}).get('confidence_band') == 'not_computed':
            findings['uncertainty'] = 'The recorded survival curve has no confidence band.'
        recommendations['survival'] = 'Check the number at risk at the time of interest and review the censoring assumptions.'
    elif method == 'cox_ph':
        recommendations['survival'] = 'Check proportional hazards and censoring assumptions before interpreting the fitted hazard ratios.'
    return {'cohort': cohort, 'findings': findings, 'recommendations': recommendations}
