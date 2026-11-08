"""Safe per-feature KS inference and batch evidence, excluding ECDF points."""
import math

from .adaptive import public_receipt

FIELDS = frozenset({'feature', 'statistic', 'p_value', 'p_status', 'requested_p_method',
                    'actual_p_method', 'fallback_reason', 'alternative', 'statistic_location',
                    'statistic_sign', 'ties_present', 'tie_count', 'selected_rows',
                    'coordinate_type', 'projection_warning', 'source_measurement_dtype'})
GROUP_FIELDS = frozenset({'label', 'source_rows', 'eligible_rows', 'selected_rows'})
COMBINED_FIELDS = frozenset({'column', 'status', 'used_rows', 'dropped_rows', 'selection_method',
                            'selected_rows', 'D', 'KS D', 'KS statistic', 'statistic', 'p-value',
                            'p-value (Holm)', 'p_status', 'requested_p_method', 'actual_p_method',
                            'group_counts', 'error'})


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def groups(value):
    return [{key: item for key, item in group.items() if key in GROUP_FIELDS and scalar(item)}
            for group in value[:2] if isinstance(group, dict)] if isinstance(value, list) else []


def public_ks_receipt(value):
    if not isinstance(value, dict):
        return None
    result = {key: item for key, item in value.items() if key in FIELDS and scalar(item)}
    if isinstance(value.get('group_counts'), list):
        result['group_counts'] = groups(value['group_counts'])
    for key, allowed in {
        'gap': {'location', 'first_cdf', 'second_cdf', 'signed_gap'},
        'ecdf_display': {'mode', 'displayed_points', 'selected_rows', 'point_limit', 'critical_location_retained'},
    }.items():
        if isinstance(value.get(key), dict):
            result[key] = {name: item for name, item in value[key].items() if name in allowed and scalar(item)}
    return result


def public_ks_selection(value):
    result = public_receipt(value)
    if result is not None and isinstance(value.get('group_counts'), list):
        result['group_counts'] = groups(value['group_counts'])
    if result is not None and isinstance(value.get('groups'), list):
        result['groups'] = groups(value['groups'])
    return result


def public_ks_columns(entries):
    result = []
    for index, entry in enumerate(entries[:30]):
        child = entry.get('result') or {}
        item = {'column_index': index, 'column': entry.get('column'), 'status': entry.get('status'),
                'error': str(entry['error'])[:500] if entry.get('error') else None,
                'used_rows': child.get('used_rows'), 'dropped_rows': child.get('dropped_rows'),
                'has_plot': bool(child.get('plot')),
                'metrics': [{'label': metric['label'], 'value': metric.get('value')}
                            for metric in child.get('metrics', [])
                            # Raw p already lives with its status in ks_test;
                            # retain only its Holm counterpart here.
                            if metric.get('label') == 'p-value (Holm)']}
        receipt = public_ks_receipt(child.get('ks_test'))
        if receipt is not None:
            item['ks_test'] = receipt
        selection = public_ks_selection(child.get('automatic_selection'))
        if selection is not None:
            # ks_test already carries the same ordered group counts. Avoid
            # repeating them for every child and exhausting the tool wire limit
            # when all 30 independently analyzed features are requested.
            if receipt is not None and 'group_counts' in receipt:
                selection.pop('group_counts', None)
                selection.pop('groups', None)
            item['automatic_selection'] = selection
        correction = child.get('multiple_testing')
        if isinstance(correction, dict):
            item['multiple_testing'] = {key: value for key, value in correction.items()
                                        if key in {'method', 'family_size'} and scalar(value)}
        result.append(item)
    return result


def public_ks_combined_table(tables):
    table = next((table for table in tables if table.get('title') == 'Per-column results'), None)
    if table is None:
        return None
    columns = [name for name in table.get('columns', []) if name in COMBINED_FIELDS]
    return {'title': 'Per-column results', 'columns': columns,
            'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))}
                     for row in table.get('rows', [])[:30]]}
