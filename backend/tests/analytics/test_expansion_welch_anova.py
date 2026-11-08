"""Welch full sufficient-statistic inference remains stable across units/scales."""
import math
from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import welch_anova


def request(**updates):
    # Module-level scientific tests precede the authorized central enum bridge.
    return AnalysisConfig.model_construct(method="welch_anova", features=["value"], group="group",
                                          execution_mode=updates.pop("execution_mode", "exact"), **updates)


def frame(groups=None, labels=None):
    groups = groups or [[1., 2., 3., 4.], [1., 4., 7., 10., 13.], [3., 4., 4., 5., 5., 6.]]
    labels = labels if labels is not None else list(range(len(groups)))
    return pd.DataFrame([(label, value) for label, values in zip(labels, groups) for value in values],
                        columns=["group", "value"])


def sql(data, spec):
    with duckdb.connect() as connection:
        connection.register("welch_input", data)
        profile = {"rows": len(data), "columns": [{"name": row[0], "dtype": row[1]}
                   for row in connection.execute("DESCRIBE welch_input").fetchall()]}
        return welch_anova.run_sql(connection, "SELECT * FROM welch_input", spec, profile)


@pytest.mark.parametrize("runner", [welch_anova.run_frame, sql])
def test_three_group_reference_and_full_descriptives(runner):
    result = runner(frame(), request())
    receipt = result["welch_test"]
    assert receipt["test_status"] == "computed"
    assert receipt["statistic"] == pytest.approx(3.961113648764343, abs=1e-12)
    assert receipt["df1"] == 2 and receipt["df2"] == pytest.approx(6.316418003873311)
    assert receipt["p_value"] == pytest.approx(.0767642732851859, abs=1e-12)
    assert result["used_rows"] == receipt["eligible_rows"] == receipt["test_rows"] == 15
    assert [row["n"] for row in receipt["groups"]] == [4, 5, 6]
    assert result["plot"] is None
    assert any(row["label"] == "p-value" for row in result["metrics"])


def test_two_group_welch_t_identity_and_units_group_permutation():
    groups = [[1., 2., 3., 4.], [1., 4., 7., 10., 13.]]
    result = welch_anova.run_frame(frame(groups), request())["welch_test"]
    expected = stats.ttest_ind(*groups, equal_var=False)
    assert result["statistic"] == pytest.approx(expected.statistic ** 2, abs=1e-12)
    assert result["df2"] == pytest.approx(expected.df, abs=1e-12)
    assert result["p_value"] == pytest.approx(expected.pvalue, abs=1e-12)
    for changed in [frame(groups[::-1]), frame(groups).assign(value=lambda data: -8*data.value+1e12)]:
        actual = welch_anova.run_frame(changed, request())["welch_test"]
        for key in ["statistic", "df1", "df2", "p_value"]:
            assert actual[key] == pytest.approx(result[key], rel=1e-11, abs=1e-12)


@pytest.mark.parametrize("groups,status", [
    ([[1.], [2., 3.]], "unavailable_group_size"),
    ([[None, np.nan], [2., 3.]], "unavailable_group_size"),
    ([[1., 1., 1.], [1., 2., 3.]], "unavailable_zero_variance"),
])
@pytest.mark.parametrize("runner", [welch_anova.run_frame, sql])
def test_unavailable_keeps_all_group_evidence_and_null_p(groups, status, runner):
    result = runner(frame(groups), request())
    receipt = result["welch_test"]
    assert receipt["test_status"] == status and receipt["p_status"] == status
    assert receipt["statistic"] is receipt["p_value"] is receipt["test_rows"] is None
    assert len(receipt["groups"]) == 2 and receipt["invalid_groups"]
    assert sum(row["source_rows"] for row in receipt["groups"]) == len(frame(groups))
    assert sum(row["n"] for row in receipt["groups"]) == result["used_rows"]


@pytest.mark.parametrize("runner", [welch_anova.run_frame, sql])
def test_large_offset_uses_exact_observed_float_residuals(runner):
    # Stored observations have exact means 1e16+1 and 1e16+5. Raw floating
    # variance around a rounded mean would incorrectly double their variance.
    result = runner(frame([[1e16, 1e16+2], [1e16+4, 1e16+6]]), request())["welch_test"]
    assert result["statistic"] == pytest.approx(8)
    assert result["df2"] == pytest.approx(2)
    assert result["p_value"] == pytest.approx(.10557280900008413)
    assert [row["variance"] for row in result["groups"]] == [2., 2.]


@pytest.mark.parametrize("runner", [welch_anova.run_frame, sql])
def test_subnormal_variance_is_positive_despite_raw_display_underflow(runner):
    unit = np.nextafter(0., 1.)
    result = runner(frame([[0., unit], [2*unit, 3*unit]]), request())["welch_test"]
    assert result["test_status"] == "computed"
    assert result["statistic"] == pytest.approx(8)
    assert result["p_value"] == pytest.approx(.10557280900008413)
    assert all(row["eligible"] and row["variance_status"] == "underflow" for row in result["groups"])


@pytest.mark.parametrize("runner", [welch_anova.run_frame, sql])
def test_huge_tiny_weights_and_symmetric_mean_fma(runner):
    result = runner(frame([[1e308, 1.1e308], [1e-308, 2e-308]]), request())["welch_test"]
    assert result["test_status"] == "computed"
    assert result["statistic"] == pytest.approx(441, rel=1e-12)
    assert result["p_value"] == pytest.approx(.030292344376736276, rel=1e-12)
    symmetric = runner(frame([[-1.7e308, 1.7e308], [-1.7e306, 1.7e306]]), request())["welch_test"]
    assert symmetric["statistic"] == 0 and symmetric["p_value"] == 1
    assert all(row["mean"] == 0 for row in symmetric["groups"])
    assert all(row["eligible"] and row["variance_status"] == "overflow" for row in symmetric["groups"])


def test_preflight_does_not_calculate_f_tail_and_remains_runnable(monkeypatch):
    with duckdb.connect() as connection:
        connection.register("welch_input", frame([[1.], [2., 2.]]))
        profile = {"columns": [{"name": "value", "dtype": "DOUBLE"}, {"name": "group", "dtype": "BIGINT"}]}
        monkeypatch.setattr(welch_anova.stats.f, "sf", lambda *a, **k: (_ for _ in ()).throw(AssertionError("preflight calculated p")))
        checked = welch_anova.preflight(connection, "SELECT * FROM welch_input", request(), profile)
    assert checked["valid"] and checked["test_status"] == "unavailable_group_size"
    assert len(checked["group_summaries"]) == 2 and checked["warnings"]


def test_million_source_rows_collect_only_twenty_native_summaries():
    with duckdb.connect() as connection:
        source = "SELECT (i%17)::DOUBLE AS value,i%20 AS grp FROM range(1000000) t(i)"
        profile = {"rows": 1000000, "columns": [{"name": "value", "dtype": "DOUBLE"}, {"name": "grp", "dtype": "BIGINT"}]}
        spec = request()
        spec.group = "grp"
        result = welch_anova.run_sql(connection, source, spec, profile)
    assert result["source_rows"] == result["used_rows"] == 1000000
    assert result["welch_test"]["group_count"] == 20
    assert all(row["n"] == 50000 for row in result["welch_test"]["groups"])
    assert not result["sampled"] and result["automatic_selection"]["strategy"] == "full"


def test_native_uhugeint_group_identity():
    high = 2**128 - 1
    with duckdb.connect() as connection:
        source = (f"SELECT (i%3)::DOUBLE AS value, CASE WHEN i<3 THEN '{high-1}'::UHUGEINT "
                  f"ELSE '{high}'::UHUGEINT END AS grp FROM range(6) t(i)")
        profile = {"columns": [{"name": "value", "dtype": "DOUBLE"}, {"name": "grp", "dtype": "UHUGEINT"}]}
        spec = request()
        spec.group = "grp"
        receipt = welch_anova.run_sql(connection, source, spec, profile)["welch_test"]
    assert [row["label"] for row in receipt["groups"]] == [str(high-1), str(high)]
    assert receipt["test_status"] == "computed" and receipt["statistic"] == 0


def test_f_tail_underflow_preserves_numeric_zero_and_status():
    values = np.linspace(0, 1, 1000)
    receipt = welch_anova.run_frame(frame([values.tolist(), (values+100).tolist()]), request())["welch_test"]
    assert receipt["test_status"] == "computed" and math.isfinite(receipt["statistic"])
    assert receipt["p_value"] == 0 and receipt["p_status"] == "underflow"


@pytest.mark.parametrize("updates", [{"execution_mode": "sample"}, {"execution_mode": "latest"}, {"persist_model": True}])
def test_unsupported_scope_or_model_modes(updates):
    with pytest.raises(HTTPException):
        welch_anova.run_frame(frame(), request(**updates))


@pytest.mark.parametrize("engine", ["duckdb", "polars"])
def test_public_batch_partial_group_evidence_and_full_only_scope(tmp_path, monkeypatch, engine):
    from app import analysis, sql_analysis, storage
    from app.features.analytics.preflight import check
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "welch.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    monkeypatch.delenv("DATA_VIZ_MODE", raising=False)
    source = pd.DataFrame({"group": [2]*4+[10]*4+[100]*4,
                           "computed": [1., 2., 3., 4., 1., 4., 7., 10., 2., 3., 4., 5.],
                           "partial": [1., 2., 3., 4., 2., 2., 2., 2., None, None, None, None],
                           "constant": [7.]*12, "unused": [None]*12})
    dataset = storage.save("Welch independent full summaries", source)
    config = AnalysisConfig(method="welch_anova", features=["computed", "partial"], group="group",
                            target="unused", order_column="unused")
    with monkeypatch.context() as context:
        context.setattr(welch_anova.stats.f, "sf", lambda *a, **k: (_ for _ in ()).throw(AssertionError("preflight p")))
        checked = check(dataset["id"], config)
    assert checked["valid"]
    result = sql_analysis.run(dataset["id"], config)
    direct = analysis.run(source, config)
    assert [child["result"]["welch_test"]["test_status"] for child in result["column_results"]] == ["computed", "unavailable_group_size"]
    good, partial = [child["result"] for child in result["column_results"]]
    assert good["welch_test"]["p_value"] == pytest.approx(direct["column_results"][0]["result"]["welch_test"]["p_value"], abs=1e-12)
    assert partial["used_rows"] == 8 and partial["welch_test"]["test_rows"] is None
    assert [row["n"] for row in partial["welch_test"]["groups"]] == [4, 4, 0]
    assert good["multiple_testing"]["family_size"] == partial["multiple_testing"]["family_size"] == 2
    assert result["tables"][0]["rows"][1]["test_status"] == "unavailable_group_size"
    unavailable = sql_analysis.run(dataset["id"], config.model_copy(update={"features": ["partial", "constant"]}))
    assert all(child["result"]["multiple_testing"]["family_size"] == 2 for child in unavailable["column_results"])
    assert all(child["result"]["welch_test"]["p_value"] is None for child in unavailable["column_results"])
    assert not any("Distribution plots" in note for note in unavailable["notes"])
