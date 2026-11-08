"""Exact two-sided McNemar inference for matched, identically coded states."""
import json

from fastapi import HTTPException
from scipy.stats import binomtest

from ... import engine as e
from .adaptive import Selection
from .categorical import allowed_dtype, _dtype, _key, _labels, _profile_columns, _sort_key

MAX_TOKEN_BYTES = 8192
PAIRING_NOTE = ("Each row must contain the same subject before and after, using the same state coding. "
                "Matching and independence between subjects cannot be verified from the selected columns.")


def _reject(message):
    raise HTTPException(422, message)


def validate_roles(request, columns):
    features = list(request.features)
    if len(features) != 2 or len(set(features)) != 2:
        _reject("McNemar requires exactly two different matched columns, ordered before then after.")
    if any(name not in columns for name in features):
        _reject("Every selected matched category column must exist.")
    if any(not allowed_dtype(_dtype(columns[name])) for name in features):
        _reject("Matched states must be scalar text, boolean, or finite numeric codes; temporal, nested and binary types are unsupported.")
    if request.execution_mode not in {"auto", "exact"}:
        _reject("McNemar requires whole-data auto or exact execution; sample/latest are unsupported.")
    if request.tuning.enabled:
        _reject("Parameter tuning is unavailable for McNemar.")
    if request.persist_model:
        _reject("McNemar does not produce a stored prediction model.")
    return features


def _token(key):
    token = json.dumps([key[0], _labels([key])[0]], ensure_ascii=False, separators=(",", ":"))
    if len(token.encode("utf-8")) > MAX_TOKEN_BYTES:
        _reject("A state token exceeds the 8192-byte limit. Prepare shorter state labels.")
    return token


def category_token(value):
    """Mint a typed token without passing numeric states through JSON numbers."""
    key = _key(value)
    if key is None:
        _reject("The positive state must be a valid observed scalar category.")
    return _token(key)


def _states(counts):
    keys = sorted({key for pair in counts for key in pair}, key=_sort_key)
    if len(keys) != 2:
        _reject("The complete matched pairs must contain exactly two observed states in their combined before/after values; either occasion may be constant.")
    labels = _labels(keys)
    levels = [{"token": _token(key), "label": label, "type": key[0]}
              for key, label in zip(keys, labels)]
    return keys, levels


def _positive(request, levels):
    token = getattr(request, "positive_category", "")
    if not isinstance(token, str) or len(token.encode("utf-8")) > MAX_TOKEN_BYTES:
        _reject("Select an actual positive state token within the 8192-byte limit.")
    if not token:
        _reject("Select the positive state from the current matched-pair category levels.")
    for index, level in enumerate(levels):
        if token == level["token"]:
            return index
    _reject("The positive state token is not among the current complete matched-pair levels. Select it again.")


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
    source = f"({source_sql}) AS matched_input"
    union = set()
    # Separate native-value queries avoid SQL UNION coercing HUGEINT to DOUBLE.
    for name in features:
        levels = connection.execute(
            f"SELECT {e.ident(name)} FROM {source} WHERE {where} GROUP BY {e.ident(name)} LIMIT 3"
        ).fetchall()
        union.update(_key(row[0]) for row in levels)
        if len(union) > 2:
            _reject("The complete matched pairs must contain exactly two observed states with the same coding.")
    source_rows = int(connection.execute(f"SELECT count(*) FROM {source}").fetchone()[0])
    grouped = connection.execute(
        f"SELECT {e.ident(features[0])},{e.ident(features[1])},count(*) FROM {source} "
        f"WHERE {where} GROUP BY {e.ident(features[0])},{e.ident(features[1])}"
    ).fetchall()
    counts = {}
    for before, after, count in grouped:
        pair = (_key(before), _key(after))
        if None not in pair:
            counts[pair] = counts.get(pair, 0) + int(count)
    return counts, source_rows


def _collect_frame(frame, request):
    validate_roles(request, {name: str(frame[name].dtype) for name in frame.columns})
    counts, union = {}, set()
    for before, after in frame[list(request.features)].itertuples(index=False, name=None):
        pair = (_key(before), _key(after))
        if None in pair:
            continue
        union.update(pair)
        if len(union) > 2:
            _reject("The complete matched pairs must contain exactly two observed states with the same coding.")
        counts[pair] = counts.get(pair, 0) + 1
    return counts, len(frame)


def _evaluate(counts, source_rows, request):
    keys, levels = _states(counts)
    positive_index = _positive(request, levels)
    positive, negative = keys[positive_index], keys[1 - positive_index]
    states = [negative, positive]
    labels = [levels[1 - positive_index]["label"], levels[positive_index]["label"]]
    a, b, c, d = (counts.get(pair, 0) for pair in
                  [(negative, negative), (negative, positive), (positive, negative), (positive, positive)])
    n, discordant = a + b + c + d, b + c
    p = float(binomtest(b, discordant, p=.5, alternative="two-sided").pvalue) if discordant else 1.
    values = {
        "test": "McNemar exact binomial (two-sided)", "N": n,
        "rows_excluded": source_rows - n, "a": a, "b": b, "c": c, "d": d,
        "discordant_pairs": discordant,
        "before_positive_rate": (c + d) / n, "after_positive_rate": (b + d) / n,
        "proportion_difference": (b - c) / n, "p_value": p,
    }
    notes = [
        PAIRING_NOTE,
        "The effect is after minus before positive proportion: (b-c)/N. b is negative-to-positive and c is positive-to-negative.",
        "The two-sided exact p-value conditions on discordant matched pairs. No continuity correction or confidence interval is applied.",
        "Missing/nonfinite matched pairs are excluded. Blank strings remain states. State codes are not automatically mapped.",
    ]
    if discordant == 0:
        notes.insert(0, "No discordant pairs were observed; p=1 does not establish equivalence or absence of a practically relevant change.")
    matrix = [[a, b], [c, d]]
    return {
        "method": "mcnemar", "parameters": request.model_dump(),
        "source_rows": int(source_rows), "used_rows": n, "dropped_rows": int(source_rows - n),
        "sampled": False,
        "automatic_selection": Selection("full", int(source_rows), n, n, None).receipt(),
        "metrics": [{"label": "p-value (exact two-sided)", "value": p},
                    {"label": "After − before positive proportion", "value": values["proportion_difference"]},
                    {"label": "Discordant matched pairs", "value": discordant}],
        "tables": [
            {"title": "Metrics", "columns": list(values), "rows": [values]},
            {"title": "Transition counts", "columns": ["before", "after", "count"],
             "rows": [{"before": labels[i], "after": labels[j], "count": matrix[i][j]}
                      for i in range(2) for j in range(2)]},
        ],
        "category_levels": levels, "notes": notes, "warnings": [],
        "plot": {"kind": "heatmap", "x_labels": labels, "y_labels": labels,
                 "x_name": request.features[1], "y_name": request.features[0],
                 "value_min": 0, "value_max": max(a, b, c, d), "value_format": "count",
                 "data": [[j, i, matrix[i][j]] for i in range(2) for j in range(2)]},
    }


def run_sql(connection, source_sql, request, profile):
    return _evaluate(*_collect_sql(connection, source_sql, request, profile), request)


def run_frame(frame, request):
    return _evaluate(*_collect_frame(frame, request), request)


def preflight(connection, source_sql, request, profile):
    """Discover actual states even when positive selection is unset or stale."""
    levels, used = [], None
    try:
        counts, source_rows = _collect_sql(connection, source_sql, request, profile)
        _, levels = _states(counts)
        used = sum(counts.values())
        _positive(request, levels)
        return {"valid": True, "errors": [], "warnings": [PAIRING_NOTE],
                "valid_rows": used, "category_levels": levels}
    except HTTPException as exc:
        return {"valid": False, "errors": [str(exc.detail)], "warnings": [],
                "valid_rows": used, "category_levels": levels}
