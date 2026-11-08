"""Classical centered moving-average/phase decomposition, not STL or forecast."""
from decimal import Decimal, localcontext
import math

import numpy as np
from fastapi import HTTPException
from scipy.signal import fftconvolve

from ... import engine as e
from .categorical import _dtype, _profile_columns

DISPLAY_ROWS = 2000


def _reject(message):
    raise HTTPException(422, message)


def validate_roles(request, columns):
    from .regular_series_policy import validate_settings
    validate_settings(request, request.features)
    feature, order = request.features[0], request.order_column
    if feature not in columns or not e.numeric(_dtype(columns[feature])):
        _reject("Classical seasonal decomposition requires one numeric measurement.")
    if order not in columns:
        _reject("Choose an existing unique regular order column.")
    dtype = _dtype(columns[order]).lower()
    if not (e.numeric(dtype) or e.temporal(dtype) or dtype.startswith("datetime64") or dtype == "object"):
        _reject("Order must be numeric or typed time, not a string label.")
    h = request.hyperparameters
    if isinstance(h.seasonal_period, bool) or not isinstance(h.seasonal_period, (int, np.integer)) or not 2 <= h.seasonal_period <= 10000:
        _reject("Seasonal period must be 2–10000 observations per cycle.")
    if h.seasonal_model not in {"additive", "multiplicative"}:
        _reject("Choose additive or multiplicative classical decomposition.")
    if h.seasonal_component_view not in {"observed_trend", "seasonal", "residual"}:
        _reject("Choose observed/trend, seasonal or residual display.")
    return [feature]


def _constraints(values, period, model):
    if len(values) < 2 * period:
        _reject(f"At least two cycles ({2*period} observations) are required for period {period}; {len(values)} are selected. Choose a shorter period or a longer contiguous window.")
    if model == "multiplicative" and np.any(values <= 0):
        _reject("Multiplicative decomposition requires strictly positive observations; use additive for zero/negative measurements.")


def _decompose_values(values, period, model):
    _constraints(values, period, model)
    n = len(values)
    if model == "additive":
        offset = float(values[0])
        with np.errstate(over="ignore", invalid="ignore"):
            difference = values - offset
        if np.isfinite(difference).all():
            scale = float(np.max(np.abs(difference))) or 1.
            z = difference / scale
        else:
            scale = float(np.max(np.abs(values))) or 1.
            z = values / scale - offset / scale
    else:
        offset, scale = 0., float(np.max(values))
        z = values / scale
        if np.any(z <= 0):
            _reject("The multiplicative value range underflows Float64 ratios; prepare a logarithmic representation or use additive decomposition.")
    kernel = (np.r_[.5, np.ones(period-1), .5] if period % 2 == 0 else np.ones(period)) / period
    kernel /= kernel.sum()
    interior = fftconvolve(z, kernel, mode="valid")
    # A positive weighted average is analytically inside the observation range.
    interior = np.clip(interior, z.min(), z.max())
    start = len(kernel) // 2
    trend = np.full(n, np.nan)
    trend[start:start+len(interior)] = interior
    supported = np.isfinite(trend)
    if model == "multiplicative" and np.any(trend[supported] <= 0):
        _reject("The multiplicative trend cannot be represented as positive Float64 values.")
    detrended = z[supported] - trend[supported] if model == "additive" else z[supported] / trend[supported]
    phases = np.arange(n) % period
    counts = np.bincount(phases[supported], minlength=period)
    pattern = np.bincount(phases[supported], weights=detrended, minlength=period) / counts
    if model == "additive":
        pattern -= pattern.mean()
    else:
        pattern /= pattern.mean()
        if np.any(pattern <= 0):
            _reject("The multiplicative phase pattern is not representable as positive Float64.")
    seasonal = pattern[phases]
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        residual = z - trend - seasonal if model == "additive" else z / trend / seasonal
        reconstruction = trend + seasonal + residual if model == "additive" else trend * seasonal * residual
    if not all(np.isfinite(array[supported]).all() for array in [trend, seasonal, residual, reconstruction]):
        _reject("Decomposition components exceed finite Float64 representation; review the model/measurement representation.")
    error = float(np.max(np.abs(reconstruction[supported] - z[supported])) / max(1., float(np.max(np.abs(z)))))
    return {"values": values, "observed": z, "trend": trend, "seasonal": seasonal, "residual": residual,
            "scale": scale, "offset": offset, "pattern": pattern, "phase_counts": counts,
            "supported": supported, "filter_length": len(kernel), "edge_each": start,
            "reconstruction_error": error, "model": model}


def _numeric(value):
    if value is None:
        return None, "edge_unavailable", None
    number = float(value)
    text = format(value, ".16E") if value else "0"
    if not math.isfinite(number):
        return None, "overflow", text
    if number == 0 and value != 0:
        return None, "underflow", text
    return number, "finite", text


def _original(core, component, index):
    value = core[component][index]
    if not math.isfinite(value):
        return None
    if component == "observed":
        return Decimal.from_float(float(core["values"][index]))
    if core["model"] == "multiplicative" and component in {"seasonal", "residual"}:
        return Decimal.from_float(float(value))
    offset = core["offset"] if component == "trend" else 0.
    return Decimal.from_float(core["scale"]).fma(Decimal.from_float(float(value)), Decimal.from_float(offset))


def _indices(n, edge):
    if n <= DISPLAY_ROWS:
        return np.arange(n)
    required = {0, n-1, edge-1, edge, n-edge-1, n-edge}
    required = {index for index in required if 0 <= index < n}
    regular = np.linspace(0, n-1, DISPLAY_ROWS-len(required), dtype=int)
    return np.array(sorted(required | set(map(int, regular))), dtype=int)


def _display_factor(values):
    magnitude = max((abs(value) for value in values if value is not None), default=Decimal(0))
    if not magnitude or Decimal("1e-4") <= magnitude <= Decimal("1e6"):
        return Decimal(1)
    exponent = max(-323, min(306, 3 * (magnitude.adjusted() // 3)))
    return Decimal(10) ** exponent


def _evaluate(series, request):
    h = request.hyperparameters
    core = _decompose_values(series.values, h.seasonal_period, h.seasonal_model)
    n, period = len(series.values), h.seasonal_period
    indices = _indices(n, core["edge_each"])
    view = h.seasonal_component_view
    selected = ["observed", "trend"] if view == "observed_trend" else [view]
    units = {name: "dimensionless" if h.seasonal_model == "multiplicative" and name in {"seasonal", "residual"} else "measurement"
             for name in ["observed", "trend", "seasonal", "residual"]}
    rows, plot_rows, phases = [], [], []
    with localcontext() as context:
        context.prec = 80
        originals = {(component, int(index)): _original(core, component, int(index))
                     for component in ["observed", "trend", "seasonal", "residual"] for index in indices}
        factor = _display_factor(originals[(component, int(index))] for component in selected for index in indices)
        for index in indices:
            index = int(index)
            row = {"index": index, "order": str(series.native_order[index])}
            for component in ["observed", "trend", "seasonal", "residual"]:
                value, status, text = _numeric(originals[(component, index)])
                row.update({component: value, component+"_status": status, component+"_text": text})
                if component in selected:
                    original = originals[(component, index)]
                    plot_rows.append({"x": index, "label": row["order"], "order_label": row["order"],
                                      "group": component.title(), "value": float(original/factor) if original is not None else None,
                                      "raw_value": value, "value_status": status, "value_text": text})
            rows.append(row)
        for phase, value in enumerate(core["pattern"]):
            original = Decimal.from_float(float(value))
            if h.seasonal_model == "additive":
                original *= Decimal.from_float(core["scale"])
            number, state, text = _numeric(original)
            phases.append({"phase": phase, "support_count": int(core["phase_counts"][phase]),
                           "seasonal": number, "value_status": state, "value_text": text,
                           "units": units["seasonal"]})
    support = int(np.count_nonzero(core["supported"]))
    scope = series.receipt
    receipt = {
        "algorithm": "classical centered moving average and phase means", "model": h.seasonal_model,
        "period": period, "component_view": view, "phase_origin": scope["window_start"],
        "source_rows": scope["source_rows"], "selected_rows": n, "scope": scope,
        "component_units": units, "component_support": {"observed": n, "trend": support, "seasonal": n, "residual": support},
        "edge_null_rows": n-support, "cycle_count": n/period,
        "reconstruction_error": core["reconstruction_error"], "reconstruction_status": "finite",
        "reconstruction_error_kind": "maximum scaled error on trend-supported selected observations",
        "displayed_rows": len(indices), "component_rows_omitted": n-len(indices), "phase_count": period,
        "phase_support_min": int(core["phase_counts"].min()), "filter_length": core["filter_length"],
        "filter_rule": "centered equal weights; half-weight endpoints for even periods",
    }
    notes = []
    if n < 3*period:
        notes.append("Fewer than three cycles are selected; phase means have limited support. Two cycles are the computational minimum, not evidence of reliable seasonality.")
    notes.extend([
        "This is retrospective classical decomposition, not robust STL, forecasting or a test of seasonal significance/residual independence.",
        "Centered moving averages use future observations. Trend/residual edge nulls are retained, never interpolated or filled with zero.",
        "Period is observations per cycle; phase zero starts at the selected window's first observation. Cadence detection is not period discovery.",
        "Fitted components use every selected observation; the component table/plot may be display-thinned. Changing displayed component does not refit a different model.",
    ])
    factor_text = format(factor, ".6E")
    plot_units = units[selected[0]]
    summary = {"model": h.seasonal_model, "period": period, "selected_rows": n, "cycles": n/period,
               "trend_supported_rows": support, "edge_null_rows": n-support,
               "reconstruction_error": core["reconstruction_error"], "displayed_component": view}
    selection = {"strategy": "latest" if scope["scope_applied"] == "latest" else "full",
                 "population_rows": scope["source_rows"], "selected_rows": n, "limit": scope["window_rows"],
                 "effective_mode": "latest" if scope["scope_applied"] == "latest" else "exact", "seed": None}
    if not scope["older_rows"]:
        selection.update(eligible_rows=n, excluded_invalid_rows=0, unselected_eligible_rows=0)
    return {
        "method": "seasonal_decompose", "parameters": request.model_dump(),
        "source_rows": scope["source_rows"], "used_rows": n, "dropped_rows": scope["older_rows"],
        "sampled": False, "automatic_selection": selection, "decomposition": receipt,
        "metrics": [{"label": "Observations per cycle", "value": period},
                    {"label": "Selected cycles", "value": n/period},
                    {"label": "Scaled reconstruction error", "value": core["reconstruction_error"]}],
        "tables": [{"title": "Decomposition summary", "columns": list(summary), "rows": [summary]},
                   {"title": "Decomposition components", "columns": list(rows[0]), "rows": rows},
                   {"title": "Seasonal phase profile", "columns": list(phases[0]), "rows": phases}],
        "plot": {"kind": "multi_line", "extended": True, "x_axis_type": "value", "x_label": f"Observation step ({scope['cadence']})",
                 "y_label": f"{plot_units} units × {factor_text}", "data": plot_rows,
                 "coordinate_space": "engineering-scaled component values", "display_scale": float(factor),
                 "display_scale_text": factor_text, "units": plot_units, "component_view": view,
                 "scaling_rule": "original_value = plotted value * display_scale"},
        "notes": notes,
    }


def run_sql(connection, source_sql, request, profile):
    from .regular_series import load_sql
    from .regular_series_policy import options
    columns = _profile_columns(profile)
    validate_roles(request, columns)
    return _evaluate(load_sql(connection, source_sql, columns, order=request.order_column,
                              measure=request.features[0], **options(request)), request)


def run_frame(frame, request):
    from .regular_series import load_frame
    from .regular_series_policy import options
    validate_roles(request, {name: str(frame[name].dtype) for name in frame.columns})
    return _evaluate(load_frame(frame, order=request.order_column, measure=request.features[0], **options(request)), request)


def preflight(connection, source_sql, request, profile):
    from .regular_series import load_sql
    from .regular_series_policy import options
    try:
        columns = _profile_columns(profile)
        validate_roles(request, columns)
        series = load_sql(connection, source_sql, columns, order=request.order_column,
                          measure=request.features[0], **options(request))
        h = request.hyperparameters
        _constraints(series.values, h.seasonal_period, h.seasonal_model)
        warnings = ["Fewer than three cycles; phase averages have limited support."] if len(series.values) < 3*h.seasonal_period else []
        return {"valid": True, "errors": [], "warnings": warnings, "valid_rows": len(series.values),
                "series_cohort": series.receipt, "period": h.seasonal_period, "model": h.seasonal_model,
                "component_view": h.seasonal_component_view}
    except HTTPException as exc:
        return {"valid": False, "errors": [str(exc.detail)], "warnings": [], "valid_rows": None}
