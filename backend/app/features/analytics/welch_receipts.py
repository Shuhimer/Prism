"""Explicit Welch aggregates for authorized detail and minimal shared artifacts."""
import math

SCALARS = frozenset({'feature', 'group_column', 'test_status', 'statistic', 'statistic_status',
                     'statistic_text', 'df1', 'df2', 'p_value', 'p_status', 'source_rows',
                     'eligible_rows', 'descriptive_rows', 'test_rows', 'group_count',
                     'source_measurement_dtype', 'coordinate_type', 'projection_warning',
                     'moment_policy', 'weight_policy'})
GROUP_SCALARS = frozenset({'label', 'source_rows', 'valid_rows', 'excluded_rows', 'n', 'mean',
                           'mean_status', 'mean_text', 'variance', 'variance_status', 'variance_text',
                           'eligible', 'eligibility_status', 'relative_weight', 'relative_weight_status'})
PUBLIC_GROUP_FIELDS = frozenset({'label', 'source_rows', 'valid_rows', 'excluded_rows', 'n', 'eligible', 'eligibility_status'})
ROW_FIELDS = ('column', 'status', 'used_rows', 'dropped_rows', 'Welch F', 'df1', 'df2', 'p-value',
              'p-value (Holm)', 'test_status', 'statistic_status', 'p_status', 'source_rows',
              'eligible_rows', 'test_rows', 'group_count', 'group_counts', 'error')


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def correction(value):
    return {key: item for key, item in value.items() if key in {'method', 'family_size', 'available_p_values', 'status'} and scalar(item)} if isinstance(value, dict) else None


def _groups(value, full):
    if not isinstance(value, list):
        return []
    allowed = GROUP_SCALARS if full else PUBLIC_GROUP_FIELDS
    result = []
    for group in value[:20]:
        if not isinstance(group, dict):
            continue
        item = {key: item for key, item in group.items() if key in allowed and scalar(item)}
        if isinstance(group.get('reasons'), list):
            item['reasons'] = [reason[:500] for reason in group['reasons'][:5] if isinstance(reason, str)]
        result.append(item)
    return result


def welch_receipt(value, *, full=False, compact=False):
    if not isinstance(value, dict):
        return None
    fields = SCALARS - ({'projection_warning', 'moment_policy', 'weight_policy', 'statistic_text'} if compact else set())
    result = {key: item for key, item in value.items() if key in fields and scalar(item)}
    group_list = value.get('groups') if isinstance(value.get('groups'), list) else []
    if compact:
        result.update(group_details_omitted=True, detail_group_count=len(group_list),
                      invalid_group_count=sum(not group.get('eligible', False) for group in group_list if isinstance(group, dict)))
    else:
        result['groups'] = _groups(group_list, full)
        result['invalid_groups'] = [{'label': group.get('label'), 'reasons': group.get('reasons', [])}
                                    for group in result['groups'] if not group.get('eligible')]
        result['descriptive_range_warning'] = any(group.get(key) in {'overflow', 'underflow'}
                                                 for group in group_list if isinstance(group, dict)
                                                 for key in ('mean_status', 'variance_status'))
    return result


def compact_group_counts(value):
    return '; '.join(f"{str(group.get('label', ''))[:60]}:{group.get('valid_rows')}/{group.get('source_rows')}:{group.get('eligibility_status')}"
                     for group in (value.get('groups', []) if isinstance(value, dict) else [])[:20])


def welch_columns(entries):
    result = []
    for index, entry in enumerate(entries[:30]):
        child = entry.get('result') or {}
        item = {'column_index': index, 'column': entry.get('column'), 'status': entry.get('status'),
                'error': str(entry['error'])[:500] if entry.get('error') else None,
                'has_plot': False, 'welch_test': welch_receipt(child.get('welch_test'), compact=True)}
        family = correction(child.get('multiple_testing'))
        if family is not None:
            item['multiple_testing'] = family
        result.append(item)
    return result


def welch_combined_table(source, *, compact=False):
    table = next((item for item in source.get('tables', []) if item.get('title') == 'Per-column results'), None)
    if table is None:
        return None
    columns = [name for name in ROW_FIELDS if name in table.get('columns', [])]
    rows = []
    entries = source.get('column_results') or []
    for index, row in enumerate(table.get('rows', [])[:30]):
        item = {key: row.get(key) for key in columns if scalar(row.get(key))}
        if compact and index < len(entries):
            item['group_counts'] = compact_group_counts((entries[index].get('result') or {}).get('welch_test'))
        rows.append(item)
    return {'title': 'Per-column results', 'columns': columns, 'rows': rows}


def welch_detail_tables(value):
    receipt = welch_receipt(value, full=True)
    if receipt is None:
        return []
    metrics = {key: receipt.get(key) for key in ('feature', 'test_status', 'statistic', 'statistic_status', 'df1', 'df2', 'p_value', 'p_status', 'eligible_rows', 'test_rows', 'group_count')}
    groups = receipt.get('groups', [])
    return [{'title': 'Welch ANOVA', 'columns': list(metrics), 'rows': [metrics]},
            {'title': 'Group descriptive statistics', 'columns': list(groups[0]) if groups else [], 'rows': groups}]
