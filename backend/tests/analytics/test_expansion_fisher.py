"""Fisher's exact conditional effect, coherent sampling and bounded worker."""
import json
import os
from pathlib import Path
import sys
import time
from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import fisher


def spec(**updates):
    return AnalysisConfig(method="fisher_exact", features=["a", "b"], **updates)


def frame(counts=((6, 2), (1, 4))):
    return pd.DataFrame([(str(i), str(j)) for i, row in enumerate(counts)
                         for j, n in enumerate(row) for _ in range(n)], columns=["a", "b"])


def sql(data, request):
    with duckdb.connect() as connection:
        connection.register("fisher_input", data)
        profile = {"rows": len(data), "columns": [{"name": row[0], "dtype": row[1]}
                   for row in connection.execute("DESCRIBE fisher_input").fetchall()]}
        return fisher.run_sql(connection, "SELECT * FROM fisher_input", request, profile)


@pytest.mark.parametrize("runner", [fisher.run_frame, sql])
def test_exact_reference_conditional_estimate_and_matching_interval(runner):
    result = runner(frame(), spec())
    inference = result["inference"]
    assert inference["p_value"] == pytest.approx(.10256410256410256, abs=1e-12)
    assert inference["conditional_odds_ratio"] == pytest.approx(9.469328919603823, rel=1e-8)
    assert inference["ci_lower"] == pytest.approx(.5364820878239613, rel=1e-8)
    assert inference["ci_upper"] == pytest.approx(686.4840313168094, rel=1e-8)
    assert inference["confidence_level"] == .95
    assert inference["p_status"] == inference["effect_status"] == "finite"
    assert result["used_rows"] == 13
    assert result["plot"]["value_max"] == 6


def test_single_axis_reversal_and_confidence_nesting():
    base = fisher.run_frame(frame(), spec())["inference"]
    inverse = fisher.run_frame(frame(((1, 4), (6, 2))), spec())["inference"]
    assert inverse["p_value"] == pytest.approx(base["p_value"])
    assert inverse["conditional_odds_ratio"] == pytest.approx(1/base["conditional_odds_ratio"], rel=1e-8)
    assert inverse["ci_lower"] == pytest.approx(1/base["ci_upper"], rel=1e-8)
    assert inverse["ci_upper"] == pytest.approx(1/base["ci_lower"], rel=1e-8)
    narrow = fisher.run_frame(frame(), spec(confidence_level=.9))["inference"]
    wide = fisher.run_frame(frame(), spec(confidence_level=.99))["inference"]
    assert narrow["ci_lower"] >= base["ci_lower"] >= wide["ci_lower"]
    assert narrow["ci_upper"] <= base["ci_upper"] <= wide["ci_upper"]
    assert narrow["p_value"] == wide["p_value"] == base["p_value"]
    assert narrow["conditional_odds_ratio"] == wide["conditional_odds_ratio"] == base["conditional_odds_ratio"]


@pytest.mark.parametrize("counts,status", [(((0, 3), (2, 1)), "zero"), (((3, 0), (1, 2)), "infinite")])
def test_zero_cell_boundaries_are_explicit_not_missing(counts, status):
    result = fisher.run_frame(frame(counts), spec())["inference"]
    assert result["odds_ratio_status"] == status
    if status == "zero":
        assert result["conditional_odds_ratio"] == result["ci_lower"] == 0
        assert result["ci_lower_status"] == "zero"
    else:
        assert result["conditional_odds_ratio"] is result["ci_upper"] is None
        assert result["ci_upper_status"] == "unbounded"


def test_preflight_counts_only_budget_and_full_million_counts(monkeypatch):
    def never_solve(*args, **kwargs):
        raise AssertionError("Preflight must not solve")
    with duckdb.connect() as connection:
        source = "SELECT i%2 AS a,(i//2)%2 AS b FROM range(1000000) t(i)"
        profile = {"rows": 1000000, "columns": [{"name": "a", "dtype": "BIGINT"}, {"name": "b", "dtype": "BIGINT"}]}
        with monkeypatch.context() as local:
            local.setattr(fisher, "_solve", never_solve)
            checked = fisher.preflight(connection, source, spec(), profile)
        assert checked["valid"] and checked["valid_rows"] == 1000000
        assert checked["inference_budget"]["support_width"] == 500001
        assert not checked["inference_budget"]["effects_available"]
        assert checked["warnings"]
        result = fisher.run_sql(connection, source, spec(), profile)
    assert result["used_rows"] == 1000000
    assert result["inference"]["p_value"] == 1
    assert result["inference"]["effect_status"] == "unavailable_budget"
    assert result["inference"]["conditional_odds_ratio"] is None


def test_bounded_uniform_count_sampling_cohort_and_rare_level_loss():
    counts = np.array([[250000, 250000], [250000, 250000]], dtype=np.int64)
    selected = fisher._sample_counts(counts, 8000)
    assert selected.sum() == 8000
    assert np.array_equal(selected, fisher._sample_counts(counts, 8000))
    assert all(value > 0 for value in selected.flat)
    rare = np.array([[999998, 1], [1, 0]], dtype=np.int64)
    lost = fisher._sample_counts(rare, 5)
    assert lost.sum() == 5 and (lost.sum(axis=0) == 0).any()
    with duckdb.connect() as connection:
        source = "SELECT CASE WHEN i=999999 THEN 1 ELSE 0 END AS a, CASE WHEN i=999998 THEN 1 ELSE 0 END AS b FROM range(1000000) t(i)"
        profile = {"rows": 1000000, "columns": [{"name": "a", "dtype": "INTEGER"}, {"name": "b", "dtype": "INTEGER"}]}
        result = fisher.run_sql(connection, source, spec(execution_mode="sample", sample_size=5), profile)
    assert result["used_rows"] == 5 and result["sampled"]
    assert result["sample_rows"] == 5
    assert result["inference"]["p_status"] == "unavailable_selected_levels"
    assert sum(row["value"] for row in result["tables"][1]["rows"]) == 5
    receipt = result["automatic_selection"]
    assert receipt["eligible_rows"] == 1000000 and receipt["selected_rows"] == 5
    assert receipt["unselected_eligible_rows"] == 999995
    assert result["inference"]["eligible_rows"] == 1000000
    assert result["inference"]["selected_rows"] == 5
    assert result["inference"]["unselected_eligible_rows"] == 999995


def test_worker_timeout_retains_flushed_p_kills_and_reaps_child(monkeypatch, tmp_path):
    pid_path = tmp_path / "child.pid"
    script = ("import os,time,json;from pathlib import Path;"
              f"Path({str(pid_path)!r}).write_text(str(os.getpid()));"
              "print(json.dumps({'stage':'ready'}),flush=True);"
              "print(json.dumps({'stage':'p','value':.25,'status':'finite'}),flush=True);time.sleep(30)")
    monkeypatch.setattr(fisher, "_worker_command", lambda: [sys.executable, "-c", script])
    monkeypatch.setattr(fisher, "WORKER_TIMEOUT_SECONDS", .2)
    started = time.monotonic()
    result = fisher._solve(np.array([[2, 1], [1, 2]]), .95)
    assert time.monotonic() - started < 3
    assert result["p_value"] == .25 and result["p_status"] == "finite"
    assert result["effect_status"] == "unavailable_timeout"
    pid = int(pid_path.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
    with pytest.raises(ChildProcessError):
        os.waitpid(pid, os.WNOHANG)


def test_slow_worker_startup_does_not_consume_the_calculation_deadline(monkeypatch):
    script = ("import json,time;time.sleep(.6);print(json.dumps({'stage':'ready'}),flush=True);"
              "print(json.dumps({'stage':'p','value':.25,'status':'finite'}),flush=True)")
    monkeypatch.setattr(fisher, "_worker_command", lambda: [sys.executable, "-c", script])
    monkeypatch.setattr(fisher, "WORKER_TIMEOUT_SECONDS", .5)
    result = fisher._solve(np.array([[2, 1], [1, 2]]), .95)
    assert result["p_value"] == .25 and result["p_status"] == "finite"


def test_worker_that_never_starts_is_killed_at_the_startup_deadline(monkeypatch):
    monkeypatch.setattr(fisher, "_worker_command", lambda: [sys.executable, "-c", "import time;time.sleep(30)"])
    monkeypatch.setattr(fisher, "WORKER_STARTUP_TIMEOUT_SECONDS", .2)
    started = time.monotonic()
    result = fisher._solve(np.array([[2, 1], [1, 2]]), .95)
    assert time.monotonic() - started < 3
    assert result["p_value"] is None and result["p_status"] == "unavailable_timeout"
    assert result["effect_status"] == "unavailable_timeout"


def test_worker_malformed_output_is_not_a_statistical_value(monkeypatch):
    monkeypatch.setattr(fisher, "_worker_command", lambda: [sys.executable, "-c", "print('not JSON')"])
    result = fisher._solve(np.array([[2, 1], [1, 2]]), .95)
    assert result["p_value"] is None and result["p_status"] == "unavailable_error"
    assert result["effect_status"] == "unavailable_error"


def test_worker_self_alarm_preserves_p_maps_timeout_and_is_reaped(monkeypatch, tmp_path):
    if not sys.platform.startswith("linux"):
        pytest.skip("Production worker self-alarm targets Linux")
    pid_path = tmp_path / "alarmed-child.pid"
    script = ("import os,signal,json;from pathlib import Path;"
              f"Path({str(pid_path)!r}).write_text(str(os.getpid()));"
              "print(json.dumps({'stage':'p','value':.5,'status':'finite'}),flush=True);"
              "os.kill(os.getpid(),signal.SIGALRM)")
    monkeypatch.setattr(fisher, "_worker_command", lambda: [sys.executable, "-c", script])
    result = fisher._solve(np.array([[2, 1], [1, 2]]), .95)
    assert result["p_value"] == .5 and result["p_status"] == "finite"
    assert result["effect_status"] == "unavailable_timeout"
    pid = int(pid_path.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
    with pytest.raises(ChildProcessError):
        os.waitpid(pid, os.WNOHANG)


def test_typed_precision_complete_pairs_and_frame_sql_parity():
    first, second = Decimal("123456789012345678901234567890.01"), Decimal("123456789012345678901234567890.02")
    data = pd.DataFrame({"a": [first, first, second, second, None],
                         "b": ["", " ", "", " ", " "]})
    direct, database = fisher.run_frame(data, spec()), sql(data, spec())
    assert direct["tables"] == database["tables"]
    assert direct["inference"]["row_levels"] == database["inference"]["row_levels"]
    assert direct["dropped_rows"] == 1
    assert direct["automatic_selection"]["excluded_invalid_rows"] == 1


@pytest.mark.parametrize("updates", [{"execution_mode": "latest"}, {"persist_model": True},
                                    {"execution_mode": "sample", "sample_size": 8001}])
def test_invalid_execution_settings(updates):
    with pytest.raises(HTTPException):
        fisher.run_frame(frame(), spec(**updates))


@pytest.mark.parametrize("data", [frame(((1, 1),)), frame(((1, 1, 1), (1, 1, 1))),
                                  pd.DataFrame({"a": [], "b": []})])
def test_invalid_full_population_levels(data):
    with pytest.raises(HTTPException):
        fisher.run_frame(data, spec())


def test_all_sample_statistics_use_one_same_selected_table():
    from scipy.stats import fisher_exact
    data = frame(((48, 16), (8, 32)))
    request = spec(execution_mode="sample", sample_size=20, confidence_level=.9)
    direct, database = fisher.run_frame(data, request), sql(data, request)
    assert direct["tables"] == database["tables"]
    observed = np.array([row["value"] for row in direct["tables"][1]["rows"]]).reshape(2, 2)
    assert direct["used_rows"] == observed.sum() == 20
    assert direct["inference"]["p_value"] == pytest.approx(fisher_exact(observed).pvalue)
    assert direct["inference"]["confidence_level"] == .9
    assert direct["automatic_selection"]["selected_rows"] == direct["sample_rows"] == 20


def test_actual_worker_underflow_remains_explicit():
    result = fisher._solve(np.array([[3200, 800], [800, 3200]]), .95)
    assert result["p_value"] == 0 and result["p_status"] == "underflow"
