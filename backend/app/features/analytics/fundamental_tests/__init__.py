"""Whole-source elementary tests using bounded sufficient counts only."""
from decimal import Decimal
import math
import numpy as np

from fastapi import HTTPException
from scipy import stats

from .... import engine as e
from ..adaptive import Selection
from ..categorical import _dtype, _key, _labels, _profile_columns, _sort_key, allowed_dtype
from ..mcnemar import _token
from .settings import reject, token_key, validate_settings

METHODS = frozenset({'binomial_test', 'sign_test', 'chi_square_gof'})
ASSUMPTION = 'Independent representative observations are assumed; whole-source aggregation does not verify the sampling design or independence.'


def validate_roles(request, columns):
    features = list(request.features)
    maximum = 30 if request.method == 'sign_test' else 1
    if not 1 <= len(features) <= maximum or len(set(features)) != len(features):reject(f'Select 1–{maximum} distinct columns for {request.method}.')
    if any(name not in columns for name in features):reject('Every selected column must exist.')
    if request.method == 'sign_test':
        if any(not e.numeric(_dtype(columns[name])) for name in features):reject('The sign test requires numeric measurements.')
    elif any(not allowed_dtype(_dtype(columns[name])) for name in features):reject('Categories must be scalar text, boolean or finite numeric codes.')
    if request.execution_mode not in {'auto', 'exact'}:reject('These tests require whole-data auto or exact execution; sample/latest are unsupported.')
    if request.tuning.enabled or request.persist_model:reject('These tests do not support tuning or stored prediction models.')
    validate_settings(request)
    return features


def _category_sql(connection, source, column, dtype, limit):
    name = e.ident(column)
    valid = f'{name} IS NOT NULL' + (f' AND isfinite({name})' if e.numeric(dtype) else '')
    rows = connection.execute(f'SELECT {name}, count(*) FROM ({source}) AS fundamental_input WHERE {valid} GROUP BY {name} LIMIT {limit + 1}').fetchall()
    if len(rows) > limit:reject(f'The selected column exceeds the {limit}-category limit.')
    return {_key(value): int(count) for value, count in rows}


def _collect_sql(connection, source, request, profile):
    columns = _profile_columns(profile)
    column = validate_roles(request, columns)[0]
    total = int(connection.execute(f'SELECT count(*) FROM ({source}) AS fundamental_input').fetchone()[0])
    if request.method != 'sign_test':return _category_sql(connection, source, column, _dtype(columns[column]), 2 if request.method == 'binomial_test' else 20), total
    name = e.ident(column)
    # A validated numeric literal avoids coercing exact integer/decimal source values to DOUBLE.
    reference = getattr(request, 'null_median', 0)
    dtype = _dtype(columns[column]).upper()
    if isinstance(reference, float) and reference.is_integer() and -(2**127) <= reference < 2**128 and not dtype.startswith(('FLOAT', 'DOUBLE', 'REAL')):
        reference = int(reference)
    if isinstance(reference, int):
        native = 'HUGEINT' if reference < 2**127 else 'UHUGEINT'
        center = f"CAST('{reference}' AS {native})"
    else:
        center = format(Decimal(str(reference)), 'f')
    below, tied, above = f'{name} < {center}', f'{name} = {center}', f'{name} > {center}'
    if isinstance(reference, int) and dtype in {'UHUGEINT', 'UINT128'}:
        if reference < 0:
            below, tied, above = 'FALSE', 'FALSE', 'TRUE'
        else:
            center = f"CAST('{reference}' AS UHUGEINT)"
            below, tied, above = f'{name} < {center}', f'{name} = {center}', f'{name} > {center}'
    elif isinstance(reference, int) and reference >= 2**127 and not dtype.startswith(('FLOAT', 'DOUBLE', 'REAL')):
        # Every other native integer/decimal source type is below this reference.
        below, tied, above = 'TRUE', 'FALSE', 'FALSE'
    if dtype.startswith(('FLOAT', 'DOUBLE', 'REAL')):
        # Promote FLOAT32 measurements and the reference together. Comparing a
        # FLOAT source directly with a numeric literal can round the reference
        # down to FLOAT32 and manufacture a tie.
        coordinate = f'CAST({name} AS DOUBLE)'
        nearest = float(reference)
        approximate = f"CAST('{repr(nearest)}' AS DOUBLE)"
        below, tied, above = f'{coordinate} < {approximate}', f'{coordinate} = {approximate}', f'{coordinate} > {approximate}'
        if isinstance(reference, int):
            direction = Decimal.from_float(nearest).compare(Decimal(reference))
            if direction:
                below = f'{coordinate} {"<=" if direction < 0 else "<"} {approximate}'
                above = f'{coordinate} {">" if direction < 0 else ">="} {approximate}'
                tied = 'FALSE'
    row = connection.execute(f'SELECT count(*) FILTER (WHERE {below}), count(*) FILTER (WHERE {tied}), count(*) FILTER (WHERE {above}) FROM ({source}) AS fundamental_input WHERE {name} IS NOT NULL AND isfinite({name})').fetchone()
    return dict(zip(('below', 'ties', 'above'), map(int, row))), total


def _collect_frame(frame, request):
    column = validate_roles(request, {name: str(frame[name].dtype) for name in frame.columns})[0]
    counts = {'below': 0, 'ties': 0, 'above': 0} if request.method == 'sign_test' else {}
    center = Decimal(str(getattr(request, 'null_median', 0.)))
    for value in frame[column]:
        key = _key(value)
        if key is None:continue
        if request.method == 'sign_test':
            number = Decimal.from_float(float(value)) if isinstance(value, (float, np.floating)) else key[1]
            reference = getattr(request, 'null_median', 0)
            comparison_center = Decimal.from_float(reference) if isinstance(value, (float, np.floating)) and isinstance(reference, float) else center
            side = 'above' if number > comparison_center else 'below' if number < comparison_center else 'ties'
            counts[side] += 1
        else:
            counts[key] = counts.get(key, 0) + 1
            if len(counts) > (2 if request.method == 'binomial_test' else 20):reject('The selected column exceeds the category limit.')
    return counts, len(frame)


def _evaluate(counts, total, request):
    used = sum(counts.values())
    if used == 0:reject('At least one valid observation is required.')
    warnings = []
    extra = {}
    notes = [ASSUMPTION, 'Missing and nonfinite values are excluded; blank strings remain categories. All eligible source rows contribute aggregate counts.']
    if request.method == 'chi_square_gof':
        keys, probabilities = validate_settings(request)
        if {key[0] for key in keys} - {key[0] for key in counts}:reject('Expected categories must use the same typed category kind as the observed column.')
        if set(counts) - set(keys):reject('Observed categories fall outside the declared complete expected support. Amend the prespecified null distribution explicitly.')
        expected = [used * p for p in probabilities]
        if any(not math.isfinite(x) or x <= 0 for x in expected):reject('Expected counts underflow or exceed finite arithmetic; revise the declared probabilities.')
        observed = [counts.get(key, 0) for key in keys]
        statistic = math.fsum((o - ex) ** 2 / ex for o, ex in zip(observed, expected))
        if not math.isfinite(statistic):reject('The goodness-of-fit statistic exceeds finite arithmetic; revise the declared probabilities.')
        pvalue = float(stats.chi2.sf(statistic, len(keys) - 1))
        small = sum(x < 5 for x in expected)
        sparse = min(expected) < 1 or small / len(keys) > .2
        requested = getattr(request, 'gof_p_method', 'auto')
        actual = 'monte_carlo' if requested == 'monte_carlo' or (requested == 'auto' and sparse) else 'asymptotic'
        p_status = 'computed_asymptotic'
        receipt = {'requested_p_method': requested, 'actual_p_method': actual}
        if sparse:warnings.append('Sparse expected counts (minimum below 1 or more than 20% below 5): asymptotic Pearson inference is unreliable; auto uses a fixed-null multinomial Monte Carlo test.')
        if actual == 'monte_carlo':
            if used > 2**53:reject('Monte Carlo count inference supports at most 2^53 eligible rows; select a supported prespecified inference method.')
            resamples, seed = getattr(request, 'gof_resamples', 9999), getattr(request, 'gof_seed', 42)
            rng = np.random.default_rng(seed)
            expected_array = np.asarray(expected)
            exceedances = 0
            # Only B by K count vectors are drawn; source rows are never resampled or collected.
            tolerance = 64 * np.finfo(float).eps * max(1., statistic)
            for offset in range(0, resamples, 256):
                draws = rng.multinomial(used, probabilities, size=min(256, resamples-offset))
                simulated = np.sum((draws-expected_array)**2/expected_array, axis=1)
                exceedances += int(np.count_nonzero(simulated >= statistic-tolerance))
            pvalue = (exceedances + 1) / (resamples + 1)
            p_status = 'computed_monte_carlo'
            receipt.update({'resamples': resamples, 'seed': seed, 'exceedances': exceedances, 'p_resolution': 1/(resamples+1), 'monte_carlo_standard_error': math.sqrt(pvalue*(1-pvalue)/(resamples+1)), 'comparison_tolerance': tolerance, 'batch_size': 256})
            notes.append('Monte Carlo p=(exceedances+1)/(resamples+1), using fixed-null multinomial count draws and Pearson statistics at least as large as observed, with a reported floating-point comparison tolerance. This is a reproducible simulation estimate, not an exact enumerated p-value; its standard error is approximate.')
        elif sparse:
            pvalue, p_status = None, 'unavailable_sparse_expected_counts'
            warnings.append('The explicitly requested asymptotic p-value is withheld for sparse expected counts. Choose auto or monte_carlo to obtain count-based simulation inference.')
        extra['gof_test'] = {**receipt, 'p_status': p_status}
        values = {'N': used, 'chi_square': statistic, 'df': len(keys) - 1, 'p_value': pvalue, 'p_status': p_status, **receipt, 'cohens_w': math.sqrt(statistic / used), 'min_expected': min(expected), 'expected_lt5_count': small, 'expected_lt5_fraction': small / len(keys)}
        rows = [{'category': label, 'category_token': _token(key), 'probability': probability, 'observed': o, 'expected': ex, 'pearson_residual': (o-ex)/math.sqrt(ex)} for key, label, probability, o, ex in zip(keys, _labels(keys), probabilities, observed, expected)]
        tables = [{'title': 'Observed and expected counts', 'columns': list(rows[0]), 'rows': rows}]
        metrics = [{'label': 'Pearson chi-square', 'value': statistic}, {'label': 'p-value', 'value': pvalue}, {'label': "Cohen’s w", 'value': values['cohens_w']}]
        notes += ['Expected support is supplied explicitly, including categories with zero observations. Probabilities are prespecified, strictly positive and sum to one; no parameters are estimated from these counts.', 'Pearson asymptotic inference uses support size minus one degrees of freedom; Monte Carlo simulates the fixed supplied null. Residuals are descriptive, without cellwise tests.']
    else:
        if request.method == 'binomial_test':
            positive = token_key(request.positive_category)
            if positive[0] not in {key[0] for key in counts}:reject('The success state must use the same typed category kind as the observed states.')
            if len(counts) == 2 and positive not in counts:reject('The success token is outside the two observed category states.')
            successes, trials = counts.get(positive, 0), used
            null = getattr(request, 'null_proportion', .5)
            values = {'N': used, 'successes': successes, 'failures': trials-successes, 'null_proportion': null, 'success_category_token': request.positive_category}
            extra['category_levels'] = [{'token': _token(key), 'label': label, 'type': key[0]} for key, label in zip(sorted(counts, key=_sort_key), _labels(sorted(counts, key=_sort_key)))]
            notes.append('Success is the explicitly selected typed state. A constant column is allowed; an explicitly declared absent success state gives zero successes. The exact Clopper–Pearson interval describes the success probability.')
        else:
            successes, trials = counts['above'], counts['above'] + counts['below']
            if trials == 0:reject('All valid observations tie the null median; no non-tied signs remain for inference.')
            null = .5
            values = {'N': used, **counts, 'effective_N': trials, 'null_median': getattr(request, 'null_median', 0.)}
            notes += ['Signs above the null median are successes; exact ties are excluded from the binomial inference and retained in row accounting. The median interpretation assumes a continuous distribution with negligible tie probability; with ties this tests balanced non-tied signs.', 'The exact interval describes the probability of a positive sign conditional on a non-tie; it is not a median confidence interval.']
        alternative = getattr(request, 'test_alternative', 'two-sided')
        test = stats.binomtest(successes, trials, p=null, alternative=alternative)
        interval = test.proportion_ci(confidence_level=request.confidence_level, method='exact')
        values.update({'alternative': alternative, 'proportion': successes / trials, 'proportion_difference': successes / trials-null, 'p_value': float(test.pvalue), 'ci_low': float(interval.low), 'ci_high': float(interval.high), 'confidence_level': request.confidence_level, 'interval_method': 'Clopper–Pearson exact'})
        metrics = [{'label': 'p-value', 'value': values['p_value']}, {'label': 'Success proportion' if request.method == 'binomial_test' else 'Positive-sign proportion', 'value': values['proportion']}]
        tables = []
        notes.append('Alternatives less/greater refer to the success or positive-sign probability. Confidence intervals are pointwise and follow the selected alternative; Holm-adjusted p-values do not make intervals simultaneous.')
    values['rows_excluded'] = total-used
    return {'method': request.method, 'parameters': request.model_dump(), 'source_rows': total, 'used_rows': used, 'dropped_rows': total-used, 'sampled': False, 'automatic_selection': Selection('full', total, used, used, None).receipt(), 'metrics': metrics, 'tables': [{'title': 'Metrics', 'columns': list(values), 'rows': [values]}] + tables, 'notes': warnings + notes, 'warnings': warnings, 'plot': None, **extra}


def run_sql(connection, source_sql, request, profile):
    if request.method == 'sign_test' and len(request.features) > 1:
        validate_roles(request, _profile_columns(profile))
        from ..column_batches import run_columns
        return run_columns(request, lambda child: run_sql(connection, source_sql, child, profile))
    return _evaluate(*_collect_sql(connection, source_sql, request, profile), request)


def run_frame(frame, request):
    if request.method == 'sign_test' and len(request.features) > 1:
        validate_roles(request, {name: str(frame[name].dtype) for name in frame.columns})
        from ..column_batches import run_columns
        return run_columns(request, lambda child: run_frame(frame, child))
    return _evaluate(*_collect_frame(frame, request), request)


def preflight(connection, source_sql, request, profile):
    levels, valid_rows, collected, columns = [], None, None, None
    try:
        if request.method in {'binomial_test', 'chi_square_gof'}:
            columns = _profile_columns(profile)
            if len(request.features) == 1 and request.features[0] in columns and allowed_dtype(_dtype(columns[request.features[0]])):
                counts = _category_sql(connection, source_sql, request.features[0], _dtype(columns[request.features[0]]), 2 if request.method == 'binomial_test' else 20)
                keys = sorted(counts, key=_sort_key)
                levels = [{'token': _token(key), 'label': label, 'type': key[0]} for key, label in zip(keys, _labels(keys))]
                valid_rows = sum(counts.values())
                collected = counts
        if collected is not None:
            validate_roles(request, columns)
            total = int(connection.execute(f'SELECT count(*) FROM ({source_sql}) AS fundamental_input').fetchone()[0])
            result = _evaluate(collected, total, request)
        else:
            result = run_sql(connection, source_sql, request, profile)
        entries = result.get('column_results', [])
        errors = [f"{entry['column']}: {entry['error']}" for entry in entries if entry['status'] == 'failed']
        return {'valid': not errors, 'errors': errors, 'warnings': result.get('warnings', []) + [ASSUMPTION], 'valid_rows': result['used_rows'], 'category_levels': levels, **({'column_results': [{'column': entry['column'], 'status': entry['status'], 'error': entry.get('error')} for entry in entries]} if entries else {})}
    except HTTPException as exc:
        return {'valid': False, 'errors': [str(exc.detail)], 'warnings': [], 'valid_rows': valid_rows, 'category_levels': levels}
