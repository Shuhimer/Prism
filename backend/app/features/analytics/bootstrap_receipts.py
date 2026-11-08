"""Explicit interval-only reporting; never observations or replacement draws."""
import math

FIELDS = frozenset({'feature', 'estimate', 'lower', 'upper', 'estimate_status', 'lower_status',
                    'upper_status', 'estimate_text', 'lower_text', 'upper_text', 'method',
                    'confidence_level', 'resamples', 'resampling_seed', 'cohort_sampling_seed',
                    'selected_rows', 'source_rows', 'eligible_rows', 'excluded_invalid_rows',
                    'constant', 'observation_unit', 'assumption_status', 'tail_replicates',
                    'tail_probability', 'quantile_method', 'coverage', 'low_tail_resolution',
                    'coordinate_type', 'measurement_precision'})
BUDGET = frozenset({'row_budget', 'max_fit_rows', 'family_size', 'resamples', 'work_units_limit',
                    'estimated_family_work_units', 'block_memory_limit_bytes', 'draw_block_rows',
                    'estimated_block_bytes', 'replicate_bank_bytes', 'row_workspace_bytes', 'cohort_seed', 'policy'})
FAMILY = frozenset({'requested_intervals', 'successful_intervals', 'failed_intervals', 'coverage', 'simultaneous'})
COMBINED = FIELDS | frozenset({'column', 'status', 'used_rows', 'dropped_rows', 'selection_method', 'error'})


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def interval_receipt(value):
    if not isinstance(value, dict):return None
    result = {key: item for key, item in value.items() if key in FIELDS and scalar(item)}
    if isinstance(value.get('resource_budget'), dict):
        result['resource_budget'] = {key: item for key, item in value['resource_budget'].items()
                                     if key in BUDGET and scalar(item)}
    return result


def interval_family(value):
    return {key: item for key, item in value.items() if key in FAMILY and scalar(item)} if isinstance(value, dict) else None


def interval_metrics(value):
    receipt = interval_receipt(value)
    if receipt is None:return []
    return [{'label': label, 'value': receipt.get(key), 'status': receipt.get(key + '_status'),
             'text': receipt.get(key + '_text')}
            for key, label in (('estimate', 'Mean estimate'), ('lower', 'CI lower'), ('upper', 'CI upper'))]


def interval_columns(entries):
    projected = []
    for index, entry in enumerate(entries[:30]):
        child = entry.get('result') or {}
        item = {'column_index': index, 'column': entry.get('column'), 'status': entry.get('status'),
                'error': str(entry['error'])[:500] if entry.get('error') else None}
        receipt = interval_receipt(child.get('bootstrap_interval'))
        if receipt is not None:
            # The combined table already carries all interval values and texts.
            # Retain per-column cohort/method/status evidence without duplicating
            # those values or long invariant policy prose thirty times.
            receipt = {key: value for key, value in receipt.items() if key not in {
                'estimate', 'lower', 'upper', 'estimate_text', 'lower_text', 'upper_text', 'measurement_precision'}}
            if 'resource_budget' in receipt:
                receipt['resource_budget'] = {key: value for key, value in receipt['resource_budget'].items() if key != 'policy'}
            item['bootstrap_interval'] = receipt
        projected.append(item)
    return projected


def interval_overview_policy(entries):
    receipt = next((interval_receipt((entry.get('result') or {}).get('bootstrap_interval'))
                    for entry in entries if (entry.get('result') or {}).get('bootstrap_interval')), None)
    return {'interval_values': 'All estimates/bounds/statuses/text are in the combined table.',
            'detail': 'Use column_index for the full authorized per-column receipt.',
            **({'measurement_precision': receipt.get('measurement_precision'),
                'budget_policy': receipt.get('resource_budget', {}).get('policy')} if receipt else {})}


def interval_table(source):
    combined = next((table for table in source.get('tables', []) if table.get('title') == 'Per-column results'), None)
    if combined is not None:
        columns = [name for name in combined.get('columns', []) if name in COMBINED]
        return {'title': 'Per-column results', 'columns': columns,
                'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))}
                         for row in combined.get('rows', [])[:30]]}
    receipt = interval_receipt(source.get('bootstrap_interval'))
    if receipt is None:return None
    row = {key: value for key, value in receipt.items() if key != 'resource_budget'}
    return {'title': 'Bootstrap mean interval', 'columns': list(row), 'rows': [row]}


def selected_interval_table(table):
    columns = [name for name in table.get('columns', []) if name in COMBINED]
    return {'title': table.get('title', 'Bootstrap mean interval'), 'columns': columns,
            'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))}
                     for row in table.get('rows', [])[:30]]}


def public_interval_diagnostics(value, *, include_interval=False):
    """Metadata accompanies a selected artifact without revealing its estimate."""
    receipt = interval_receipt(value)
    if receipt is None:return None
    if include_interval:return receipt
    return {key: item for key, item in receipt.items() if key not in {
        'feature', 'estimate', 'lower', 'upper', 'estimate_text', 'lower_text', 'upper_text'}}


def interval_preflight(value):
    """Keep all column eligibility while avoiding duplicated family policies."""
    if not isinstance(value.get('column_checks'), list):return value
    from .adaptive import public_receipt
    result = {key: value[key] for key in ('valid', 'errors', 'warnings', 'valid_rows', 'scope', 'feature_policy') if key in value}
    result['column_checks'] = []
    for child in value['column_checks'][:30]:
        item = {key: child[key] for key in ('column', 'valid', 'valid_rows', 'errors', 'tail_replicates', 'low_tail_resolution') if key in child}
        selection = public_receipt(child.get('automatic_selection'))
        if selection is not None:item['automatic_selection'] = selection
        cohort = interval_receipt(child.get('cohort_validation'))
        if cohort is not None:
            item['cohort_validation'] = {key: entry for key, entry in cohort.items() if key != 'resource_budget'}
        if 'resource_budget' not in result and isinstance(child.get('resource_budget'), dict):
            result['resource_budget'] = {key: entry for key, entry in child['resource_budget'].items() if key in BUDGET and scalar(entry)}
        result['column_checks'].append(item)
    result['reporting'] = 'All requested column eligibility and cohort counts retained; the shared requested-family resource policy is shown once. Column warnings are combined above.'
    return result
