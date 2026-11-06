"""Real ruptures regressions: algorithms, order integrity and execution budgets."""

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage, sql_analysis
from app.analysis import AnalysisConfig, run
from app.features.analytics.change_points import row_limit
from app.features.analytics.preflight import check


@pytest.fixture
def signal():
    rng = np.random.default_rng(28)
    n = 240
    return pd.DataFrame(
        {
            "time": np.arange(n) // 4,
            "sequence": np.arange(n) % 4,
            "reading": np.repeat([0, 7, -4], 80) + rng.normal(0, 0.1, n),
            "other": rng.normal(0, 0.1, n),
        }
    )


def spec(**settings):
    return AnalysisConfig(
        method="ruptures",
        features=["reading", "other"],
        order_columns=["time", "sequence"],
        change_points={"n_bkps": 2, **settings},
    )


@pytest.mark.parametrize(
    "algorithm", ["pelt", "binseg", "bottomup", "window", "dynp", "kernel"]
)
def test_six_algorithms_find_shifts_with_composite_order(signal, algorithm):
    result = run(signal.sample(frac=1, random_state=2), spec(algorithm=algorithm))
    boundaries = result["segmentation"]["breakpoints"]
    assert len(boundaries) == 2
    assert np.allclose(boundaries, [80, 160], atol=5)
    assert 240 not in boundaries
    assert result["plot"]["change_points"] == [b + 0.5 for b in boundaries]
    assert result["used_rows"] == 240 and result["dropped_rows"] == 0
    summaries = result["tables"][1]["rows"]
    assert len(summaries) == 6
    assert sum(r["rows"] for r in summaries if r["column"] == "reading") == 240
    # First-after key really points at the row after the library's exclusive end.
    first = result["tables"][0]["rows"][0]
    assert first["first_after_step"] == boundaries[0] + 1
    assert first["first_after_key"] == f"{boundaries[0]//4} | {boundaries[0]%4}"


@pytest.mark.parametrize("cost", ["l2", "l1", "rbf", "normal"])
def test_costs_run_on_real_multivariate_signal(signal, cost):
    result = run(signal, spec(algorithm="binseg", cost=cost))
    assert len(result["segmentation"]["breakpoints"]) == 2


@pytest.mark.parametrize("kernel", ["linear", "rbf", "cosine"])
def test_kernels_run(signal, kernel):
    assert run(signal, spec(algorithm="kernel", kernel=kernel))["used_rows"] == 240


def test_change_in_second_measure_is_used_jointly(signal):
    request = spec(algorithm="binseg")
    request.features = ["other", "reading"]
    result = run(signal, request)
    assert result["segmentation"]["breakpoints"] == [80, 160]
    assert result["plot"]["y_label"] == "other"
    assert {r["column"] for r in result["tables"][1]["rows"]} == {"other", "reading"}


@pytest.mark.parametrize("engine", ["polars", "duckdb"])
def test_preflight_and_sql_and_agent_contract(signal, tmp_path, monkeypatch, engine):
    from app.agent import AnalysisTool, validate_columns
    from app.features.analytics.catalog import catalog as analysis_catalog

    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    source = storage.save("segment shifts", signal.sample(frac=1, random_state=9))
    request = spec()
    assert check(source["id"], request)["valid"]
    result = sql_analysis.run(source["id"], request)
    assert result["segmentation"]["breakpoints"] == [80, 160]
    args = AnalysisTool(dataset_id=source["id"], config=request)
    # Agent validation shares the exact typed configuration and role validation.
    validate_columns(args.dataset_id, args.config.features + args.config.order_keys)
    assert "ruptures" in [
        m for c in analysis_catalog()["categories"] for m in c["methods"]
    ]


@pytest.mark.parametrize(
    "problem", ["missing", "infinite", "duplicate", "missing_order", "constant"]
)
def test_bad_observations_rejected_in_preflight_and_execution(
    signal, tmp_path, monkeypatch, problem
):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    if problem == "missing":
        signal.loc[5, "reading"] = np.nan
    if problem == "infinite":
        signal.loc[5, "other"] = np.inf
    if problem == "duplicate":
        signal.loc[5, ["time", "sequence"]] = signal.loc[4, ["time", "sequence"]]
    if problem == "missing_order":
        signal.loc[5, "sequence"] = np.nan
    if problem == "constant":
        signal[["reading", "other"]] = 1.0
    source = storage.save(problem, signal)
    assert not check(source["id"], spec())["valid"]
    with pytest.raises(HTTPException) as error:
        run(signal, spec())
    assert error.value.status_code == 422


@pytest.mark.parametrize(
    "patch",
    [
        dict(execution_mode="sample"),
        dict(persist_model=True),
        dict(order_columns=[]),
        dict(order_columns=["reading"]),
        dict(features=["reading"] * 11),
    ],
)
def test_invalid_roles_and_modes(signal, patch):
    request = spec().model_copy(update=patch)
    if patch.get("features"):  # Use genuinely distinct measures, not repeated inputs.
        for i in range(11):
            signal[f"m{i}"] = signal.reading
        request.features = [f"m{i}" for i in range(11)]
    with pytest.raises(HTTPException):
        run(signal, request)


@pytest.mark.parametrize(
    "settings",
    [
        dict(min_size=200),
        dict(algorithm="window", width=4),
        dict(algorithm="window", width=500),
        dict(algorithm="dynp", n_bkps=50),
        dict(algorithm="binseg", jump=1000),
    ],
)
def test_infeasible_parameters_fail_before_fit(signal, settings):
    with pytest.raises(HTTPException):
        run(signal, spec(**settings))


def test_no_change_retains_one_segment_and_empty_boundary_table(signal):
    result = run(signal, spec(penalty=1e6))
    assert result["segmentation"]["breakpoints"] == []
    assert result["tables"][0]["rows"] == [] and result["tables"][0]["columns"]
    assert {r["segment"] for r in result["tables"][1]["rows"]} == {1}


@pytest.mark.parametrize(
    "algorithm,cost,limit",
    [
        ("pelt", "l2", 20000),
        ("pelt", "rbf", 3000),
        ("dynp", "l2", 3000),
        ("kernel", "l2", 3000),
    ],
)
def test_limit_rejected_before_detector_fit(monkeypatch, algorithm, cost, limit):
    import ruptures

    request = spec(algorithm=algorithm, cost=cost, overflow="error")
    assert row_limit(request.change_points) == limit

    def forbidden(*args, **kwargs):
        raise AssertionError("Must not fit over budget")

    monkeypatch.setattr(ruptures.Pelt, "fit", forbidden)
    monkeypatch.setattr(ruptures.Dynp, "fit", forbidden)
    monkeypatch.setattr(ruptures.KernelCPD, "fit", forbidden)
    frame = pd.DataFrame(
        {
            "time": np.arange(limit + 1),
            "sequence": 0,
            "reading": np.arange(limit + 1),
            "other": 1,
        }
    )
    with pytest.raises(HTTPException):
        run(frame, request)


def test_cosine_zero_vector_has_actionable_error(signal):
    signal.loc[0, ["reading", "other"]] = 0
    with pytest.raises(HTTPException) as error:
        run(signal, spec(algorithm="kernel", kernel="cosine", standardize=False))
    assert "zero-length" in error.value.detail


def test_preflight_budget_does_not_scan_rows(signal, tmp_path, monkeypatch):
    from app.features.analytics import preflight

    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    source = storage.save("budget", signal)
    real_get = storage.get
    monkeypatch.setattr(
        storage, "get", lambda identifier: {**real_get(identifier), "rows": 20001}
    )

    def no_scan(*args, **kwargs):
        raise AssertionError("Over-budget preflight must not scan data")

    monkeypatch.setattr(preflight, "scan", no_scan)
    result = check(source["id"], spec(overflow="error"))
    assert not result["valid"] and any("20000" in e for e in result["errors"])


def test_agent_receives_aggregates_without_boundary_keys(signal, monkeypatch):
    from types import SimpleNamespace
    from app import agent

    result = run(signal, spec())
    result["tables"][0]["rows"][0]["first_after_key"] = "private-order-key"
    result["analysis_window"]["first_order_key"] = "private-order-key"
    monkeypatch.setattr(
        agent.jobs,
        "get",
        lambda identifier: {
            "id": identifier,
            "kind": "analysis",
            "status": "succeeded",
            "result": {"analysis": result},
        },
    )
    summary = agent.analysis_result(SimpleNamespace(job_id="run"))
    assert summary["segmentation"]["breakpoints"] == [80, 160]
    assert [table["title"] for table in summary["tables"]] == ["Segment summaries"]
    assert "private-order-key" not in str(summary)
    assert len(summary["available_views"]["tables"]) == 2


def test_agent_submits_typed_change_point_job(signal, tmp_path, monkeypatch):
    from app import agent

    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    monkeypatch.setattr(agent, "enabled", lambda: False)
    source = storage.save("agent shifts", signal)
    captured = {}

    def execute(kind, fn, identifier, request, filters):
        captured["result"] = fn(identifier, request, filters)
        return {"id": "actual-change-points", "kind": kind, "status": "succeeded"}

    monkeypatch.setattr(agent.jobs, "submit", execute)
    job = agent.submit_analysis(
        agent.AnalysisTool(dataset_id=source["id"], config=spec(algorithm="binseg"))
    )
    assert job["analysis_category"] == "temporal"
    assert captured["result"]["segmentation"]["breakpoints"] == [80, 160]
    assert captured["result"]["provenance"]["versions"]["ruptures"]


def test_recommendations_exclude_incomplete_measures_and_order_keys(
    signal, tmp_path, monkeypatch
):
    from app.features.analytics.feature_candidates import recommend

    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    signal.loc[3, "other"] = np.nan
    source = storage.save("incomplete candidates", signal)
    result = recommend(source["id"], spec(overflow="error"))
    assert result["selected"] == ["reading"]
    excluded = next(c for c in result["candidates"] if c["column"] == "other")
    assert "complete_ordered_values_required" in excluded["reasons"]


def test_sql_budget_rejects_before_dataframe_analysis(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    frame = pd.DataFrame(
        {
            "time": np.arange(20001),
            "sequence": 0,
            "reading": np.arange(20001),
            "other": 1,
        }
    )
    source = storage.save("over SQL budget", frame)

    def forbidden(*args, **kwargs):
        raise AssertionError("Must reject before dataframe analysis")

    monkeypatch.setattr(sql_analysis, "run_frame", forbidden)
    with pytest.raises(HTTPException) as error:
        sql_analysis.run(source["id"], spec(overflow="error"))
    assert "20000" in error.value.detail


def test_only_display_is_reduced_and_both_boundary_neighbors_are_retained():
    rng = np.random.default_rng(42)
    n = 5001
    frame = pd.DataFrame(
        {
            "time": np.arange(n),
            "sequence": 0,
            "reading": (np.arange(n) >= 2500) * 8 + rng.normal(0, 0.05, n),
            "other": 1,
        }
    )
    result = run(frame, spec(algorithm="binseg", n_bkps=1))
    assert result["used_rows"] == n and result["dropped_rows"] == 0
    assert result["segmentation"]["breakpoints"] == [2500]
    assert len(result["plot"]["data"]) <= 3000
    assert {2500, 2501} <= {row["x"] for row in result["plot"]["data"]}
    assert (
        sum(
            row["rows"]
            for row in result["tables"][1]["rows"]
            if row["column"] == "reading"
        )
        == n
    )


@pytest.mark.parametrize("engine", ["polars", "duckdb"])
def test_latest_window_matches_explicit_tail_with_old_missing_values(
    tmp_path, monkeypatch, engine
):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "latest.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    rng = np.random.default_rng(7)
    n = 20100
    i = np.arange(n)
    frame = pd.DataFrame(
        {
            "time": i // 4,
            "sequence": i % 4,
            "reading": (i >= 20070) * 6 + rng.normal(0, 0.05, n),
            "other": rng.normal(size=n),
        }
    )
    frame.loc[:99, "reading"] = (
        np.nan
    )  # Earlier missing observations do not invalidate the latest complete window.
    request = spec(algorithm="binseg", n_bkps=1, window_rows=60)
    direct = run(frame.sample(frac=1, random_state=7), request)
    expected = run(frame.tail(60), request)
    assert (
        direct["segmentation"]["breakpoints"]
        == expected["segmentation"]["breakpoints"]
        == [30]
    )
    assert (
        direct["source_rows"] == 20100
        and direct["used_rows"] == 60
        and direct["dropped_rows"] == 20040
    )
    assert direct["analysis_window"]["first_order_key"] == "5010 | 0"
    assert direct["analysis_window"]["last_order_key"] == "5024 | 3"
    assert direct["analysis_window"]["observation_offset"] == 20040
    source = storage.save("latest window", frame.sample(frac=1, random_state=9))
    checked = check(source["id"], request)
    assert checked["valid"] and checked["valid_rows"] == 60, checked
    assert any("most recent ordered rows" in warning for warning in checked["warnings"])
    result = sql_analysis.run(source["id"], request)
    assert result["segmentation"] == direct["segmentation"]
    assert result["analysis_window"] == direct["analysis_window"]
    assert result["plot"] == expected["plot"]
    assert result["source_rows"] == 20100 and result["used_rows"] == 60
    assert result["execution_scope"]["excluded_rows"] == 20040


@pytest.mark.parametrize(
    "settings,expected",
    [
        ({}, 20000),
        ({"cost": "rbf"}, 3000),
        ({"algorithm": "kernel"}, 3000),
        ({"window_rows": 200}, 200),
        ({"cost": "normal", "window_rows": 20000}, 3000),
    ],
)
def test_default_latest_and_user_window_respect_algorithm_budget(settings, expected):
    from app.features.analytics.change_points import input_rows, window_limit

    config = spec(**settings).change_points
    assert config.overflow == "latest"
    assert window_limit(config) == expected
    assert input_rows(config, 100000001) == expected
    assert input_rows(config, 50) == min(50, expected)


@pytest.mark.parametrize(
    "bad", ["missing_recent", "duplicate_cutoff", "missing_old_order"]
)
def test_latest_window_never_hides_invalid_selected_rows_or_ambiguous_order(
    signal, tmp_path, monkeypatch, bad
):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "latest.sqlite")
    request = spec(window_rows=60)
    if bad == "missing_recent":
        signal.loc[239, "reading"] = np.nan
    if bad == "duplicate_cutoff":
        signal.loc[179, ["time", "sequence"]] = signal.loc[180, ["time", "sequence"]]
    if bad == "missing_old_order":
        signal.loc[0, "sequence"] = np.nan
    source = storage.save("invalid window", signal)
    assert not check(source["id"], request)["valid"]
    with pytest.raises(HTTPException):
        run(signal, request)
    with pytest.raises(HTTPException):
        sql_analysis.run(source["id"], request)
