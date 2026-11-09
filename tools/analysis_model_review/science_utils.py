"""Method-aware result checks for the sequential analysis review harness.

Evidence is intentionally local to the supplied cohort. A returned check only
claims the invariant or reference calculation named by that check.
"""
import math

import numpy as np
import pandas as pd
from scipy import stats


def _need(condition, message):
    if not condition:
        raise AssertionError(message)


def _evidence(check, **values):
    return {'check': check, 'status': 'passed', **values}


def _finite(frame, column):
    values = pd.to_numeric(frame[column], errors='coerce').to_numpy(dtype=float)
    return values[np.isfinite(values)]


def _metric(result, label):
    for item in result.get('metrics') or []:
        if str(item.get('label', '')).lower() == label.lower():
            return item.get('value')
    return None


def _table(result, title):
    return next((item for item in result.get('tables') or [] if item.get('title') == title), None)


def _close(actual, expected, label, *, rtol=2e-6, atol=2e-9):
    _need(actual is not None and np.isclose(float(actual), float(expected), rtol=rtol, atol=atol),
          f'{label}: {actual!r} != reference {expected!r}')


def _children(spec, result):
    if result.get('column_results'):
        return [(entry['column'], entry['result']) for entry in result['column_results']
                if entry.get('status') == 'succeeded' and entry.get('result')]
    return [(spec.features[0], result)] if len(spec.features) == 1 else []


def _row_accounting(frame, spec, result):
    n = len(frame)
    pairs = [(None, result)] + [(entry.get('column'), entry.get('result') or {})
                                 for entry in result.get('column_results') or []]
    checked = 0
    for column, child in pairs:
        used, dropped = child.get('used_rows'), child.get('dropped_rows')
        if isinstance(used, int) and isinstance(dropped, int):
            selection = child.get('automatic_selection') or result.get('automatic_selection') or {}
            selected = selection.get('selected_rows') if isinstance(selection, dict) else None
            if isinstance(selected, int):
                _need(0 <= selected <= n and 0 <= used <= selected,
                      f'{spec.method}/{column or "result"}: used rows exceed selected cohort ({used}>{selected})')
            else:
                _need(0 <= used <= n and 0 <= dropped <= n and used + dropped == n,
                      f'{spec.method}/{column or "result"}: used+dropped must account for source rows ({used}+{dropped} != {n})')
            checked += 1
    _need(checked > 0, f'{spec.method}: no row-accounting receipt was available')
    return _evidence('source_row_accounting', rows=n, receipts=checked,
                     semantics='per successful child when results are column-batched')

