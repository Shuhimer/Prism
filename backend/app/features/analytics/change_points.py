"""Bounded offline segmentation with ruptures; never labels points as anomalies."""

import numpy as np
import pandas as pd
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

WINDOW_NOTE = "Latest ordered rows only; older rows outside the analysis window are excluded. Observation steps restart at 1."


class ChangePointSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    algorithm: Literal["pelt", "binseg", "bottomup", "window", "dynp", "kernel"] = (
        "pelt"
    )
    cost: Literal["l2", "l1", "rbf", "normal"] = "l2"
    kernel: Literal["linear", "rbf", "cosine"] = "linear"
    penalty: float = Field(10, gt=0, le=1000000, allow_inf_nan=False)
    n_bkps: int = Field(3, ge=1, le=50)
    min_size: int = Field(10, ge=2, le=10000)
    jump: int = Field(5, ge=1, le=1000)
    width: int = Field(40, ge=4, le=10000)
    standardize: bool = True
    overflow: Literal["latest", "error"] = Field(
        "latest",
        description="Analyze the latest ordered window by default; error requires the complete population to fit the algorithm budget.",
    )
    window_rows: int | None = Field(
        None,
        ge=2,
        le=20000,
        description="Latest ordered rows to analyze; null uses the algorithm budget. Values above the algorithm budget are capped. Ignored in error mode.",
    )


def row_limit(settings):
    return (
        3000
        if settings.algorithm in {"dynp", "kernel"}
        or settings.cost in {"rbf", "normal"}
        else 20000
    )


def window_limit(settings):
    return min(row_limit(settings), settings.window_rows or row_limit(settings))


def input_rows(settings, total):
    return (
        min(total, window_limit(settings)) if settings.overflow == "latest" else total
    )


def ordered_source(connection, source, request, columns, reader=None, limit=None):
    """Validate the population order before selecting a deterministic latest window."""
    from ... import engine as e

    reader = reader or e.rows
    orders = request.order_keys
    if (
        not orders
        or len(set(orders)) != len(orders)
        or any(c not in columns or c in request.features for c in orders)
    ):
        raise HTTPException(
            422, "Select distinct order columns separate from measured columns."
        )
    first = columns[orders[0]]
    if not (first.get("numeric") or e.temporal(first["dtype"])):
        raise HTTPException(422, "The first order column must be numeric or temporal.")
    keys = ",".join(e.ident(c) for c in orders)
    complete = " AND ".join(
        f"{e.ident(c)} IS NOT NULL"
        + (f" AND isfinite({e.ident(c)})" if columns[c].get("numeric") else "")
        for c in orders
    )
    counts = reader(
        connection,
        f"SELECT count(*) AS n,count(*) FILTER(WHERE {complete}) AS present,count(DISTINCT ({keys})) AS unique_n FROM ({source}) AS ordered_population",
    )[0]
    if not counts["n"] == counts["present"] == counts["unique_n"]:
        raise HTTPException(422, "Order values must be unique and nonmissing.")
    if limit is not None or request.change_points.overflow == "latest":
        descending = ",".join(f"{e.ident(c)} DESC" for c in orders)
        source = f"SELECT * FROM ({source}) AS ordered_population ORDER BY {descending} LIMIT {limit or window_limit(request.change_points)}"
    return source


def annotate_window(result, total, request):
    used = result["used_rows"]
    excluded = total - used
    result.update(source_rows=total, dropped_rows=excluded)
    result["analysis_window"] = {
        **result.get("analysis_window", {}),
        "policy": request.change_points.overflow,
        "requested_rows": request.change_points.window_rows,
        "effective_limit": (
            window_limit(request.change_points)
            if request.change_points.overflow == "latest"
            else row_limit(request.change_points)
        ),
        "population_rows": total,
        "selected_rows": used,
        "excluded_older_rows": excluded,
        "order_columns": request.order_keys,
        "observation_offset": excluded,
    }
    if request.change_points.overflow == "latest":
        result["notes"].insert(
            0,
            WINDOW_NOTE,
        )
    return result


def validate(request, n, dimensions):
    s = request.change_points
    errors = []
    if request.execution_mode != "exact":
        errors.append(
            "Change-point detection requires complete ordered data; random sampling is disabled."
        )
    if request.persist_model:
        errors.append(
            "Change-point segmentation does not create a predictive model. Save the analysis result to a dashboard instead."
        )
    if not 1 <= dimensions <= 10:
        errors.append("Select between 1 and 10 measured columns.")
    if n > row_limit(s):
        errors.append(
            f"This change-point configuration supports at most {row_limit(s)} rows. Prepare a contiguous time window or aggregate first."
        )
    if n < 2 * s.min_size:
        errors.append("At least two minimum-length segments are required.")
    if s.algorithm != "pelt" and n < (s.n_bkps + 1) * max(
        s.min_size, s.jump if s.algorithm in {"bottomup", "window"} else s.min_size
    ):
        errors.append(
            "Too many change points for the minimum segment length and available rows."
        )
    if s.algorithm == "window" and (s.width < 2 * s.min_size or s.width >= n):
        errors.append(
            "Window width must be at least twice the minimum segment length and smaller than the row count."
        )
    if s.algorithm != "pelt":
        from ruptures.utils import sanity_check

        if not sanity_check(
            n_samples=n,
            n_bkps=s.n_bkps,
            jump=1 if s.algorithm == "kernel" else s.jump,
            min_size=s.min_size,
        ):
            errors.append(
                "No feasible change-point grid. Reduce change points, jump or minimum segment size."
            )
    if errors:
        raise HTTPException(422, " ".join(errors))


def run(frame, request, features, result):
    import ruptures as rpt
    from ruptures.exceptions import BadSegmentationParameters

    orders = request.order_keys
    s = request.change_points
    population_rows = len(frame)
    validate(request, input_rows(s, population_rows), len(features))
    if (
        not orders
        or len(set(orders)) != len(orders)
        or any(c not in frame or c in features for c in orders)
    ):
        raise HTTPException(
            422, "Select distinct order columns separate from measured columns."
        )
    if not (
        pd.api.types.is_numeric_dtype(frame[orders[0]])
        or pd.api.types.is_datetime64_any_dtype(frame[orders[0]])
    ):
        raise HTTPException(422, "The first order column must be numeric or temporal.")
    # Check population keys before cutting: ties across the cutoff must never pick arbitrary rows.
    order_data = frame[orders]
    if order_data.isna().any().any() or order_data.duplicated().any():
        raise HTTPException(
            422,
            "Combined order values must be unique and complete; prepare missing observations first.",
        )
    for c in orders:
        if pd.api.types.is_numeric_dtype(frame[c]) and not np.isfinite(frame[c]).all():
            raise HTTPException(
                422,
                "Change-point detection requires finite observations and order values.",
            )
    frame = frame.sort_values(orders, kind="stable")
    if s.overflow == "latest":
        frame = frame.tail(window_limit(s))
    data = frame[orders + features].copy()
    if data.isna().any().any() or data.duplicated(orders).any():
        raise HTTPException(
            422,
            "Combined order values must be unique and complete; prepare missing observations first.",
        )
    for c in orders + features:
        if pd.api.types.is_numeric_dtype(data[c]) and not np.isfinite(data[c]).all():
            raise HTTPException(
                422,
                "Change-point detection requires finite observations and order values.",
            )
    data = data.sort_values(orders, kind="stable")
    raw = data[features].to_numpy(dtype=float)
    if not np.any(np.std(raw, axis=0) > 0):
        raise HTTPException(422, "Measured columns have no variation.")
    signal = (
        (raw - raw.mean(axis=0)) / np.where(raw.std(axis=0) > 0, raw.std(axis=0), 1)
        if s.standardize
        else raw
    )
    if (
        s.algorithm == "kernel"
        and s.kernel == "cosine"
        and np.any(np.linalg.norm(signal, axis=1) == 0)
    ):
        raise HTTPException(
            422,
            "Cosine kernel cannot use zero-length observations. Choose a different kernel.",
        )
    common = dict(model=s.cost, min_size=s.min_size, jump=s.jump)
    constructors = {
        "pelt": rpt.Pelt,
        "binseg": rpt.Binseg,
        "bottomup": rpt.BottomUp,
        "dynp": rpt.Dynp,
    }
    detector = (
        rpt.KernelCPD(kernel=s.kernel, min_size=s.min_size)
        if s.algorithm == "kernel"
        else (
            rpt.Window(width=s.width, **common)
            if s.algorithm == "window"
            else constructors[s.algorithm](**common)
        )
    )
    try:
        ends = (
            detector.fit(np.ascontiguousarray(signal)).predict(pen=s.penalty)
            if s.algorithm == "pelt"
            else detector.fit(np.ascontiguousarray(signal)).predict(n_bkps=s.n_bkps)
        )
    except (BadSegmentationParameters, ValueError, np.linalg.LinAlgError) as exc:
        raise HTTPException(
            422,
            "No feasible segmentation for these settings. Reduce change points, jump or minimum segment length; or change the cost.",
        ) from exc
    boundaries = ends[:-1]
    n = len(data)
    if len(boundaries) > 500:
        raise HTTPException(
            422,
            "More than 500 changes detected. Increase penalty or minimum segment rows.",
        )

    def key(i):
        return " | ".join(str(data[c].iloc[i]) for c in orders)

    changes = [
        {
            "last_before_step": int(b),
            "first_after_step": int(b + 1),
            "last_before_key": key(b - 1),
            "first_after_key": key(b),
        }
        for b in boundaries
    ]
    segments = []
    start = 0
    for segment, end in enumerate(ends, 1):
        for j, column in enumerate(features):
            segments.append(
                {
                    "segment": segment,
                    "column": column,
                    "start_step": start + 1,
                    "end_step": int(end),
                    "rows": int(end - start),
                    "mean": float(raw[start:end, j].mean()),
                    "std": float(raw[start:end, j].std()),
                }
            )
        start = end
    points = sorted(
        set(np.linspace(0, n - 1, min(2000, n), dtype=int))
        | {i for b in boundaries for i in (b - 1, b)}
    )
    result.update(
        used_rows=n,
        dropped_rows=0,
        metrics=[
            {"label": "Detected change points", "value": len(boundaries)},
            {"label": "Segments", "value": len(ends)},
        ],
        tables=[
            {
                "title": "Change-point boundaries",
                "columns": [
                    "last_before_step",
                    "first_after_step",
                    "last_before_key",
                    "first_after_key",
                ],
                "rows": changes,
            },
            {
                "title": "Segment summaries",
                "columns": [
                    "segment",
                    "column",
                    "start_step",
                    "end_step",
                    "rows",
                    "mean",
                    "std",
                ],
                "rows": segments,
            },
        ],
        plot={
            "kind": "line",
            "x_axis_type": "value",
            "x_label": "Observation step",
            "y_label": features[0],
            "change_points": [float(b + 0.5) for b in boundaries],
            "data": [
                {"x": int(i + 1), "label": str(i + 1), "value": float(raw[i, 0])}
                for i in points
            ],
        },
        segmentation={
            "algorithm": s.algorithm,
            "cost": s.kernel if s.algorithm == "kernel" else s.cost,
            "breakpoints": [int(b) for b in boundaries],
            "order_columns": orders,
            "features": features,
            "standardized": s.standardize,
            "terminal_boundary_excluded": True,
        },
    )
    result["notes"] = [
        "Offline change-point segmentation; not point anomaly detection, a significance test or an online alarm.",
        "All selected measures are analyzed jointly. The plot shows the first measure; segment tables include every measure.",
        "Positions use ascending composite order and observation steps. Boundaries lie between the last-before and first-after rows.",
        "Within the analyzed ordered window, no rows were randomly sampled or removed for missing values. Older rows outside the window are excluded explicitly.",
        (
            "KernelCPD uses all candidate positions; jump does not apply."
            if s.algorithm == "kernel"
            else f"Candidate grid spacing: {s.jump}."
        ),
        "Detection uses every row. The plot displays at most 3,000 observations, retaining both sides of each detected boundary.",
        "Reported segments are descriptive and not evidence of causality.",
    ]
    if s.algorithm != "pelt" and len(boundaries) != s.n_bkps:
        result["notes"].append(
            f"Requested {s.n_bkps} change points; {len(boundaries)} were feasible for this signal and configuration."
        )
    result["analysis_window"] = {
        "first_order_key": key(0),
        "last_order_key": key(n - 1),
    }
    return annotate_window(result, population_rows, request)
