"""Method-aware checks for the sequential analysis review harness."""
from .science_utils import _need, _evidence, _row_accounting, _table
from .science_inference import _normality, _correlation, _paired_inference, _grouped, _distribution
from .science_models import _model_evidence, _fit_shapes, _optimization


def _pvalue_bounds(value, path='result'):
    checks = []
    if isinstance(value, dict):
        label = str(value.get('label', '')).lower()
        if 'p-value' in label and value.get('value') is not None:
            _need(0 <= float(value['value']) <= 1, f'{path}.value outside [0,1]')
            checks.append(path+'.value')
        for key, child in value.items():
            if key == 'label':
                continue
            if key in {'p_value', 'pvalue'} and child is not None:
                _need(0 <= float(child) <= 1, f'{path}.{key} outside [0,1]')
                checks.append(path+'.'+key)
            checks.extend(_pvalue_bounds(child, path+'.'+str(key)))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            checks.extend(_pvalue_bounds(child, f'{path}[{index}]'))
    return checks


def verify(frame, spec, result):
    """Return named assertions; unsupported result shapes fail loudly."""
    evidence = [_row_accounting(frame, spec, result)]
    if result.get('column_results'):
        comparison = _table(result, 'Per-column results')
        _need(comparison is not None, f'{spec.method}: batched result lacks its per-column comparison table')
        table_rows = {row.get('column'): row for row in comparison.get('rows', [])}
        entries = result['column_results']
        requested = [entry.get('column') for entry in entries]
        _need(len(requested) == len(set(requested)) and set(requested) == set(spec.features),
              f'{spec.method}: batched child columns differ from requested columns')
        raw = {}
        failures = 0
        for entry in entries:
            column = entry['column']; row = table_rows.get(column)
            _need(row is not None, f'{spec.method}/{column}: comparison row is missing')
            if entry.get('status') != 'succeeded':
                _need(bool(entry.get('error')), f'{spec.method}/{column}: failed child has no reason')
                failures += 1
                continue
            child = entry['result']
            child_spec = spec.model_copy(update={'features': [column]})
            evidence.extend({'check':f'{column}.{fact["check"]}', **{k:v for k,v in fact.items() if k!='check'}}
                             for fact in verify(frame, child_spec, child))
            p = next((metric.get('value') for metric in child.get('metrics', [])
                      if str(metric.get('label', '')).lower() == 'p-value'), None)
            if p is not None: raw[column] = float(p)
        if raw:
            expected = {}; previous = 0.0; family = len(entries)
            for rank, (column, p) in enumerate(sorted(raw.items(), key=lambda pair: pair[1])):
                previous = max(previous, min(1.0, p * (family-rank)))
                expected[column] = previous
            for column, value in expected.items():
                _need(column in table_rows and table_rows[column].get('p-value (Holm)') is not None,
                      f'{spec.method}/{column}: Holm result is missing')
                if not result.get('sampled'):
                    from .science_utils import _close
                    _close(table_rows[column]['p-value (Holm)'], value, f'{spec.method}/{column} Holm p-value')
        evidence.append(_evidence('column_batch_scope_and_family', requested=len(entries),
                                  successful=len(entries)-failures, failed=failures,
                                  holm_family_size=len(entries) if raw else None))
        return evidence
    method = spec.method
    pvalues = _pvalue_bounds(result)
    if pvalues: evidence.append(_evidence('nested_p_value_bounds', count=len(pvalues)))
    evidence.extend(_normality(frame, spec, result))
    if method == 'correlation': evidence.extend(_correlation(frame, spec, result))
    if method in {'kendall','paired_t','wilcoxon','friedman'}: evidence.extend(_paired_inference(frame, spec, result))
    if method in {'ttest','anova','levene','mannwhitney','kruskal'}: evidence.extend(_grouped(frame, spec, result))
    if method in {'ecdf','qq'}: evidence.extend(_distribution(frame, spec, result))
    evidence.extend(_model_evidence(frame, spec, result))
    evidence.extend(_fit_shapes(spec, result))
    evidence.extend(_optimization(frame, spec, result))
    if method == 'descriptive':
        table = next((x for x in result.get('tables', []) if '기술 통계' in x.get('title','') or 'descriptive' in x.get('title','').lower()), None)
        _need(table is not None, 'descriptive result has no summary table')
        names = {row.get('column') for row in table['rows']}
        _need(set(spec.features) <= names, 'descriptive summary omits selected columns')
        evidence.append(_evidence('descriptive_selected_column_coverage', columns=len(names)))
    if method == 'distribution_fit':
        metrics = {str(row.get('label')): row.get('value') for row in result.get('metrics', [])}
        _need('Fitted CDF KS distance (no p-value)' in metrics, 'distribution fit lacks its explicitly descriptive CDF distance')
        _need(not any(str(row.get('label', '')).lower() == 'p-value' or
                      str(row.get('label', '')).lower().startswith('p-value (')
                      for row in result.get('metrics', [])),
              'fitted-parameter KS distance must not be presented as a calibrated p-value')
        evidence.append(_evidence('fitted_distribution_no_invalid_ks_pvalue'))
    _need(evidence, f'{method}: no science or result-semantic check was applied')
    return evidence
