"""Cohort, fitted-model, survival, forecast and solver result invariants."""
import math
import numpy as np
import pandas as pd
from .science_utils import _need, _evidence, _metric, _table, _close

def _model_evidence(frame, spec, result):
    method = spec.method
    evidence = []
    evaluation = result.get('evaluation') or {}
    if evaluation.get('evaluation_kind') == 'holdout':
        train, test = evaluation.get('train_rows'), evaluation.get('test_rows')
        _need(isinstance(train, int) and isinstance(test, int) and train > 0 and test > 0,
              f'{method}: holdout train/test counts must both be positive')
        if method not in {'autoregression'} and result.get('used_rows') is not None:
            _need(train + test == result['used_rows'], f'{method}: holdout rows do not sum to fitted cohort')
        evidence.append(_evidence('holdout_partition_counts', train=train, test=test))
    if result.get('classification'):
        confusion = _table(result, 'Confusion matrix (actual rows, predicted columns)')
        _need(confusion is not None, f'{method}: classification receipt lacks a confusion matrix')
        actual_label = confusion.get('columns', ['actual'])[0]
        counts = [int(value) for row in confusion['rows'] for key, value in row.items() if key != actual_label]
        _need(sum(counts) == int(evaluation.get('test_rows', -1)), f'{method}: confusion matrix does not account for holdout rows')
        for label in ('Accuracy', 'Balanced accuracy', 'Macro F1'):
            value = _metric(result, label)
            if value is not None:
                _need(0 <= float(value) <= 1, f'{method}: {label} is outside [0,1]')
        for item in result.get('metrics') or []:
            if str(item.get('label', '')).startswith('ROC AUC') and item.get('value') is not None:
                _need(0 <= float(item['value']) <= 1, f'{method}: ROC AUC is outside [0,1]')
        evidence.append(_evidence('classification_holdout_conservation', test_rows=sum(counts)))
    simulation = result.get('simulation') or {}
    if simulation and spec.features and simulation.get('features') is not None:
        if method == 'autoregression':
            lags = int(spec.hyperparameters.lags)
            expected = [f'lag_{index}' for index in range(1, lags + 1)]
            _need(list(simulation['features']) == expected,
                  'autoregression: portable scenario coordinates must match configured lag order')
            _need(simulation.get('target') == spec.features[0],
                  'autoregression: portable scenario target must match the selected measured series')
            evidence.append(_evidence('lag_scenario_contract', features=expected, target=spec.features[0]))
        else:
            _need(list(simulation['features']) == list(spec.features), f'{method}: scenario feature order differs from selected features')
            evidence.append(_evidence('scenario_feature_contract', features=list(simulation['features'])))
    if method in {'kaplan_meier'}:
        plot = result.get('plot') or {}
        probabilities = [float(point['value']) for point in plot.get('data', [])]
        _need(probabilities and probabilities[0] == 1.0 and all(0 <= p <= 1 for p in probabilities),
              'Kaplan–Meier curve must start at one and stay in [0,1]')
        _need(all(a + 1e-14 >= b for a, b in zip(probabilities, probabilities[1:])), 'Kaplan–Meier survival curve increases')
        survival = result.get('survival') or {}
        _need(survival.get('events', 0) + survival.get('censored', 0) == result.get('used_rows'),
              'Kaplan–Meier events and censoring do not account for used rows')
        evidence.append(_evidence('survival_curve_and_event_accounting', points=len(probabilities)))
    if method in {'arima', 'sarima', 'ets', 'holt_winters', 'prophet', 'autoregression'}:
        forecast = _table(result, 'Regular-series forecast') or _table(result, 'Recursive forecast')
        if forecast:
            rows = forecast['rows']
            _need(rows and [row['step'] for row in rows] == list(range(1, len(rows)+1)), f'{method}: forecast steps are not contiguous from one')
            from app.features.analytics.additional.contracts import parameters
            horizon = spec.hyperparameters.horizon if method == 'autoregression' else parameters(spec).get('horizon')
            _need(len(rows) == horizon, f'{method}: forecast horizon {len(rows)} differs from request {horizon}')
            order_column = getattr(spec, 'order_column', '')
            if order_column and order_column in frame:
                future = [row['order'] for row in rows]
                observed = frame[order_column].dropna()
                if pd.api.types.is_datetime64_any_dtype(observed):
                    last_observed = pd.to_datetime(observed, utc=True).max()
                    last_future = pd.to_datetime(future[-1], utc=True)
                    _need(last_future > last_observed, f'{method}: forecast order does not extend beyond observations')
                elif pd.api.types.is_numeric_dtype(observed):
                    _need(float(future[-1]) > float(observed.max()), f'{method}: forecast order does not extend beyond observations')
            evidence.append(_evidence('future_forecast_steps', steps=len(rows)))
    if method == 'seasonal_decompose':
        decomposition = result.get('decomposition') or {}
        _need(decomposition.get('reconstruction_status') == 'finite' and
              math.isfinite(float(decomposition.get('reconstruction_error', math.inf))),
              'seasonal decomposition reconstruction is not finite')
        evidence.append(_evidence('decomposition_reconstruction', error=decomposition['reconstruction_error']))
    return evidence


def _fit_shapes(spec, result):
    method = spec.method
    evidence = []
    if method in {'kmeans','dbscan','minibatch_kmeans','agglomerative_clustering','spectral_clustering','birch'}:
        table = (_table(result, 'Cluster sizes') or _table(result, '집단별 행 수'))
        _need(table is not None, f'{method}: cluster-size table is missing')
        rows = table['rows']; key = 'observations' if rows and 'observations' in rows[0] else 'count'
        fitted = _metric(result, 'Fitted observations') or result.get('used_rows')
        _need(fitted is not None and sum(int(row[key]) for row in rows) == int(fitted),
              f'{method}: cluster sizes do not sum to fitted observations')
        evidence.append(_evidence('cluster_size_conservation', clusters=len(rows), observations=int(fitted)))
    if method == 'hdbscan':
        receipt = result.get('density_model') or {}
        _need(receipt, 'HDBSCAN density receipt is absent')
        represented = (int(receipt.get('profiled_members', 0)) + int(receipt.get('omitted_clustered_members', 0))
                       + int(receipt.get('noise_count', 0)))
        _need(represented == int(receipt.get('fitted_rows', -1)), 'HDBSCAN clusters plus noise do not conserve fitted rows')
        evidence.append(_evidence('density_cluster_noise_conservation', rows=represented))
    if method == 'gaussian_mixture':
        table = _table(result, 'Component weights')
        if table:
            assigned = sum(int(row['assigned_rows']) for row in table['rows'])
            fitted = result.get('mixture_model', {}).get('fitted_rows')
            _need(fitted is not None and assigned == fitted, 'mixture allocation does not conserve fitted rows')
            evidence.append(_evidence('mixture_allocation_conservation', rows=assigned))
    if method in {'robust_zscore','iqr_outliers','hbos','one_class_svm','isolation_forest','lof'}:
        flagged = _metric(result, 'Flagged observations')
        if flagged is None: flagged = _metric(result, 'Anomalies')
        if flagged is None: flagged = _metric(result, '이상치')
        used = result.get('used_rows')
        if flagged is not None and used is not None:
            _need(0 <= int(flagged) <= int(used), f'{method}: flagged count exceeds selected observations')
            evidence.append(_evidence('anomaly_count_bounds', flagged=int(flagged), used=int(used)))
    if method in {'nmf','truncated_svd','pca','kernel_pca','fast_ica','tsne','umap'}:
        components = _metric(result, 'Components')
        if components is not None:
            maximum = max(2, len(spec.features)) if method in {'tsne', 'umap'} else len(spec.features)
            _need(1 <= int(components) <= maximum, f'{method}: component count exceeds allowed display dimensions')
            evidence.append(_evidence('embedding_dimension_bounds', components=int(components), features=len(spec.features)))
        weights = (_table(result, 'Component weights') or _table(result, '성분 가중치'))
        if weights and weights['rows']:
            if 'component' in weights['rows'][0] and 'feature' in weights['rows'][0]:
                observed = {row['feature'] for row in weights['rows']}
                _need(observed == set(spec.features), f'{method}: component weight table does not cover selected features')
                dimension = len({row['component'] for row in weights['rows']})
            else:
                observed = {row['feature'] for row in weights['rows']}
                _need(observed == set(spec.features), f'{method}: component table does not cover selected features')
                dimension = sum(str(key).startswith(('PC', 'component_')) for key in weights.get('columns', []))
            _need(0 < dimension <= len(spec.features), f'{method}: component table dimension is invalid')
            evidence.append(_evidence('component_table_dimensions', components=dimension, features=len(observed)))
    if method in {'association_rules','fpgrowth','eclat'}:
        table = _table(result, 'Association rules (top 1,000 by lift)')
        if table is None: table = next((x for x in result.get('tables', []) if 'association rules' in x.get('title','').lower()), None)
        if table:
            for row in table['rows']:
                _need(0 <= float(row['support']) <= 1 and 0 <= float(row['confidence']) <= 1,
                      f'{method}: support/confidence outside [0,1]')
            evidence.append(_evidence('association_rule_probability_bounds', rules=len(table['rows'])))
    return evidence


def _optimization(frame, spec, result):
    if spec.method not in {'linear_programming', 'mixed_integer_programming'}:
        return []
    table = _table(result, 'Decision solution')
    if table is None:
        _need(not any(metric.get('label') == 'Objective value' for metric in result.get('metrics', [])),
              'optimization reports an objective without a decision solution')
        return [_evidence('optimization_no_solution_receipt')]
    values = {row['variable']: float(row['solution']) for row in table['rows']}
    x = frame[list(spec.features)].to_numpy(dtype=float)
    rhs = pd.to_numeric(frame[spec.target], errors='raise').to_numpy(dtype=float)
    relations = frame[spec.group].astype(str).str.strip().tolist() if spec.group else ['<='] * len(frame)
    lhs = x @ np.array([values[name] for name in spec.features])
    for actual, bound, relation in zip(lhs, rhs, relations):
        if relation in {'<=', '≤', 'le'}: ok = actual <= bound + 1e-6*(1+abs(bound))
        elif relation in {'>=', '≥', 'ge'}: ok = actual >= bound - 1e-6*(1+abs(bound))
        else: ok = abs(actual-bound) <= 1e-6*(1+abs(bound))
        _need(ok, f'optimization solution violates constraint {actual} {relation} {bound}')
    objective = sum(float(spec.objective.get(name, 0.))*values[name] for name in spec.features)
    _close(_metric(result, 'Objective value'), objective, 'optimization objective')
    if spec.method == 'mixed_integer_programming':
        for name in spec.integer_features:
            _need(abs(values[name] - round(values[name])) <= 1e-6, f'MILP variable {name} is not integral')
    return [_evidence('optimization_constraint_and_objective_check', objective=objective, constraints=len(rhs))]

