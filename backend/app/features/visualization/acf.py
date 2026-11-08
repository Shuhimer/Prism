"""Biased linear autocorrelation diagnostics of one regular ordered cohort."""
import math
import numbers

import numpy as np
from fastapi import HTTPException
from scipy.fft import irfft, next_fast_len, rfft

MAX_LAGS = 1000
MAX_ROWS = 100000


def coefficients(values, max_lags):
    """Center before scaling where possible; FFT padding prevents wraparound."""
    if isinstance(max_lags, bool) or not isinstance(max_lags, numbers.Integral) or not 1 <= max_lags <= MAX_LAGS:
        raise HTTPException(422, 'Maximum ACF lag must be an integer between 1 and 1000.')
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 1 or len(values) < 2:
        raise HTTPException(422, 'Autocorrelation requires at least two ordered observations.')
    if not np.isfinite(values).all():
        raise HTTPException(422, 'Autocorrelation requires finite selected measurements; rows are never dropped.')
    # Raw sums/variance can overflow for finite observations; normalizing raw
    # values first can also erase small variations around a large common offset.
    with np.errstate(over='ignore', invalid='ignore'):
        centered = values-values[0]
    if np.isfinite(centered).all():
        scale = float(np.max(np.abs(centered)))
        if scale == 0:
            raise HTTPException(422, 'Autocorrelation is unavailable for a constant projected series (zero variance). Choose a varying measurement or a different contiguous cohort.')
        centered = centered/scale
    else:
        scale = float(np.max(np.abs(values)))
        centered = values/scale-values[0]/scale
    centered = centered-centered.mean()
    denominator = float(np.dot(centered, centered))
    if not math.isfinite(denominator) or denominator <= 0:
        raise HTTPException(422, 'Autocorrelation is unavailable: selected series variance cannot be represented reliably.')
    length = next_fast_len(2*len(centered)-1)
    spectrum = rfft(centered, n=length)
    correlation = irfft(spectrum*np.conj(spectrum), n=length)[:min(int(max_lags), len(values)-1)+1]/denominator
    if not np.isfinite(correlation).all() or np.max(np.abs(correlation)) > 1+1e-10:
        raise HTTPException(422, 'Autocorrelation numerical calculation failed; inspect measurement scale and cohort.')
    correlation = np.clip(correlation, -1, 1)
    correlation[0] = 1.0
    return correlation


def run(source, result):
    from ..analytics.regular_series import load_sql
    c = source.config
    series = load_sql(source.connection, source.sql, {'columns': source.columns, 'rows': result['source_rows']},
                      order=c.x, measure=c.y, scope=getattr(c, 'series_scope', 'auto'),
                      window_rows=getattr(c, 'series_window_rows', MAX_ROWS), max_rows=MAX_ROWS,
                      grid=getattr(c, 'series_grid', 'auto'), time_zone=c.time_zone)
    requested = getattr(c, 'acf_lags', 40)
    rho = coefficients(series.values, requested)
    n = len(series.values)
    band = 1.96/math.sqrt(n)
    result.update(data=[{'x': lag, 'lag': lag, 'label': str(lag), 'value': float(value)} for lag, value in enumerate(rho)],
                  selections=[], x_axis_type='value', y_axis_type='value',
                  x_label='Lag (observation intervals)', y_label='Autocorrelation',
                  acf={'source_rows': series.receipt['source_rows'], 'selected_rows': n,
                       'requested_lags': requested, 'effective_lags': len(rho)-1, 'lag_zero': 1,
                       'normalization': 'biased', 'normalization_definition': 'sum centered lag products / sum centered squares; common N normalization',
                       'fft_policy': 'zero-padded linear autocovariance',
                       'numeric_policy': 'anchor-centered/scaled finite Float64 observations; dimensionless correlation',
                       'reference_band': {'lower': -band, 'upper': band, 'multiplier': 1.96,
                           'kind': 'white_noise_marginal_approximation',
                           'assumptions': 'Approximate individual-lag white-noise reference; not a simultaneous confidence interval, proof of independence, or automatic model-order selection.'},
                       'cohort': series.receipt, 'projection_warning': series.receipt.get('projection_warning'),
                       'selection_scope': 'none', 'derived_brush': False, 'status': 'computed'})
    result['note'] = f'Selected contiguous ordered cohort; exact full-source order validation may scan/spill · Biased ACF of {n} selected regular observations; lag 0 = 1 · Lags are observation intervals, not original source coordinates · White-noise ±1.96/√N is an approximate marginal reference, not simultaneous confidence or causal evidence · {series.receipt["scope_applied"]} cohort; see chronological bounds/cadence in acf.cohort · Lag points and brushes never select source rows'
    return result
