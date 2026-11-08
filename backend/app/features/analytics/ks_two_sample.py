"""Independent two-sample KS inference and display-only empirical CDF thinning."""
from collections import Counter
from decimal import Decimal
import math
import warnings

import numpy as np
from fastapi import HTTPException
from scipy import stats

from .categorical import _key, _labels, _sort_key

POINT_LIMIT = 2000
PROJECTION_NOTE = ("KS statistics and ECDF coordinates use finite Float64 measurement values; "
                   "finer Decimal or large-integer distinctions may merge. Group identity is preserved separately.")


def _reject(message):
    raise HTTPException(422, message)


def _validate(frame, request, features):
    if len(features) != 1 or features[0] not in frame:
        _reject("Each two-sample KS child requires one measured numeric feature.")
    if request.group not in frame or request.group in features:
        _reject("Choose a separate two-level independent group column.")
    if request.execution_mode not in {"auto", "exact", "sample"}:
        _reject("Two-sample KS supports auto, exact or within-group uniform sample execution.")
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        _reject("Two-sample KS does not support prediction storage, scenarios or tuning.")
    if request.hyperparameters.ks_alternative not in {"two-sided", "less", "greater"}:
        _reject("Unsupported KS alternative.")
    if request.hyperparameters.ks_p_method not in {"auto", "exact", "asymp"}:
        _reject("Unsupported KS p-value calculation.")


def _calculate(a, b, alternative, requested):
    actual = "exact" if requested == "auto" and max(len(a), len(b)) <= 10000 else "asymp" if requested == "auto" else requested

    def calculate(method):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", RuntimeWarning)
            outcome = stats.ks_2samp(a, b, alternative=alternative, method=method)
        messages = [str(item.message) for item in caught]
        fell_back = any("switching" in message.lower() and "asymp" in message.lower() for message in messages)
        return outcome, messages, fell_back

    try:
        outcome, messages, fallback = calculate(requested)
    except (ValueError, FloatingPointError) as exc:
        raise HTTPException(422, "KS calculation failed for these observations/settings.") from exc
    reason = "; ".join(messages) if fallback else None
    if fallback:
        actual = "asymp"
    p = float(outcome.pvalue)
    if not math.isfinite(p) and actual == "asymp":
        # Minimum-one groups are valid, but SciPy's asymptotic effective N can
        # round to zero. The bounded cohort permits a disclosed exact retry.
        outcome, retry_messages, retry_fallback = calculate("exact")
        actual = "asymp" if retry_fallback else "exact"
        reason = "Nonfinite asymptotic p-value; an explicit exact calculation fallback was attempted."
        if retry_messages:
            reason += " " + "; ".join(retry_messages)
        p = float(outcome.pvalue)
    if not math.isfinite(p) or not 0 <= p <= 1:
        p, status = None, "unavailable_error"
    else:
        status = "finite" if p != 0 else "underflow" if actual == "exact" else "zero_approximation"
    statistic = float(outcome.statistic)
    location = float(outcome.statistic_location)
    if not math.isfinite(statistic) or not 0 <= statistic <= 1 or not math.isfinite(location):
        _reject("KS produced an invalid statistic or location.")
    return statistic, p, status, actual, reason, location, (0 if statistic == 0 else int(outcome.statistic_sign))


def _ecdf(a, b, labels, location, feature, projection_warning=None):
    arrays = [np.sort(a), np.sort(b)]
    low = min(array[0] for array in arrays)
    high = max(array[-1] for array in arrays)
    rows, thinned = [], False
    # Reserve room for common-domain endpoints, gap threshold and zero anchors.
    per_group = POINT_LIMIT // 2 - 4
    for label, array in zip(labels, arrays):
        unique = np.unique(array)
        if len(unique) > per_group:
            indices = np.linspace(0, len(unique) - 1, per_group, dtype=int)
            kept = unique[indices]
            thinned = True
        else:
            kept = unique
        thresholds = np.unique(np.r_[kept, low, high, location])
        rows.append({"x": float(low), "label": str(float(low)), "value": 0.,
                     "group": label, "count": 0, "cumulative_count": 0,
                     "upper_inclusive": False, "synthetic": True})
        for value in thresholds:
            left = int(np.searchsorted(array, value, side="left"))
            right = int(np.searchsorted(array, value, side="right"))
            if value == low and right == 0:
                continue  # The shared-domain zero anchor already represents it.
            rows.append({"x": float(value), "label": str(float(value)),
                         "value": right / len(array), "group": label,
                         "count": right - left, "cumulative_count": right,
                         "upper_inclusive": True, "synthetic": False})
    mode = "thinned" if thinned else "exact"
    return {
        "kind": "ecdf", "x_label": feature, "y_label": "Selected-cohort cumulative probability",
        "x_axis_type": "value", "step": "end", "data": rows,
        "distribution": {"mode": mode, "approximate": thinned, "coordinate_type": "float64",
                         "projection_warning": projection_warning,
                         "valid_rows": len(a) + len(b), "excluded_rows": 0,
                         "group_counts": [{"label": label, "group": label, "valid_rows": len(array),
                                           "source_rows": len(array), "excluded_rows": 0}
                                          for label, array in zip(labels, arrays)],
                         "boundary_rule": "Right-continuous selected-cohort P(X <= x); display thinning never changes inference.",
                         "point_limit": POINT_LIMIT, "critical_location_retained": True},
        "note": "Display-thinned ECDF steps; all selected observations were used for inference." if thinned
                else "Exact ECDF steps of the selected Float64 measurement cohort.",
    }


def run(frame, request, features, result):
    _validate(frame, request, features)
    feature = features[0]
    try:
        measured = frame[feature].to_numpy(dtype=np.float64, na_value=np.nan)
    except (ValueError, TypeError, OverflowError) as exc:
        raise HTTPException(422, "KS requires measurements representable as finite Float64 values.") from exc
    # Preserve native group identity; iterating a float32 ndarray avoids promoting
    # its display key to a different Python-float decimal representation.
    group_keys = [_key(value) for value in frame[request.group].to_numpy()]
    source_counts = Counter(group_keys)
    finite = np.isfinite(measured)
    keys = sorted({key for key, valid in zip(group_keys, finite) if key is not None and valid}, key=_sort_key)
    if len(keys) != 2:
        _reject("Two-sample KS requires exactly two groups among valid finite measurements.")
    labels = _labels(keys)
    arrays = [measured[np.array([key == target for key in group_keys], dtype=bool) & finite]
              for target in keys]
    n = sum(map(len, arrays))
    if n > 10000:
        _reject("Two-sample KS supports at most 10000 selected observations; use auto or a within-group explicit sample.")
    group_counts = [{"label": label, "source_rows": source_counts[key],
                     "eligible_rows": len(array), "selected_rows": len(array)}
                    for key, label, array in zip(keys, labels, arrays)]
    alternative, requested = request.hyperparameters.ks_alternative, request.hyperparameters.ks_p_method
    statistic, p, p_status, actual, fallback, location, sign = _calculate(*arrays, alternative, requested)
    first_cdf, second_cdf = [int(np.searchsorted(np.sort(array), location, side="right")) / len(array) for array in arrays]
    gap = {"location": location, "first_cdf": first_cdf, "second_cdf": second_cdf,
           "signed_gap": first_cdf - second_cdf}
    pooled = np.concatenate(arrays)
    tie_count = n - len(np.unique(pooled))
    measurement_dtype = frame[feature].dtype
    integer_projection = getattr(measurement_dtype, "kind", "") in {"i", "u"}
    decimal_projection = getattr(measurement_dtype, "kind", "") == "O" and any(
        isinstance(value, Decimal) for value in frame[feature].array)
    plot_warning = PROJECTION_NOTE if decimal_projection or integer_projection and np.any(np.abs(pooled) >= 2**53) else None
    plot = _ecdf(*arrays, labels, location, feature, plot_warning)
    display = {"mode": plot["distribution"]["mode"], "displayed_points": len(plot["data"]),
               "selected_rows": n, "point_limit": POINT_LIMIT, "critical_location_retained": True}
    receipt = {"feature": feature, "statistic": statistic, "p_value": p, "p_status": p_status,
               "requested_p_method": requested, "actual_p_method": actual, "fallback_reason": fallback,
               "alternative": alternative, "statistic_location": location, "statistic_sign": sign,
               "group_counts": group_counts, "ties_present": bool(tie_count), "tie_count": tie_count,
               "selected_rows": n, "gap": gap, "ecdf_display": display,
               "coordinate_type": "float64", "projection_warning": PROJECTION_NOTE}
    notes = []
    if fallback:
        notes.append(f"KS p-value calculation fallback: requested {requested}, actual {actual}. {fallback}")
    if p_status == "underflow":
        notes.append("The finite-sample exact p-value is mathematically positive but underflowed floating-point resolution to zero.")
    elif p_status == "zero_approximation":
        notes.append("The asymptotic approximation returned zero; this is an approximate/numerical zero, not an exact finite-sample probability zero.")
    elif p_status == "unavailable_error":
        notes.append("The p-value is unavailable after numerical calculation; the statistic and group counts remain descriptive.")
    if tie_count:
        notes.append("Ties/discrete or rounded measurements are present. Continuous-null KS p calibration is not guaranteed, even with exact computation.")
    if statistic == 0:
        notes.append("No observed CDF gap in this tested direction (D=0); location/sign do not identify a difference and p=1 does not prove population equality.")
    direction = ("two-sided: F(first) differs from F(second)" if alternative == "two-sided" else
                 "F(first) < F(second); a smaller CDF corresponds to larger measured values" if alternative == "less" else
                 "F(first) > F(second); a larger CDF corresponds to smaller measured values")
    notes.extend([f"Ordered groups: first={labels[0]!r}, second={labels[1]!r}. Alternative: {direction}.",
                  "Independent observations/groups are required; matched before/after measurements need a paired design.",
                  "All KS statistics, gap and ECDF values use this same selected cohort; display thinning does not alter D or p.",
                  PROJECTION_NOTE])
    metric_values = {"feature": feature, "statistic": statistic, "p_value": p, "p_status": p_status,
                     "requested_p_method": requested, "actual_p_method": actual, "alternative": alternative,
                     "statistic_location": location, "statistic_sign": sign, "tie_count": tie_count,
                     "first_group": labels[0], "first_selected_n": len(arrays[0]),
                     "second_group": labels[1], "second_selected_n": len(arrays[1])}
    result.update(
        used_rows=n, dropped_rows=len(frame) - n, ks_test=receipt,
        metrics=[{"label": "KS D", "value": statistic}, {"label": "p-value", "value": p}],
        tables=[{"title": "KS test", "columns": list(metric_values), "rows": [metric_values]},
                {"title": "Group observation counts", "columns": list(group_counts[0]), "rows": group_counts}],
        plot=plot, notes=notes + list(result.get("notes", [])),
    )
    return result
