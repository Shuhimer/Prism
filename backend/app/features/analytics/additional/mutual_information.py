"""Score chosen numeric predictors against the target on their own finite pairs."""
from dataclasses import dataclass

import numpy as np
from sklearn.feature_selection import mutual_info_regression

from .... import engine as e
from ..stable_coordinates import fit_portable
from .catalog import METHODS
from .contracts import fail


BATCH_COLUMNS = 32
MAX_BATCH_SAMPLE_PAIRS = 80_000
MAX_TOTAL_FIT_ROWS = 2_000_000
DISPLAY_SCORES = 40
TABLE_TITLE = 'Mutual information feature scores'
PAIRWISE_NOTE = 'Each predictor uses its own finite pairs with the target. Compare scores alongside their fitted row counts because the cohorts may differ.'


@dataclass
class Candidate:
    name: str
    eligible: int
    status: str
    fitted: int = 0
    score: float | None = None

    def row(self):
        return {'feature': self.name, 'mutual_information': self.score,
                'eligible_rows': self.eligible, 'fitted_rows': self.fitted, 'status': self.status}


def _batches(items, width=BATCH_COLUMNS):
    for offset in range(0, len(items), width):
        yield items[offset:offset + width]


def _candidates(connection, source, request, profile, p, minimum):
    names = request.features
    if p['predictor_scope'] == 'all_numeric':
        names = [column['name'] for column in profile['columns']
                 if e.numeric(column['dtype']) and column['name'] != request.target]
    target = e.finite(request.target)
    for batch in _batches(names):
        projection = ','.join(f'{e.finite(name)} AS x{i}' for i, name in enumerate(batch))
        terms = ','.join(
            f'count(x{i}), min(x{i}), max(x{i}), '
            f'min(y) FILTER (WHERE x{i} IS NOT NULL), max(y) FILTER (WHERE x{i} IS NOT NULL)'
            for i in range(len(batch))
        )
        query = f'SELECT {terms} FROM (SELECT {target} AS y,{projection} FROM ({source})) WHERE y IS NOT NULL'
        stats = connection.execute(query).fetchone()
        for i, name in enumerate(batch):
            count, x_min, x_max, y_min, y_max = stats[5*i:5*i+5]
            if count < minimum:
                status = 'Insufficient finite pairs'
            elif x_min == x_max:
                status = 'Constant predictor'
            elif y_min == y_max:
                status = 'Constant target in finite pairs'
            else:
                status = 'Eligible'
            yield Candidate(name, count, status)


def _plan(connection, source, request, profile, p):
    spec = METHODS[request.method]
    minimum = max(spec['minimum_rows'], p['neighbors'] + 1)
    candidates = list(_candidates(connection, source, request, profile, p, minimum))
    eligible_counts = [candidate.eligible for candidate in candidates if candidate.status == 'Eligible']
    if not eligible_counts:
        fail(f'No numeric predictor has at least {minimum} varying finite pairs with the target.')
    cap = spec['max_rows']
    if request.execution_mode == 'exact':
        if max(eligible_counts) > cap or sum(eligible_counts) > MAX_TOTAL_FIT_ROWS:
            fail('Exact mutual information exceeds the row fitting budget. Use automatic mode to assess every eligible predictor with bounded samples.')
    else:
        if request.execution_mode == 'sample':
            if request.sample_size < minimum:
                fail(f'The mutual information sample needs at least {minimum} finite pairs per predictor.')
            cap = min(cap, request.sample_size)
        cap = min(cap, MAX_TOTAL_FIT_ROWS // len(eligible_counts))
        if cap < minimum:
            fail('The predictor count exceeds the mutual information fitting budget. Choose a smaller set of predictors.')
    return candidates, cap, sum(count > cap for count in eligible_counts)


def _selection(cap, sampled, seed):
    return {'strategy': 'per_column', 'effective_mode': 'per_column',
            'limit': cap, 'seed': seed if sampled else None}


def preflight(connection, source, request, profile, p):
    candidates, cap, sampled = _plan(connection, source, request, profile, p)
    warnings = [PAIRWISE_NOTE]
    if any(candidate.status != 'Eligible' for candidate in candidates):
        warnings.append('Predictors with insufficient finite pairs or no variation are listed with a status.')
    if sampled:
        warnings.append('Predictors above the per-predictor row budget use seeded random samples of their own finite pairs.')
    return {'valid': True, 'errors': [], 'warnings': warnings, 'valid_rows': None,
            'source_rows': profile['rows'], 'automatic_selection': _selection(cap, sampled, p['seed'])}


def _score(candidate, x, y, p):
    candidate.fitted = len(x)
    if len(x) == 0 or x.min() == x.max() or y.min() == y.max():
        candidate.status = 'No variation in fitted sample'
        return
    values, _ = fit_portable(np.column_stack((x, y)))
    candidate.score = float(mutual_info_regression(
        values[:, :1], values[:, 1], n_neighbors=p['neighbors'], random_state=p['seed']
    )[0])
    candidate.status = 'Scored'


def _fit_pairs(connection, source, request, profile, candidates, cap, p):
    target = e.finite(request.target)
    eligible = [candidate for candidate in candidates if candidate.status == 'Eligible']
    # When the source fits within the row cap, project batches and score each
    # predictor on its own mask. Wide designs never require a full-width matrix.
    if profile['rows'] <= cap:
        for batch in _batches(eligible):
            projection = ','.join(f'{e.finite(candidate.name)} AS x{i}' for i, candidate in enumerate(batch))
            frame = connection.execute(
                f'SELECT * FROM (SELECT {target} AS y,{projection} FROM ({source})) WHERE y IS NOT NULL LIMIT {cap+1}'
            ).fetchdf()
            y = frame['y'].to_numpy()
            for i, candidate in enumerate(batch):
                x = frame[f'x{i}'].to_numpy()
                finite = np.isfinite(x)
                _score(candidate, x[finite], y[finite], p)
        return
    # Use seeded priorities for physical row occurrences, so equal-valued
    # observations remain separately eligible. Each aggregate retains only its
    # lowest-priority finite pairs while all predictors in a batch share one scan.
    threads, preserve_order = connection.execute(
        "SELECT current_setting('threads'), current_setting('preserve_insertion_order')"
    ).fetchone()
    try:
        connection.execute('SET threads=1')
        connection.execute('SET preserve_insertion_order=true')
        batch_width = min(BATCH_COLUMNS, max(1, MAX_BATCH_SAMPLE_PAIRS // cap))
        for batch in _batches(eligible, batch_width):
            projection = ','.join(f'{e.finite(candidate.name)} AS x{i}' for i, candidate in enumerate(batch))
            aggregates = ','.join(
                f'arg_min(struct_pack(x := x{i}, y := y), priority, {min(candidate.eligible, cap)}) '
                f'FILTER (WHERE x{i} IS NOT NULL)'
                for i, candidate in enumerate(batch)
            )
            pairs = connection.execute(
                f'SELECT {aggregates} FROM (SELECT {target} AS y,{projection},'
                f'hash(row_number() OVER (), {p["seed"]}) AS priority FROM ({source})) WHERE y IS NOT NULL'
            ).fetchone()
            for candidate, sample in zip(batch, pairs):
                x = np.fromiter((pair['x'] for pair in sample), dtype=float, count=len(sample))
                y = np.fromiter((pair['y'] for pair in sample), dtype=float, count=len(sample))
                _score(candidate, x, y, p)
    finally:
        connection.execute(f'SET preserve_insertion_order={str(preserve_order).lower()}')
        connection.execute(f'SET threads={threads}')


def run(connection, source, request, profile, p):
    candidates, cap, sampled = _plan(connection, source, request, profile, p)
    _fit_pairs(connection, source, request, profile, candidates, cap, p)
    scored = [candidate for candidate in candidates if candidate.score is not None]
    scored.sort(key=lambda candidate: -candidate.score)
    rows = [candidate.row() for candidate in scored]
    rows.extend(candidate.row() for candidate in candidates if candidate.score is None)
    notes = [PAIRWISE_NOTE]
    if sampled:
        notes.append('Predictors above the per-predictor row budget use seeded random samples of their own finite pairs.')
        notes.append('Sampling uses seeded priorities on the pinned source row order. Reproducibility depends on the source order and DuckDB version.')
    notes.append('Treat nearest-neighbor scores as exploratory estimates of dependence in the fitted pairs.')
    notes.append('Repeat supervised screening within the training split or each training fold before evaluating a downstream model on held-out data.')
    if len(scored) > DISPLAY_SCORES:
        notes.append('The plot shows the 40 highest scores. The table includes every numeric predictor.'
                     if p['predictor_scope'] == 'all_numeric' else
                     'The plot shows the 40 highest scores. The table includes every selected predictor.')
    return {
        'method': request.method, 'parameters': {**request.model_dump(), 'algorithm_parameters': p},
        'source_rows': profile['rows'], 'used_rows': None, 'dropped_rows': None, 'row_accounting': 'per_column',
        'engine': 'duckdb', 'sampled': bool(sampled), 'sample_rows': None,
        'automatic_selection': _selection(cap, sampled, p['seed']),
        'applied_parameters': {'estimator': TABLE_TITLE, 'parameters': p},
        'metrics': [{'label': 'Candidate predictors', 'value': len(candidates)},
                    {'label': 'Assessed features', 'value': len(scored)}],
        'tables': [{'title': TABLE_TITLE,
                    'columns': ['feature', 'mutual_information', 'eligible_rows', 'fitted_rows', 'status'],
                    'rows': rows}],
        'plot': {'kind': 'horizontal', 'data': [{'label': item.name, 'value': item.score} for item in scored[:DISPLAY_SCORES]]} if scored else None,
        'notes': notes,
    }
