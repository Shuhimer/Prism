"""Full-population Welch ANOVA from bounded native group summaries."""
from decimal import Decimal, localcontext
import math

import numpy as np
from fastapi import HTTPException
from scipy import stats

from ... import engine as e
from .adaptive import Selection
from .categorical import _dtype, _key, _labels, _profile_columns, _sort_key, allowed_dtype

PRECISION_NOTE = ("Measurements use finite Float64 projection; finer source distinctions may merge. "
                  "Native group identity is separate. High-precision summary arithmetic does not restore lost source measurement precision.")
MOMENT_POLICY = "Exact raw binary64 signed mean; within-group anchor/scaled sample variance; finite raw residual before overflow fallback"
WEIGHT_POLICY = "Decimal80 inverse variances and normalized weights; no epsilon or group removal"


def _reject(message):
    raise HTTPException(422, message)


def validate_roles(request, columns):
    from .welch_anova_policy import validate_settings
    validate_settings(request, request.features)
    feature = request.features[0]
    if feature not in columns or not e.numeric(_dtype(columns[feature])):
        _reject("Welch ANOVA requires one numeric measurement per independent column result.")
    if request.group not in columns or not allowed_dtype(_dtype(columns[request.group])):
        _reject("Choose a separate scalar text, boolean or finite numeric group column.")
    return [feature]


def _structure(records):
    from .welch_anova_policy import MAX_GROUPS
    if not 2 <= len(records) <= MAX_GROUPS:
        _reject("Welch ANOVA requires 2–20 source groups. Groups with no valid measurements are retained; filter the group universe explicitly.")


def _collect_sql(connection, source_sql, request, profile):
    columns = _profile_columns(profile)
    feature = validate_roles(request, columns)[0]
    group = e.ident(request.group)
    dtype = _dtype(columns[request.group])
    group_where = f"{group} IS NOT NULL" + (f" AND isfinite({group})" if e.numeric(dtype) else "")
    base = f"SELECT {group} AS g,{e.finite(feature)} AS v FROM ({source_sql}) AS welch_source WHERE {group_where}"
    levels = connection.execute(f"SELECT g FROM ({base}) AS levels GROUP BY g LIMIT 21").fetchall()
    _structure(levels)
    source_rows = int(connection.execute(f"SELECT count(*) FROM ({source_sql}) AS source_count").fetchone()[0])
    query = f"""
        WITH base AS ({base}),
        bounds AS (
            SELECT g,count(*) AS source_n,count(v) AS n,min(v) AS anchor,max(v) AS high
            FROM base GROUP BY g
        ),
        scaled AS (
            SELECT *,CASE WHEN n=0 OR high=anchor THEN 1.0
                      WHEN isfinite(high-anchor) THEN high-anchor
                      ELSE greatest(abs(anchor),abs(high)) END AS scale
            FROM bounds
        ),
        residuals AS (
            SELECT b.g,
                   CASE WHEN b.v IS NULL THEN NULL
                        WHEN isfinite(b.v-s.anchor) THEN (b.v-s.anchor)/s.scale
                        ELSE b.v/s.scale-s.anchor/s.scale END AS d
            FROM base b JOIN scaled s ON b.g=s.g
        )
        SELECT s.g,s.source_n,s.n,s.anchor,s.scale,avg(r.d),var_samp(r.d)
        FROM scaled s LEFT JOIN residuals r ON s.g=r.g
        GROUP BY s.g,s.source_n,s.n,s.anchor,s.scale
    """
    rows = connection.execute(query).fetchall()
    # Exact binary64 raw sums keep finite cancellation residues that an inverse
    # anchor/scale mean cannot recover. At most 20×2048 exponent summaries.
    exponent = "CASE WHEN v=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(v)))-54 AS INTEGER)) END"
    coefficients = connection.execute(f"SELECT g,{exponent} AS exponent,CAST(sum(CAST(CAST(v/pow(2.0,{exponent}) AS BIGINT) AS BIGNUM)) AS VARCHAR) FROM ({base}) WHERE v IS NOT NULL GROUP BY g,exponent").fetchall()
    # DuckDB FLOAT fetchall promotes Float32; restore its category representation.
    native = lambda value: np.float32(value) if dtype.upper() in {"FLOAT", "FLOAT32", "REAL"} else value
    totals = {}
    with localcontext() as context:
        context.prec = 1600
        for g, exponent, coefficient in coefficients:
            key = _key(native(g))
            totals[key] = totals.get(key, Decimal(0)) + Decimal(coefficient) * Decimal(2) ** exponent
        records = [(_key(native(g)), int(raw), int(n), anchor, scale, mean, variance,
                    totals.get(_key(native(g)), Decimal(0)) / int(n) if n else None)
                   for g, raw, n, anchor, scale, mean, variance in rows]
    return records, source_rows, _dtype(columns[feature])


def _collect_frame(frame, request):
    validate_roles(request, {name: str(frame[name].dtype) for name in frame.columns})
    try:
        measured = frame[request.features[0]].to_numpy(dtype=np.float64, na_value=np.nan)
    except (ValueError, TypeError, OverflowError) as exc:
        raise HTTPException(422, "Selected measurements must be representable as finite Float64.") from exc
    group_values = frame[request.group].to_numpy()
    groups = {}
    # Two bounded-summary passes avoid constructing a list of every group's raw
    # observations or a per-row list of Decimal category keys.
    for raw_key, value in zip(group_values, measured):
        key = _key(raw_key)
        if key is None:
            continue
        entry = groups.setdefault(key, {"source_n": 0, "n": 0, "anchor": None, "high": None, "raw_sum_units": 0})
        if len(groups) > 20:
            _reject("Welch ANOVA supports at most 20 source groups; filter the group universe.")
        entry["source_n"] += 1
        if math.isfinite(value):
            value = float(value)
            entry["n"] += 1
            numerator, denominator = value.as_integer_ratio()
            entry["raw_sum_units"] += numerator << (1074 - (denominator.bit_length() - 1))
            entry["anchor"] = value if entry["anchor"] is None else min(entry["anchor"], value)
            entry["high"] = value if entry["high"] is None else max(entry["high"], value)
    _structure(groups)
    for entry in groups.values():
        anchor, high = entry["anchor"], entry["high"]
        span = high - anchor if entry["n"] else 0.
        entry["scale"] = 1. if not entry["n"] or high == anchor else span if math.isfinite(span) else max(abs(anchor), abs(high))
        entry.update(seen=0, mean=0., m2=0.)
    for raw_key, value in zip(group_values, measured):
        key = _key(raw_key)
        if key is None or not math.isfinite(value):
            continue
        entry = groups[key]
        anchor, scale = entry["anchor"], entry["scale"]
        residual = float(value) - anchor
        d = residual / scale if math.isfinite(residual) else float(value) / scale - anchor / scale
        entry["seen"] += 1
        delta = d - entry["mean"]
        entry["mean"] += delta / entry["seen"]
        entry["m2"] += delta * (d - entry["mean"])
    with localcontext() as context:
        context.prec = 1600
        quantum = Decimal(2) ** -1074
        records = [(key, entry["source_n"], entry["n"], entry["anchor"], entry["scale"],
                    entry["mean"] if entry["n"] else None,
                    entry["m2"] / (entry["n"] - 1) if entry["n"] >= 2 else None,
                    Decimal(entry["raw_sum_units"]) * quantum / entry["n"] if entry["n"] else None)
                   for key, entry in groups.items()]
    return records, len(frame), str(frame[request.features[0]].dtype)


def _number(value):
    if value is None:
        return None, "unavailable", None
    text = format(value, ".16E") if value else "0"
    number = float(value)
    if not math.isfinite(number):
        return None, "overflow", text
    if number == 0 and value != 0:
        return None, "underflow", text
    return number, "zero" if value == 0 else "finite", text


def _summaries(records):
    from .welch_anova_policy import SUMMARY_PRECISION
    records = sorted(records, key=lambda record: _sort_key(record[0]))
    labels = _labels([record[0] for record in records])
    public, internal = [], []
    with localcontext() as context:
        context.prec = SUMMARY_PRECISION
        for label, record in zip(labels, records):
            _, source_n, n, anchor, scale, mean, variance = record[:7]
            exact_mean = record[7] if len(record) > 7 else None
            reasons = []
            center, dispersion = None, None
            numerical = False
            if n:
                if mean is None or not all(math.isfinite(value) for value in [anchor, scale, mean]):
                    numerical = True
                else:
                    # fma avoids rounding a huge product before cancellation.
                    center = exact_mean if exact_mean is not None else Decimal.from_float(float(scale)).fma(
                        Decimal.from_float(float(mean)), Decimal.from_float(float(anchor)))
            if n < 2:
                reasons.append("Fewer than two finite observations")
            elif variance is None or not math.isfinite(variance) or variance < 0:
                numerical = True
            else:
                dispersion = Decimal.from_float(float(variance)) * Decimal.from_float(float(scale)) ** 2
                if dispersion == 0:
                    reasons.append("Zero observed sample variance")
            if numerical:
                reasons.append("Numerical moment unavailable")
            mean_value, mean_status, mean_text = _number(center)
            variance_value, variance_status, variance_text = _number(dispersion)
            if n < 2:
                variance_status = "insufficient_observations"
            eligibility = ("unavailable_group_size" if n < 2 else "unavailable_numerical" if numerical else
                           "unavailable_zero_variance" if dispersion == 0 else "eligible")
            public.append({
                "label": label, "source_rows": source_n, "valid_rows": n, "excluded_rows": source_n - n, "n": n,
                "mean": mean_value, "mean_status": mean_status, "mean_text": mean_text,
                "variance": variance_value, "variance_status": variance_status, "variance_text": variance_text,
                "eligible": eligibility == "eligible", "eligibility_status": eligibility, "reasons": reasons,
                "relative_weight": None, "relative_weight_status": "not_computed",
            })
            internal.append({"n": n, "mean": center, "variance": dispersion, "key": record[0]})
    return public, internal


def _test_status(groups):
    states = {group["eligibility_status"] for group in groups}
    for status in ["unavailable_group_size", "unavailable_numerical", "unavailable_zero_variance"]:
        if status in states:
            return status
    return "computed"


def _infer(groups, internal):
    from .welch_anova_policy import SUMMARY_PRECISION
    status = _test_status(groups)
    output = {"test_status": status, "statistic": None, "statistic_status": status,
              "statistic_text": None, "df1": None, "df2": None, "p_value": None, "p_status": status}
    if status != "computed":
        return output
    try:
        with localcontext() as context:
            context.prec = SUMMARY_PRECISION
            k = len(internal)
            weights = [Decimal(group["n"]) / group["variance"] for group in internal]
            total = sum(weights)
            ratios = [weight / total for weight in weights]
            # Center at the most precise group before the weighted sum, avoiding
            # an unnecessary huge grand-mean subtraction at common offsets.
            anchor = internal[max(range(k), key=weights.__getitem__)]["mean"]
            differences = [group["mean"] - anchor for group in internal]
            center = sum(ratio * difference for ratio, difference in zip(ratios, differences))
            s = sum((1 - ratio) ** 2 / Decimal(group["n"] - 1) for ratio, group in zip(ratios, internal))
            numerator = sum(weight * (difference - center) ** 2 for weight, difference in zip(weights, differences)) / (k - 1)
            correction = 1 + Decimal(2 * (k - 2)) * s / Decimal(k * k - 1)
            statistic = numerator / correction
            df2_decimal = Decimal(k * k - 1) / (3 * s)
            f_value = float(statistic)
            df2 = float(df2_decimal)
            if not math.isfinite(f_value) or not math.isfinite(df2) or f_value < 0 or df2 <= 0:
                raise ArithmeticError("Dimensionless statistic is unrepresentable")
            p = float(stats.f.sf(f_value, k - 1, df2))
            if not math.isfinite(p) or not 0 <= p <= 1:
                raise ArithmeticError("Invalid F survival probability")
            output.update(statistic=f_value, statistic_status="underflow" if f_value == 0 and statistic != 0 else "finite",
                          statistic_text=format(statistic, ".16E"), df1=k - 1, df2=df2,
                          p_value=p, p_status="underflow" if p == 0 else "finite")
            for group, ratio in zip(groups, ratios):
                value, state, _ = _number(ratio)
                group.update(relative_weight=value, relative_weight_status=state)
    except (ArithmeticError, ValueError, OverflowError):
        output.update(test_status="unavailable_numerical", statistic_status="unavailable_numerical",
                      p_status="unavailable_numerical")
    return output


def _evaluate(records, source_rows, dtype, request):
    groups, internal = _summaries(records)
    outcome = _infer(groups, internal)
    eligible = sum(group["n"] for group in groups)
    invalid = [{"label": group["label"], "reasons": group["reasons"]} for group in groups if not group["eligible"]]
    receipt = {
        "feature": request.features[0], "group_column": request.group, **outcome,
        "source_rows": int(source_rows), "eligible_rows": eligible, "descriptive_rows": eligible,
        "test_rows": eligible if outcome["test_status"] == "computed" else None,
        "group_count": len(groups), "groups": groups, "invalid_groups": invalid,
        "source_measurement_dtype": dtype, "coordinate_type": "float64", "projection_warning": PRECISION_NOTE,
        "moment_policy": MOMENT_POLICY, "weight_policy": WEIGHT_POLICY,
    }
    notes = []
    if outcome["test_status"] != "computed":
        notes.append(f"Welch ANOVA test is {outcome['test_status']}; every source group's descriptive evidence is retained. No group was dropped, no variance epsilon or classical-ANOVA fallback was used.")
    if outcome["p_status"] == "underflow":
        notes.append("The finite-statistic F-tail p-value underflowed floating-point resolution to zero; its mathematical value is positive.")
    if any(group["variance_status"] in {"overflow", "underflow"} for group in groups):
        notes.append("Some raw-unit variances cannot be displayed as finite Float64. Their text/status is preserved; positive internal scaled variance may still support a computed test.")
    notes.extend([
        "This omnibus test compares independent group means without requiring equal variances. It does not identify which groups differ or prove causality.",
        "Full filtered source groups are retained, including groups with no finite measurements. Per-feature cohorts and exclusion counts can differ.",
        "Missing/nonfinite group IDs are excluded from the group universe; invalid measurements remain in each source group's exclusion count.",
        PRECISION_NOTE,
    ])
    metric_values = {"feature": request.features[0], "test_status": outcome["test_status"],
                     "F": outcome["statistic"], "df1": outcome["df1"], "df2": outcome["df2"],
                     "p_value": outcome["p_value"], "p_status": outcome["p_status"],
                     "eligible_rows": eligible, "test_rows": receipt["test_rows"], "group_count": len(groups)}
    result = {
        "method": "welch_anova", "parameters": request.model_dump(),
        "source_rows": int(source_rows), "used_rows": eligible, "dropped_rows": int(source_rows - eligible),
        "sampled": False, "automatic_selection": Selection("full", int(source_rows), eligible, eligible, None).receipt(),
        "welch_test": receipt,
        "metrics": [{"label": "Welch F", "value": outcome["statistic"]}, {"label": "df1", "value": outcome["df1"]},
                    {"label": "df2", "value": outcome["df2"]}, {"label": "p-value", "value": outcome["p_value"]}],
        "tables": [{"title": "Welch ANOVA", "columns": list(metric_values), "rows": [metric_values]},
                   {"title": "Group descriptive statistics", "columns": list(groups[0]), "rows": groups}],
        "plot": None, "notes": notes,
    }
    from .welch_contrasts import attach
    return attach(result, groups, internal, request)


def run_sql(connection, source_sql, request, profile):
    return _evaluate(*_collect_sql(connection, source_sql, request, profile), request)


def run_frame(frame, request):
    return _evaluate(*_collect_frame(frame, request), request)


def preflight(connection, source_sql, request, profile):
    try:
        records, source_rows, dtype = _collect_sql(connection, source_sql, request, profile)
        groups, internal = _summaries(records)
        status = _test_status(groups)
        warnings = [] if status == "computed" else [
            f"Test will be {status}; all group descriptives remain available. Correct or review the flagged groups to obtain inference."]
        pairs=len(groups)*(len(groups)-1)//2
        eligible_pairs=sum(a['n']>=2 and b['n']>=2 and a['variance'] is not None and b['variance'] is not None and (a['variance']>0 or b['variance']>0) for index,a in enumerate(internal) for b in internal[index+1:])
        contrast_family=({"mode":"all_pairs","group_count":len(groups),"pairs_per_feature":pairs,"feature_count":1,"requested_comparisons":pairs,"eligible_comparisons":eligible_pairs,"coverage":"pointwise","confidence_level":request.confidence_level,"correction":"Holm"} if getattr(request,'welch_contrasts','none')=='all_pairs' else None)
        return {**({"contrast_family":contrast_family} if contrast_family else {}),"valid": True, "errors": [], "warnings": warnings,
                "valid_rows": sum(group["n"] for group in groups),
                "test_status": status, "group_summaries": groups,
                "invalid_groups": [{"label": group["label"], "reasons": group["reasons"]} for group in groups if not group["eligible"]],
                "source_rows": int(source_rows), "source_measurement_dtype": dtype}
    except HTTPException as exc:
        return {"valid": False, "errors": [str(exc.detail)], "warnings": [], "valid_rows": None}
