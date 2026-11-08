"""Minimal chronological diagnostics and bounded authorized phase aggregates."""
import math

SERIES_FIELDS = frozenset({'source_rows', 'selected_rows', 'older_rows', 'scope_requested',
                           'scope_applied', 'window_rows', 'max_rows', 'window_start', 'window_end',
                           'grid_requested', 'grid_applied', 'cadence', 'time_zone', 'coordinate_type',
                           'source_measurement_dtype', 'projection_warning', 'order_validation_scope',
                           'measurement_validation_scope', 'interpolated_rows', 'sampled', 'validation_cost'})
FIELDS = frozenset({'model', 'period', 'component_view', 'phase_origin', 'source_rows', 'selected_rows',
                    'edge_null_rows', 'cycle_count', 'displayed_rows', 'phase_count',
                    'reconstruction_error', 'reconstruction_status', 'algorithm',
                    'reconstruction_error_kind', 'component_rows_omitted', 'phase_support_min',
                    'filter_length', 'filter_rule'})
PHASE_FIELDS = frozenset({'phase', 'support_count', 'seasonal', 'value_text', 'value_status', 'units'})
COMPONENTS = frozenset({'observed', 'trend', 'seasonal', 'residual'})


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def public_decomposition_receipt(value):
    if not isinstance(value, dict):
        return None
    result = {key: item for key, item in value.items() if key in FIELDS and scalar(item)}
    scope = value.get('scope')
    if isinstance(scope, dict):
        result['scope'] = {key: item for key, item in scope.items() if key in SERIES_FIELDS and scalar(item)}
    for key in ('component_units', 'component_support'):
        if isinstance(value.get(key), dict):
            result[key] = {component: item for component, item in value[key].items()
                           if component in COMPONENTS and scalar(item)}
    return result


def authorized_phase_tables(source, limit=40):
    receipt = public_decomposition_receipt(source.get('decomposition')) or {}
    phase = next((table for table in source.get('tables', []) if table.get('title') == 'Seasonal phase profile'), None)
    tables = []
    available = len(phase.get('rows', [])) if phase else 0
    returned = min(limit, available)
    if phase is not None:
        columns = [key for key in phase.get('columns', []) if key in PHASE_FIELDS]
        tables.append({'title': 'Seasonal phase profile', 'columns': columns,
                       'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))}
                                for row in phase.get('rows', [])[:limit]]})
    diagnostics = {key: item for key, item in receipt.items() if scalar(item)}
    tables.append({'title': 'Decomposition summary', 'columns': list(diagnostics), 'rows': [diagnostics]})
    total = receipt.get('phase_count', available)
    if type(total) is not int or total < 0:
        total = available
    return tables, {'total_phases': total, 'available_phase_rows': available,
                    'returned_phase_rows': returned, 'omitted_phases': max(0, total - returned),
                    'phase_row_limit': limit, 'raw_component_rows_included': False}


def public_decomposition_table(value):
    receipt = public_decomposition_receipt(value) or {}
    row = {key: item for key, item in receipt.items() if scalar(item)}
    return {'title': 'Decomposition summary', 'columns': list(row), 'rows': [row]}
