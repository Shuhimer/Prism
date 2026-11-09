"""Numerical references for classical inference and distribution outputs."""
import numpy as np
import pandas as pd
from scipy import stats
from .science_utils import _need, _evidence, _finite, _metric, _table, _close, _children

def _normality(frame, spec, result):
    evidence = []
    for column, child in _children(spec, result):
        if child.get('sampled') or result.get('sampled'):
            continue
        values = _finite(frame, column)
        if spec.method in {'normality', 'dagostino_normality'}:
            reference = stats.shapiro(values) if spec.method == 'normality' else stats.normaltest(values)
            label = 'Shapiro–Wilk W' if spec.method == 'normality' else 'D’Agostino–Pearson K²'
            _close(_metric(child, label), reference.statistic, f'{column} statistic')
            _close(_metric(child, 'p-value'), reference.pvalue, f'{column} p-value')
            evidence.append(_evidence('per_column_normality_reference', column=column, n=len(values),
                                      statistic=float(reference.statistic), p_value=float(reference.pvalue)))
        elif spec.method == 'anderson_normality':
            reference = stats.anderson(values, dist='norm')
            _close(_metric(child, 'Anderson–Darling A²'), reference.statistic, f'{column} Anderson statistic')
            table = _table(child, 'Normal-reference critical levels')
            _need(table is not None and len(table['rows']) == len(reference.critical_values),
                  f'{column}: Anderson critical-level table is incomplete')
            for row, critical in zip(table['rows'], reference.critical_values):
                _close(row.get('critical_value'), critical, f'{column} Anderson critical value')
            evidence.append(_evidence('per_column_anderson_reference', column=column, n=len(values)))
    return evidence


def _correlation(frame, spec, result):
    table = _table(result, '상관계수') or _table(result, 'Correlation matrix')
    counts = _table(result, 'Pairwise observation counts')
    _need(table is not None and counts is not None, 'correlation must retain coefficients and pairwise counts')
    coef = {row['column']: row for row in table['rows']}
    nrows = {row['column']: row for row in counts['rows']}
    if result.get('sampled'):
        for a in spec.features:
            for b in spec.features:
                _need(0 <= int(nrows[a][b]) <= result.get('sample_rows', len(frame)), f'{a}/{b}: invalid sampled pair count')
        return [_evidence('sampled_pair_counts', pairs=len(spec.features)*(len(spec.features)-1)//2)]
    data = frame[list(spec.features)].replace([np.inf, -np.inf], np.nan)
    reference = data.corr(method=spec.correlation, min_periods=3)
    checked = 0
    for a in spec.features:
        for b in spec.features:
            count = int(data[[a, b]].dropna().shape[0])
            _need(int(nrows[a][b]) == count, f'{a}/{b}: pair count {nrows[a][b]} != {count}')
            expected = reference.loc[a, b]
            actual = coef[a][b]
            if pd.isna(expected):
                _need(actual is None, f'{a}/{b}: unavailable coefficient must be null, got {actual!r}')
            else:
                _close(actual, expected, f'{a}/{b} correlation')
            checked += 1
    return [_evidence('pairwise_correlation_reference', matrix_cells=checked)]


def _paired_inference(frame, spec, result):
    if result.get('sampled'):
        return []
    method = spec.method
    data = frame[list(spec.features)].replace([np.inf, -np.inf], np.nan).dropna()
    if method == 'kendall':
        reference = stats.kendalltau(data.iloc[:, 0], data.iloc[:, 1])
        _close(_metric(result, 'Kendall tau-b'), reference.statistic, 'Kendall tau-b')
        _close(_metric(result, 'p-value'), reference.pvalue, 'Kendall p-value')
    elif method == 'paired_t':
        reference = stats.ttest_rel(data.iloc[:, 0], data.iloc[:, 1])
        _close(_metric(result, 'p-value'), reference.pvalue, 'paired t p-value')
    elif method == 'wilcoxon':
        a, b = data.iloc[:, 0].to_numpy(), data.iloc[:, 1].to_numpy()
        reference = stats.wilcoxon(a, b, zero_method='wilcox', correction=True, method='approx')
        _close(_metric(result, 'p-value'), reference.pvalue, 'Wilcoxon p-value')
    elif method == 'friedman':
        reference = stats.friedmanchisquare(*(data[column] for column in spec.features))
        _close(_metric(result, 'p-value'), reference.pvalue, 'Friedman p-value')
    else:
        return []
    return [_evidence('paired_test_reference', method=method, complete_rows=len(data), p_value=float(reference.pvalue))]


def _grouped(frame, spec, result):
    if result.get('sampled'):
        return []
    evidence = []
    for column, child in _children(spec, result):
        valid = frame.loc[frame[spec.group].notna()]
        groups = [part[column].replace([np.inf, -np.inf], np.nan).dropna().to_numpy()
                  for _, part in valid.groupby(spec.group, sort=False, observed=True)]
        if spec.method == 'kruskal':
            groups = [values for values in groups if len(values) >= 5]
        minimum = 2 if spec.method in {'anova', 'mannwhitney','ttest'} else 3 if spec.method == 'levene' else 5
        expected_groups = 2 if spec.method in {'ttest','mannwhitney'} else None
        if len(groups) < 2 or expected_groups and len(groups) != expected_groups or min(map(len, groups)) < minimum:
            continue
        if spec.method == 'ttest': reference = stats.ttest_ind(*groups, equal_var=False)
        elif spec.method == 'anova': reference = stats.f_oneway(*groups)
        elif spec.method == 'levene': reference = stats.levene(*groups, center='median')
        elif spec.method == 'mannwhitney': reference = stats.mannwhitneyu(*groups, alternative='two-sided', method='asymptotic')
        elif spec.method == 'kruskal': reference = stats.kruskal(*groups)
        else: continue
        actual = _metric(child, 'p-value')
        if np.isfinite(reference.pvalue):
            _close(actual, reference.pvalue, f'{spec.method}/{column} p-value')
            evidence.append(_evidence('grouped_test_reference', method=spec.method, column=column,
                                      p_value=float(reference.pvalue)))
        else:
            _need(actual is None, f'{spec.method}/{column}: non-finite reference p-value must be unavailable')
            evidence.append(_evidence('grouped_test_unavailable_reference', method=spec.method, column=column))
    return evidence


def _distribution(frame, spec, result):
    evidence = []
    for column, child in _children(spec, result):
        plot = child.get('plot') or {}
        if spec.method == 'ecdf':
            groups = {}
            for point in plot.get('data') or []:
                groups.setdefault(point.get('group'), []).append(point)
            _need(groups, f'{column}: ECDF has no displayed points')
            for label, points in groups.items():
                xs = [float(row['x']) for row in points]
                ys = [float(row.get('value', row.get('y'))) for row in points]
                _need(all(a <= b for a, b in zip(xs, xs[1:])), f'{column}/{label}: ECDF x coordinates decrease')
                _need(all(a <= b for a, b in zip(ys, ys[1:])), f'{column}/{label}: ECDF cumulative probability decreases')
                _need(ys[-1] == 1.0, f'{column}/{label}: ECDF endpoint is not one')
        elif spec.method == 'qq':
            metadata = plot.get('qq') or {}
            points = plot.get('data') or []
            _need(points or metadata.get('groups'), f'{column}: QQ plot has no points or group receipts')
            for group in metadata.get('groups', []):
                _need(group.get('valid_rows', 0) > 0, f'{column}: QQ group has no finite observations')
            ranks = [row['rank'] for row in points if row.get('rank') is not None]
            _need(all(a < b for a, b in zip(ranks, ranks[1:])), f'{column}: QQ ranks are not strictly increasing')
            for segment in metadata.get('reference_segments', []):
                _need(segment.get('q1') is not None and segment.get('q3') is not None and segment['q1'] < segment['q3'],
                      f'{column}: QQ reference quartiles are invalid')
        evidence.append(_evidence(f'{spec.method}_distribution_shape', column=column))
    return evidence
