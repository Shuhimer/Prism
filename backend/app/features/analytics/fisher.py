"""Fisher exact inference with coherent count sampling and bounded solvers."""
import json
import math
import signal
import sys

CONDITIONAL_SUPPORT_LIMIT = 4001
# Importing SciPy can take seconds on a busy host, so startup has its own deadline.
WORKER_STARTUP_TIMEOUT_SECONDS = 30
WORKER_TIMEOUT_SECONDS = 5


def _support_width(matrix):
    a, b, c, d = (int(value) for row in matrix for value in row)
    lower = max(0, a + c - (c + d))
    upper = min(a + b, a + c)
    return upper - lower + 1


def _worker_main():
    """Static lightweight CLI: only four counts and confidence enter the child."""
    # Linux workers remain bounded even if cancellation terminates the parent.
    # Arm before importing SciPy, then restart the clock for the calculation.
    self_alarm = sys.platform.startswith("linux") and hasattr(signal, "setitimer")
    if self_alarm:
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.setitimer(signal.ITIMER_REAL, WORKER_STARTUP_TIMEOUT_SECONDS)
    try:
        import resource
    except ImportError:  # Non-POSIX: the parent deadline still applies.
        resource = None
    import time
    from scipy.stats import fisher_exact
    from scipy.stats.contingency import odds_ratio

    def emit(value):
        print(json.dumps(value, allow_nan=False), flush=True)

    if self_alarm:
        signal.setitimer(signal.ITIMER_REAL, WORKER_TIMEOUT_SECONDS)
    emit({"stage": "ready"})
    started = time.perf_counter()
    try:
        request = json.loads(sys.stdin.read())
        matrix = request["counts"]
        level = request["confidence_level"]
        if (len(matrix) != 2 or any(len(row) != 2 for row in matrix)
                or any(type(value) is not int or value < 0 for row in matrix for value in row)
                or not .5 <= level <= .999 or not math.isfinite(level)
                or any(sum(row) <= 0 for row in matrix)
                or any(sum(matrix[i][j] for i in range(2)) <= 0 for j in range(2))):
            raise ValueError("Invalid bounded worker input")
        p = float(fisher_exact(matrix, alternative="two-sided").pvalue)
        if not math.isfinite(p) or not 0 <= p <= 1:
            raise ValueError("Invalid p-value")
        emit({"stage": "p", "value": p, "status": "underflow" if p == 0 else "finite"})
    except Exception:
        emit({"stage": "error", "component": "p"})
        return
    if _support_width(matrix) > CONDITIONAL_SUPPORT_LIMIT:
        emit({"stage": "effects", "effect_status": "unavailable_budget",
              "diagnostics": {"solver_seconds": time.perf_counter() - started,
                              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None}})
        return
    try:
        estimate = odds_ratio(matrix, kind="conditional")
        interval = estimate.confidence_interval(confidence_level=level)

        def bound(value, upper=False):
            value = float(value)
            if math.isnan(value) or value < 0:
                raise ValueError("Invalid conditional effect")
            if math.isinf(value):
                return None, "unbounded" if upper else "infinite"
            return value, "zero" if value == 0 else "finite"

        point, point_status = bound(estimate.statistic)
        low, low_status = bound(interval.low)
        high, high_status = bound(interval.high, upper=True)
        emit({"stage": "effects", "effect_status": "finite",
              "conditional_odds_ratio": point, "odds_ratio_status": point_status,
              "ci_lower": low, "ci_lower_status": low_status,
              "ci_upper": high, "ci_upper_status": high_status,
              "diagnostics": {"solver_seconds": time.perf_counter() - started,
                              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None}})
    except Exception:
        emit({"stage": "error", "component": "effects"})


# Exit before importing pandas/engine/app infrastructure in the solver child.
if __name__ == "__main__":
    if sys.argv[1:] != ["--worker"]:
        raise SystemExit(2)
    _worker_main()
    raise SystemExit(0)

from bisect import bisect_right
from pathlib import Path
import random
import subprocess
import threading

import numpy as np
from fastapi import HTTPException

from ... import engine as e
from .adaptive import Selection
from .categorical import allowed_dtype, _dtype, _key, _labels, _matrix, _profile_columns, _sort_key

BUDGET_NOTE = ("Conditional odds ratio and exact confidence interval are unavailable for this full table's "
               "support width. Full counts and Fisher p-value are retained; an explicit uniform sample of "
               "at most 8000 complete pairs can reduce the effect calculation cost.")
SAMPLE_LEVEL_NOTE = ("The uniform sample did not retain both observed levels on each axis. "
                     "Sample counts are retained, but Fisher p-value and effects are unavailable; "
                     "no stratification, retry or invented observations were used.")
INDEPENDENCE_NOTE = ("Fisher's exact test assumes independent observations and a fixed-margin conditional model. "
                     "The selected columns do not verify independence or representativeness. "
                     "For matched before/after subjects, use a paired method such as McNemar.")


def _reject(message):
    raise HTTPException(422, message)


def validate_roles(request, columns):
    features = list(request.features)
    if len(features) != 2 or len(set(features)) != 2:
        _reject("Fisher exact requires exactly two different categorical columns.")
    if any(name not in columns for name in features):
        _reject("Every selected category column must exist.")
    if any(not allowed_dtype(_dtype(columns[name])) for name in features):
        _reject("Category columns must be scalar text, boolean or finite numeric codes; temporal, nested and binary types are unsupported.")
    if request.execution_mode not in {"auto", "exact", "sample"}:
        _reject("Fisher exact supports full auto/exact or an explicit uniform complete-pair sample.")
    if request.execution_mode == "sample" and request.sample_size > 8000:
        _reject("Explicit Fisher sampling supports at most 8000 complete pairs.")
    if request.tuning.enabled or request.persist_model:
        _reject("Fisher exact does not support parameter tuning or stored prediction models.")
    level = request.confidence_level
    if not math.isfinite(level) or not .5 <= level <= .999:
        _reject("Confidence level must be finite and between .5 and .999.")
    return features


def _worker_command():
    return [sys.executable, "-m", "app.features.analytics.fisher", "--worker"]


def _empty_effect(status):
    return {"conditional_odds_ratio": None, "odds_ratio_status": status,
            "ci_lower": None, "ci_lower_status": status,
            "ci_upper": None, "ci_upper_status": status, "effect_status": status}


def _communicate(process, payload):
    """Return worker output and whether its startup or calculation deadline passed."""
    timed_out = threading.Event()

    def expire():
        timed_out.set()
        process.kill()

    def deadline(seconds):
        timer = threading.Timer(seconds, expire)
        timer.daemon = True
        timer.start()
        return timer

    lines = []
    timer = deadline(WORKER_STARTUP_TIMEOUT_SECONDS)
    try:
        try:
            # The payload is four counts and a level, so it always fits the pipe.
            process.stdin.write(payload)
            process.stdin.close()
        except OSError:  # The worker exited early; its output still decides the result.
            pass
        for line in process.stdout:
            lines.append(line)
            if line.strip() == '{"stage": "ready"}':
                timer.cancel()
                timer = deadline(WORKER_TIMEOUT_SECONDS)
        process.wait()
    except BaseException:
        process.kill()
        process.wait()
        raise
    finally:
        timer.cancel()
        process.stdout.close()
    return "".join(lines), timed_out.is_set()


def _solve(matrix, confidence_level):
    """Kill and reap one static worker; retain a validated p flushed before timeout."""
    budget = _support_width(matrix) > CONDITIONAL_SUPPORT_LIMIT
    result = {"p_value": None, "p_status": "unavailable_error",
              **_empty_effect("unavailable_budget" if budget else "unavailable_error")}
    payload = json.dumps({"counts": [[int(value) for value in row] for row in matrix],
                          "confidence_level": confidence_level}, allow_nan=False)
    try:
        process = subprocess.Popen(_worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, shell=False,
                                   cwd=Path(__file__).resolve().parents[3])
    except OSError:
        return result
    output, timed_out = _communicate(process, payload)
    if process.returncode == -getattr(signal, "SIGALRM", 14):
        timed_out = True
    p_received, effects_received = False, False
    for line in output.splitlines():
        try:
            message = json.loads(line)
            if message.get("stage") == "p" and not p_received:
                value, status = message["value"], message["status"]
                if (type(value) not in (int, float) or not math.isfinite(value)
                        or not 0 <= value <= 1 or status not in {"finite", "underflow"}
                        or (status == "underflow") != (value == 0)):
                    continue
                result.update(p_value=float(value), p_status=status)
                p_received = True
            elif message.get("stage") == "effects" and not effects_received:
                status = message["effect_status"]
                if status == "unavailable_budget" and budget:
                    result.update(_empty_effect(status))
                    effects_received = True
                elif status == "finite" and not budget:
                    values = {}
                    for name, status_key, statuses in [
                        ("conditional_odds_ratio", "odds_ratio_status", {"finite", "zero", "infinite"}),
                        ("ci_lower", "ci_lower_status", {"finite", "zero", "infinite"}),
                        ("ci_upper", "ci_upper_status", {"finite", "zero", "unbounded"}),
                    ]:
                        value, bound_status = message[name], message[status_key]
                        if bound_status not in statuses:
                            raise ValueError("Invalid effect status")
                        if bound_status in {"infinite", "unbounded"}:
                            if value is not None:
                                raise ValueError("Non-null unbounded value")
                        elif (type(value) not in (int, float) or not math.isfinite(value)
                              or value < 0 or (bound_status == "zero") != (value == 0)):
                            raise ValueError("Invalid finite effect")
                        values.update({name: value, status_key: bound_status})
                    result.update(values, effect_status="finite")
                    effects_received = True
                if "diagnostics" in message:
                    result["worker_diagnostics"] = message["diagnostics"]
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    if timed_out:
        if not p_received:
            result["p_status"] = "unavailable_timeout"
        if not effects_received and not budget:
            result.update(_empty_effect("unavailable_timeout"))
    return result


def _collect_sql(connection, source_sql, request, profile):
    columns = _profile_columns(profile)
    features = validate_roles(request, columns)
    predicates = []
    for name in features:
        identifier = e.ident(name)
        predicates.append(f"{identifier} IS NOT NULL")
        if e.numeric(_dtype(columns[name])):
            predicates.append(f"isfinite({identifier})")
    where = " AND ".join(predicates)
    source = f"({source_sql}) AS fisher_input"
    for name in features:
        levels = connection.execute(
            f"SELECT {e.ident(name)} FROM {source} WHERE {where} GROUP BY {e.ident(name)} LIMIT 3"
        ).fetchall()
        if len(levels) != 2:
            _reject("Fisher exact requires exactly two observed levels per axis among complete valid pairs.")
    source_rows = int(connection.execute(f"SELECT count(*) FROM {source}").fetchone()[0])
    grouped = connection.execute(
        f"SELECT {e.ident(features[0])},{e.ident(features[1])},count(*) FROM {source} "
        f"WHERE {where} GROUP BY {e.ident(features[0])},{e.ident(features[1])}"
    ).fetchall()
    counts = {}
    for a, b, count in grouped:
        pair = (_key(a), _key(b))
        if None not in pair:
            counts[pair] = counts.get(pair, 0) + int(count)
    return counts, source_rows


def _collect_frame(frame, request):
    validate_roles(request, {name: str(frame[name].dtype) for name in frame.columns})
    counts, left, right = {}, set(), set()
    for a, b in frame[list(request.features)].itertuples(index=False, name=None):
        pair = (_key(a), _key(b))
        if None in pair:
            continue
        left.add(pair[0])
        right.add(pair[1])
        if max(len(left), len(right)) > 2:
            _reject("Fisher exact requires exactly two observed levels per axis among complete valid pairs.")
        counts[pair] = counts.get(pair, 0) + 1
    return counts, len(frame)


def _sample_counts(matrix, size):
    """Uniform pair sample via conceptual cell blocks; exact hypergeometric law."""
    flat = [int(value) for row in matrix for value in row]
    n = sum(flat)
    endpoints, total = [], 0
    for value in flat:
        total += value
        endpoints.append(total)
    selected = [0, 0, 0, 0]
    for index in random.Random(42).sample(range(n), min(size, n)):
        selected[bisect_right(endpoints, index)] += 1
    return np.array(selected, dtype=np.int64).reshape(2, 2)


def _prepare(counts, source_rows, request):
    full, row_labels, column_labels = _matrix(counts)
    if full.shape != (2, 2):
        _reject("Fisher exact requires exactly two observed levels per axis among complete valid pairs.")
    eligible = int(full.sum())
    sampled = request.execution_mode == "sample"
    matrix = _sample_counts(full, request.sample_size) if sampled else full
    used = int(matrix.sum())
    receipt = Selection("uniform" if sampled else "full", int(source_rows), eligible, used,
                        8000 if sampled else None).receipt()
    row_keys = sorted({pair[0] for pair in counts}, key=_sort_key)
    column_keys = sorted({pair[1] for pair in counts}, key=_sort_key)

    def levels(keys, labels):
        return [{"label": label, "type": key[0], "value": _labels([key])[0]}
                for key, label in zip(keys, labels)]

    available = bool(all(matrix.sum(axis=0) > 0) and all(matrix.sum(axis=1) > 0))
    budget = {"support_width": _support_width(matrix),
              "conditional_support_limit": CONDITIONAL_SUPPORT_LIMIT,
              "effects_available": available and _support_width(matrix) <= CONDITIONAL_SUPPORT_LIMIT,
              "p_available": available, "worker_timeout_seconds": WORKER_TIMEOUT_SECONDS}
    warnings = []
    if not available:
        warnings.append(SAMPLE_LEVEL_NOTE)
    elif not budget["effects_available"]:
        warnings.append(BUDGET_NOTE)
    if sampled:
        warnings.append("A reproducible uniform sample of complete pairs is used for all statistics. "
                        "Results describe that sample, not the full-population contingency table.")
    return matrix, row_labels, column_labels, levels(row_keys, row_labels), levels(column_keys, column_labels), receipt, budget, warnings


def _evaluate(counts, source_rows, request):
    matrix, row_labels, column_labels, row_levels, column_levels, receipt, budget, warnings = _prepare(counts, source_rows, request)
    n = int(matrix.sum())
    if budget["p_available"]:
        solved = _solve(matrix, request.confidence_level)
    else:
        solved = {"p_value": None, "p_status": "unavailable_selected_levels",
                  **_empty_effect("unavailable_selected_levels")}
    direction = (f"Odds of {request.features[1]}={column_labels[0]!r} versus {column_labels[1]!r} "
                 f"in {request.features[0]}={row_labels[0]!r}, divided by those odds in {row_labels[1]!r}; "
                 "conditional estimate, not the sample cross-product ratio.")
    inference = {key: value for key, value in solved.items() if key != "worker_diagnostics"}
    inference.update(test="Fisher exact (two-sided)", confidence_level=request.confidence_level,
                     confidence_interval_method="conditional equal-tailed exact",
                     odds_direction=direction, row_levels=row_levels, column_levels=column_levels,
                     sampled=request.execution_mode == "sample",
                     population_rows=receipt["population_rows"], eligible_rows=receipt["eligible_rows"],
                     selected_rows=receipt["selected_rows"], excluded_invalid_rows=receipt["excluded_invalid_rows"],
                     unselected_eligible_rows=receipt["unselected_eligible_rows"],
                     support_width=budget["support_width"], conditional_support_limit=CONDITIONAL_SUPPORT_LIMIT,
                     worker_timeout_seconds=WORKER_TIMEOUT_SECONDS)
    status_notes = []
    if solved["p_status"] == "underflow":
        status_notes.append("The positive exact p-value underflowed floating-point resolution to 0; this is not a mathematical zero.")
    elif solved["p_status"].startswith("unavailable_"):
        status_notes.append(f"Fisher p-value is {solved['p_status']}; observed counts remain available.")
    if solved["effect_status"].startswith("unavailable_") and solved["effect_status"] != "unavailable_selected_levels":
        status_notes.append(f"Conditional odds ratio and exact confidence interval are {solved['effect_status']}; no substitute estimate or interval is reported.")
    if solved["odds_ratio_status"] in {"zero", "infinite"}:
        status_notes.append(f"Conditional odds ratio status: {solved['odds_ratio_status']}; confidence bounds retain explicit zero/unbounded status.")
    a, b, c, d = (int(value) for row in matrix for value in row)
    values = {"N": n, **{key: inference[key] for key in [
        "p_value", "p_status", "conditional_odds_ratio", "odds_ratio_status",
        "ci_lower", "ci_lower_status", "ci_upper", "ci_upper_status", "confidence_level", "effect_status"]},
        "a": a, "b": b, "c": c, "d": d,
        "rows_excluded": int(source_rows - n),
        "excluded_invalid_rows": receipt["excluded_invalid_rows"],
        "unselected_eligible_rows": receipt["unselected_eligible_rows"],
        "support_width": budget["support_width"]}
    return {
        "method": "fisher_exact", "parameters": request.model_dump(), "source_rows": int(source_rows),
        "used_rows": n, "dropped_rows": int(source_rows - n), "sampled": request.execution_mode == "sample",
        "sample_rows": n if request.execution_mode == "sample" else None,
        "automatic_selection": receipt, "inference": inference,
        "metrics": [{"label": "p-value (exact two-sided)", "value": solved["p_value"]},
                    {"label": "Conditional odds ratio", "value": solved["conditional_odds_ratio"]}],
        "tables": [{"title": "Metrics", "columns": list(values), "rows": [values]},
                   {"title": "Observed counts", "columns": ["row_category", "column_category", "value"],
                    "rows": [{"row_category": row_labels[i], "column_category": column_labels[j],
                              "value": int(matrix[i, j])} for i in range(2) for j in range(2)]}],
        "plot": {"kind": "heatmap", "x_labels": column_labels, "y_labels": row_labels,
                 "x_name": request.features[1], "y_name": request.features[0],
                 "value_min": 0, "value_max": int(matrix.max()), "value_format": "count",
                 "data": [[j, i, int(matrix[i, j])] for i in range(2) for j in range(2)]},
        "warnings": status_notes + warnings,
        "notes": status_notes + warnings + [direction, INDEPENDENCE_NOTE,
                  "Fisher's two-sided p-value uses probability ordering; the exact conditional confidence interval is equal-tailed. They need not invert at a common significance threshold.",
                  "Blank strings remain categories; NULL/nonfinite pairs are excluded. Numeric category precision is preserved."],
    }


def run_sql(connection, source_sql, request, profile):
    return _evaluate(*_collect_sql(connection, source_sql, request, profile), request)


def run_frame(frame, request):
    return _evaluate(*_collect_frame(frame, request), request)


def preflight(connection, source_sql, request, profile):
    """Only counts/selection/budget checks; never launch a statistical solver."""
    try:
        counts, source_rows = _collect_sql(connection, source_sql, request, profile)
        matrix, _, _, row_levels, column_levels, receipt, budget, warnings = _prepare(counts, source_rows, request)
        return {"valid": True, "errors": [], "warnings": warnings + [INDEPENDENCE_NOTE],
                "valid_rows": int(matrix.sum()), "row_levels": row_levels, "column_levels": column_levels,
                "automatic_selection": receipt, "inference_budget": budget}
    except HTTPException as exc:
        return {"valid": False, "errors": [str(exc.detail)], "warnings": [], "valid_rows": None}
