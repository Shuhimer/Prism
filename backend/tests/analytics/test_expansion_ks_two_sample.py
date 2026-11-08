"""Two-sample distribution inference uses one disclosed cohort and native groups."""
from decimal import Decimal
import warnings
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import ks_two_sample


def request(**updates):
    values = {"method": "ks_2samp", "features": ["value"], "group": "group", "execution_mode": "exact",
              "hyperparameters": {"ks_alternative": "two-sided", "ks_p_method": "auto"}}
    for key, value in updates.items():
        if key == "hyperparameters":
            values[key].update(value)
        else:
            values[key] = value
    return AnalysisConfig(**values)


def frame(a=(0., 1., 2.), b=(3., 4., 5.), labels=(2, 10)):
    return pd.DataFrame({"value": list(a) + list(b), "group": [labels[0]] * len(a) + [labels[1]] * len(b)})


def execute(data, config=None):
    config = config or request()
    base = {"method": config.method, "parameters": config.model_dump(), "source_rows": len(data),
            "used_rows": None, "dropped_rows": None, "tables": [], "metrics": [], "plot": None, "notes": []}
    return ks_two_sample.run(data, config, config.features, base)


def test_reference_numeric_group_order_cdf_gap_and_raw_p_metric():
    result = execute(frame())
    receipt = result["ks_test"]
    assert receipt["statistic"] == 1 and receipt["p_value"] == pytest.approx(.1)
    assert [item["label"] for item in receipt["group_counts"]] == ["2", "10"]
    assert receipt["statistic_location"] == 2 and receipt["statistic_sign"] == 1
    assert receipt["gap"] == {"location": 2., "first_cdf": 1., "second_cdf": 0., "signed_gap": 1.}
    assert receipt["actual_p_method"] == "exact"
    assert any(item["label"] == "p-value" for item in result["metrics"])
    assert result["plot"]["kind"] == "ecdf"
    assert result["plot"]["distribution"]["projection_warning"] is None


def test_group_reversal_and_one_sided_cdf_meaning():
    original = execute(frame())["ks_test"]
    swapped = execute(frame(labels=(10, 2)))["ks_test"]
    assert swapped["statistic"] == original["statistic"] and swapped["p_value"] == original["p_value"]
    assert swapped["statistic_sign"] == -original["statistic_sign"]
    greater = execute(frame(), request(hyperparameters={"ks_alternative": "greater"}))["ks_test"]
    less = execute(frame(labels=(10, 2)), request(hyperparameters={"ks_alternative": "less"}))["ks_test"]
    assert greater["p_value"] == less["p_value"] == pytest.approx(.05)


@pytest.mark.parametrize("a,b", [([0.], [1.]), ([0.], [0.])])
def test_single_observation_asymptotic_nan_announced_exact_fallback(a, b):
    receipt = execute(frame(a, b), request(hyperparameters={"ks_p_method": "asymp"}))["ks_test"]
    assert receipt["requested_p_method"] == "asymp" and receipt["actual_p_method"] == "exact"
    assert receipt["p_value"] == 1 and receipt["p_status"] == "finite"
    assert receipt["fallback_reason"]
    if a == b:
        assert receipt["statistic"] == receipt["statistic_sign"] == 0
        assert receipt["ties_present"]


def test_exact_underflow_differs_from_asymptotic_approximation_zero():
    exact = execute(frame(np.arange(5000), np.arange(5000, 10000)),
                    request(hyperparameters={"ks_p_method": "exact"}))["ks_test"]
    assert exact["p_value"] == 0 and exact["p_status"] == "underflow"
    approximate = execute(frame([0.], [1., 2., 3.]),
                          request(hyperparameters={"ks_p_method": "asymp"}))["ks_test"]
    assert approximate["p_value"] == 0 and approximate["p_status"] == "zero_approximation"


def test_actual_one_sided_exact_fallback_is_reported():
    a, b = np.arange(4999)/4999, (np.arange(5001)+.2)/5001
    receipt = execute(frame(a, b), request(hyperparameters={"ks_p_method": "exact", "ks_alternative": "less"}))["ks_test"]
    assert receipt["requested_p_method"] == "exact" and receipt["actual_p_method"] == "asymp"
    assert receipt["fallback_reason"] and np.isfinite(receipt["p_value"])


def test_thinned_ecdf_keeps_actual_gap_location_and_selected_denominators():
    rng = np.random.default_rng(19)
    a, b = rng.normal(size=4000), rng.normal(.25, 1.3, size=4000)
    result = execute(frame(a, b))
    receipt, plot = result["ks_test"], result["plot"]
    expected = stats.ks_2samp(a, b)
    assert receipt["statistic"] == expected.statistic and receipt["p_value"] == expected.pvalue
    assert plot["distribution"]["mode"] == "thinned" and plot["distribution"]["approximate"]
    assert len(plot["data"]) <= 2000
    location = receipt["statistic_location"]
    for group in receipt["group_counts"]:
        rows = [row for row in plot["data"] if row["group"] == group["label"]]
        assert any(row["x"] == location for row in rows)
        assert rows[-1]["value"] == 1
        assert all(0 <= row["cumulative_count"] <= group["selected_rows"] for row in rows)
    assert receipt["ecdf_display"]["critical_location_retained"]


def test_native_huge_groups_text_numeric_distinctions_and_float32():
    high = 2**127 - 1
    receipt = execute(frame(labels=(high - 1, high)))["ks_test"]
    assert [row["label"] for row in receipt["group_counts"]] == [str(high - 1), str(high)]
    strings = execute(frame(labels=("01", "1")))["ks_test"]
    assert [row["label"] for row in strings["group_counts"]] == ["01", "1"]
    data = frame(labels=(1.1, 2.2))
    data["group"] = data["group"].astype(np.float32)
    assert [row["label"] for row in execute(data)["ks_test"]["group_counts"]] == ["1.1", "2.2"]


def test_missing_nonfinite_values_and_ties_accounted_per_group():
    data = frame([0., 0., np.inf, np.nan], [0., 1., -np.inf])
    result = execute(data)
    receipt = result["ks_test"]
    assert result["used_rows"] == 4 and result["dropped_rows"] == 3
    assert [(row["source_rows"], row["eligible_rows"], row["selected_rows"])
            for row in receipt["group_counts"]] == [(4, 2, 2), (3, 2, 2)]
    assert receipt["ties_present"] and receipt["tie_count"] == 2
    assert any("continuous" in note.lower() for note in result["notes"])


@pytest.mark.parametrize("updates", [{"persist_model": True}, {"execution_mode": "latest"}, {"group": "value"}])
def test_invalid_roles_and_prediction_settings(updates):
    with pytest.raises(HTTPException):
        execute(frame(), request(**updates))


@pytest.mark.parametrize("engine", ["duckdb", "polars"])
def test_public_independent_batch_counts_holm_and_partial_failure(tmp_path, monkeypatch, engine):
    from app import analysis, sql_analysis, storage
    from app.features.analytics.preflight import check
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "ks.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    monkeypatch.delenv("DATA_VIZ_MODE", raising=False)
    source = frame(np.arange(30), np.arange(30, 60))
    source.loc[0, "value"] = np.nan
    source["constant"] = 7.
    source["partial"] = np.where(source["group"] == 2, 1., np.nan)
    source["unused"] = None
    dataset = storage.save("Independent KS columns", source)
    config = request(features=["value", "constant", "partial"], execution_mode="auto", target="unused", order_column="unused")
    checked = check(dataset["id"], config)
    assert checked["valid"]
    result = sql_analysis.run(dataset["id"], config)
    direct = analysis.run(source, config)
    assert [row["status"] for row in result["column_results"]] == ["succeeded", "succeeded", "failed"]
    assert result["column_results"][0]["result"]["ks_test"]["group_counts"] == direct["column_results"][0]["result"]["ks_test"]["group_counts"]
    first, constant = [row["result"] for row in result["column_results"][:2]]
    assert first["used_rows"] == 59 and constant["used_rows"] == 60
    first_metrics = {row["label"]: row["value"] for row in first["metrics"]}
    assert first_metrics["p-value (Holm)"] == pytest.approx(min(1, first_metrics["p-value"] * 3))
    assert first["multiple_testing"]["family_size"] == 3
    assert constant["ks_test"]["statistic"] == 0 and constant["ks_test"]["p_value"] == 1
    summary = result["tables"][0]["rows"][0]
    assert summary["p_status"] == first["ks_test"]["p_status"]
    assert summary["actual_p_method"] == first["ks_test"]["actual_p_method"]
    assert "source=" in summary["group_counts"] and "selected=" in summary["group_counts"]


def test_sql_uhugeint_max_groups_are_native_and_correctly_ordered():
    from app import sql_analysis
    high = 2**128 - 1
    source = (f"SELECT i::DOUBLE AS value, CASE WHEN i<3 THEN '{high-1}'::UHUGEINT "
              f"ELSE '{high}'::UHUGEINT END AS grp FROM range(6) t(i)")
    profile = {"rows": 6, "columns": [{"name": "value", "dtype": "DOUBLE", "numeric": True},
                                      {"name": "grp", "dtype": "UHUGEINT", "numeric": True}]}
    result = sql_analysis._run("unused", request(group="grp", hyperparameters={"ks_alternative": "greater"}),
                               source_override=source, profile_override=profile)
    receipt = result["ks_test"]
    assert [row["label"] for row in receipt["group_counts"]] == [str(high-1), str(high)]
    assert receipt["statistic"] == 1 and receipt["statistic_sign"] == 1
    assert receipt["p_value"] == pytest.approx(.05)


def test_sql_measurement_projection_is_declared_when_large_distinctions_merge():
    from app import sql_analysis
    high = 2**128 - 1
    source = (f"SELECT CASE WHEN i<3 THEN '{high-1}'::UHUGEINT ELSE '{high}'::UHUGEINT END AS value, "
              "CASE WHEN i<3 THEN 2 ELSE 10 END AS grp FROM range(6) t(i)")
    profile = {"rows": 6, "columns": [{"name": "value", "dtype": "UHUGEINT", "numeric": True},
                                      {"name": "grp", "dtype": "INTEGER", "numeric": True}]}
    result = sql_analysis._run("unused", request(group="grp"), source_override=source, profile_override=profile)
    receipt = result["ks_test"]
    assert receipt["statistic"] == 0 and receipt["p_value"] == 1
    assert receipt["coordinate_type"] == "float64" and receipt["projection_warning"]
    assert receipt["source_measurement_dtype"] == "UHUGEINT"
    assert result["plot"]["distribution"]["projection_warning"]


def test_auto_group_population_counts_reach_both_receipt_and_table():
    from app import sql_analysis
    source = ("SELECT sin(i*.713) AS value, CASE WHEN i<6000 THEN 'A' ELSE 'B' END AS grp "
              "FROM range(12000) t(i)")
    profile = {"rows": 12000, "columns": [{"name": "value", "dtype": "DOUBLE", "numeric": True},
                                          {"name": "grp", "dtype": "VARCHAR", "numeric": False}]}
    result = sql_analysis._run("unused", request(group="grp", execution_mode="auto"), source_override=source, profile_override=profile)
    assert result["used_rows"] == 10000 and result["sampled"]
    groups = result["ks_test"]["group_counts"]
    assert sum(row["source_rows"] for row in groups) == 12000
    assert sum(row["eligible_rows"] for row in groups) == 12000
    assert sum(row["selected_rows"] for row in groups) == 10000
    group_table = next(table for table in result["tables"] if table["title"] == "Group observation counts")
    assert group_table["rows"] == groups
    assert result["automatic_selection"]["groups"] == groups
