"""Whole-data categorical independence with bounded contingency outputs.

Numeric category keys retain their native precision. Only aggregate counts, never
source observations, are loaded by the SQL adapter.
"""
from decimal import Decimal
import math
import numbers

import numpy as np
import pandas as pd
from fastapi import HTTPException
from scipy import stats

from ... import engine as e
from .adaptive import Selection

MAX_LEVELS = 20
SPARSE_WARNING = ("Sparse expected counts: the asymptotic Pearson chi-square p-value may be unreliable. "
                  "For a sparse 2-by-2 table, consider Fisher's exact test.")
INDEPENDENCE_NOTE = ("The test assumes independent observations. Full-data counts do not establish "
                     "independence, representativeness, or causality. Paired or repeated observations require another design.")


def _reject(message):
    raise HTTPException(422, message)


def _dtype(metadata):
    if isinstance(metadata, dict):
        return str(metadata.get("dtype", ""))
    return str(metadata)


def allowed_dtype(dtype):
    value = dtype.strip().upper()
    if "[" in value or "]" in value:
        return False
    return (e.numeric(value) or value in {"BOOL", "BOOLEAN", "OBJECT", "STRING", "STR", "CATEGORY"}
            or value in {"VARCHAR", "CHAR", "BPCHAR", "TEXT"}
            or value.startswith(("VARCHAR(", "CHAR(", "ENUM(")))


def validate_roles(request, columns):
    """Validate exactly two categorical roles and whole-data execution settings."""
    features = list(request.features)
    if len(features) != 2 or len(set(features)) != 2:
        _reject("Categorical independence requires exactly two different category columns.")
    if any(name not in columns for name in features):
        _reject("Every selected category column must exist.")
    if any(not allowed_dtype(_dtype(columns[name])) for name in features):
        _reject("Category columns must contain scalar text, boolean, or finite numeric codes; temporal, nested and binary types are unsupported.")
    if request.execution_mode not in {"auto", "exact"}:
        _reject("Categorical independence requires whole-data auto or exact execution; sample/latest are unsupported.")
    if request.tuning.enabled:
        _reject("Parameter tuning is unavailable for categorical independence.")
    if request.persist_model:
        _reject("Categorical independence does not produce a stored prediction model.")
    return features


def _key(value):
    """Typed, sortable identity; do not merge string '1', numeric 1, and true."""
    if isinstance(value, (bool, np.bool_)):
        return ("boolean", "true" if value else "false")
    if isinstance(value, str):
        return ("string", value)
    if isinstance(value, (numbers.Real, Decimal)):
        number = Decimal(str(value))
        if not number.is_finite():
            return None
        # Numeric values within a column have numeric equality, without a DOUBLE cast.
        return ("number", number)
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    _reject("Category values must be scalar text, boolean, or finite numeric codes.")


def _sort_key(key):
    return (key[0], key[1])


def _labels(keys):
    def label(key):
        if key[0] != "number":
            return str(key[1])
        if key[1] == 0:
            return "0"
        # Decimal.normalize() rounds through the active decimal context, which
        # would merge distinct HUGEINT/DECIMAL categories above 28 digits.
        value = format(key[1], "f")
        return value.rstrip("0").rstrip(".") if "." in value else value

    labels = [label(key) for key in keys]
    # Keep the distinction visible for mixed object columns as well as internal.
    collisions = {label for label in labels if labels.count(label) > 1}
    return [f"{key[0]}: {label}" if label in collisions else label
            for key, label in zip(keys, labels)]


def _matrix(counts):
    row_keys = sorted({pair[0] for pair in counts}, key=_sort_key)
    column_keys = sorted({pair[1] for pair in counts}, key=_sort_key)
    if not 2 <= len(row_keys) <= MAX_LEVELS or not 2 <= len(column_keys) <= MAX_LEVELS:
        _reject("Each category column requires 2–20 observed levels among complete valid pairs.")
    row_positions = {key: index for index, key in enumerate(row_keys)}
    column_positions = {key: index for index, key in enumerate(column_keys)}
    observed = np.zeros((len(row_keys), len(column_keys)), dtype=np.int64)
    for (row, column), count in counts.items():
        observed[row_positions[row], column_positions[column]] += int(count)
    return observed, _labels(row_keys), _labels(column_keys)


def _evaluate(counts, source_rows, request):
    observed, row_labels, column_labels = _matrix(counts)
    used = int(observed.sum())
    test = stats.chi2_contingency(observed, correction=False)
    expected = np.asarray(test.expected_freq)
    residuals = (observed - expected) / np.sqrt(expected)
    r, c = observed.shape
    lt5 = int(np.count_nonzero(expected < 5))
    sparse = bool(expected.min() < 1 or lt5 / expected.size > .2)
    chi = float(test.statistic)
    values = {
        "test": "Pearson chi-square", "correction": False,
        "N": used, "rows_excluded": int(source_rows - used), "r": r, "c": c,
        "chi_square": chi, "df": int(test.dof), "p_value": float(test.pvalue),
        "cramers_v": math.sqrt(max(0., chi) / (used * min(r - 1, c - 1))),
        "min_expected": float(expected.min()), "expected_lt5_count": lt5,
        "expected_lt5_fraction": lt5 / expected.size,
    }
    tables = [{"title": "Metrics", "columns": list(values), "rows": [values]}]
    for title, matrix in [("Observed counts", observed), ("Expected counts", expected),
                          ("Pearson residuals", residuals)]:
        tables.append({
            "title": title, "columns": ["row_category", "column_category", "value"],
            "rows": [{"row_category": row_labels[i], "column_category": column_labels[j],
                      "value": int(matrix[i, j]) if title == "Observed counts" else float(matrix[i, j])}
                     for i in range(r) for j in range(c)],
        })
    notes = [
        "Pearson chi-square uses an asymptotic p-value without Yates continuity correction. Cramér's V is uncorrected.",
        "Rows missing either category or containing nonfinite numeric codes are excluded; blank strings remain categories.",
        "Pearson residuals describe cells; no cellwise p-values or multiple-comparison significance are provided.",
        INDEPENDENCE_NOTE,
    ]
    warnings = [SPARSE_WARNING] if sparse else []
    return {
        "method": "chi_square", "parameters": request.model_dump(),
        "source_rows": int(source_rows), "used_rows": used,
        "dropped_rows": int(source_rows - used), "sampled": False,
        "automatic_selection": Selection("full", int(source_rows), used, used, None).receipt(),
        "metrics": [{"label": "Pearson chi-square", "value": chi},
                    {"label": "p-value (asymptotic)", "value": float(test.pvalue)},
                    {"label": "Degrees of freedom", "value": int(test.dof)},
                    {"label": "Cramér's V (uncorrected)", "value": values["cramers_v"]}],
        "tables": tables, "notes": warnings + notes, "warnings": warnings,
        "plot": {"kind": "heatmap", "x_labels": column_labels, "y_labels": row_labels,
                 "x_name": request.features[1], "y_name": request.features[0],
                 "value_min": 0, "value_max": int(observed.max()), "value_format": "count",
                 "data": [[j, i, int(observed[i, j])] for i in range(r) for j in range(c)]},
    }


def _profile_columns(profile):
    columns = profile["columns"]
    return columns if isinstance(columns, dict) else {column["name"]: column for column in columns}


def run_sql(connection, source_sql, request, profile):
    columns = _profile_columns(profile)
    features = validate_roles(request, columns)
    predicates = []
    for name in features:
        column = e.ident(name)
        predicates.append(f"{column} IS NOT NULL")
        if e.numeric(_dtype(columns[name])):
            # Preserve category identity: use the original value, never finite()/DOUBLE.
            predicates.append(f"isfinite({column})")
    where = " AND ".join(predicates)
    source = f"({source_sql}) AS categorical_input"
    for name in features:
        levels = connection.execute(
            f"SELECT {e.ident(name)} FROM {source} WHERE {where} GROUP BY {e.ident(name)} LIMIT 21"
        ).fetchall()
        if not 2 <= len(levels) <= MAX_LEVELS:
            _reject("Each category column requires 2–20 observed levels among complete valid pairs.")
    source_rows = int(connection.execute(f"SELECT count(*) FROM {source}").fetchone()[0])
    grouped = connection.execute(
        f"SELECT {e.ident(features[0])}, {e.ident(features[1])}, count(*) FROM {source} "
        f"WHERE {where} GROUP BY {e.ident(features[0])}, {e.ident(features[1])}"
    ).fetchall()
    counts = {}
    for a, b, count in grouped:
        pair = (_key(a), _key(b))
        if None not in pair:
            counts[pair] = counts.get(pair, 0) + int(count)
    return _evaluate(counts, source_rows, request)


def run_frame(frame, request):
    columns = {name: str(frame[name].dtype) for name in frame.columns}
    features = validate_roles(request, columns)
    counts = {}
    row_levels, column_levels = set(), set()
    for a, b in frame[features].itertuples(index=False, name=None):
        pair = (_key(a), _key(b))
        if None in pair:
            continue
        row_levels.add(pair[0])
        column_levels.add(pair[1])
        if max(len(row_levels), len(column_levels)) > MAX_LEVELS:
            _reject("Each category column requires 2–20 observed levels among complete valid pairs.")
        counts[pair] = counts.get(pair, 0) + 1
    return _evaluate(counts, len(frame), request)


def preflight(connection, source_sql, request, profile):
    """Return the shared preflight core; central wrappers attach scope/policy."""
    try:
        result = run_sql(connection, source_sql, request, profile)
        return {"valid": True, "errors": [], "warnings": result["warnings"] + [INDEPENDENCE_NOTE],
                "valid_rows": result["used_rows"]}
    except HTTPException as exc:
        return {"valid": False, "errors": [str(exc.detail)], "warnings": [], "valid_rows": None}
