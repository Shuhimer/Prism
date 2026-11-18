"""Model-specific limit handling, complete row units and bounded database inputs."""

from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage, sql_analysis, engine as e
from app.analysis import AnalysisConfig, run
from app.features.analytics import adaptive
from app.features.analytics.catalog import CATEGORIES
from app.features.analytics.additional.catalog import FORECASTS, METHODS as ADDITIONAL_METHODS
from app.features.analytics.feature_policy import INDEPENDENT
from app.features.analytics.preflight import check

METHODS = [m for c in CATEGORIES for m in c["methods"] if m != "ruptures"]
OPTIMIZATION_METHODS = {
    method for method, spec in ADDITIONAL_METHODS.items()
    if spec['family'] == 'optimization'
}


def frame(n):
    rng = np.random.default_rng(42)
    i = np.arange(n)
    x = rng.normal(size=n)
    z = rng.normal(size=n)
    return pd.DataFrame(
        {
            "row_id": i,
            "x": x,
            "z": z,
            "w": rng.normal(size=n),
            "y": 2 * x - z + rng.normal(size=n),
            "group": np.where(i < 5, "rare", "main"),
            "class": np.where(i < 5, "rare", "main"),
            "duration": i + 1,
            "event": i % 2,
            "timestamp": pd.date_range("2000-01-01", periods=n, freq="h"),
            "time": i // 4,
            "sequence": i % 4,
            "a": i % 2,
            "b": (i % 3 == 0).astype(int),
        }
    )


def config(method):
    spec = {
        "method": method,
        "features": ["x", "z"],
        "target": "y",
        "group": "group",
        "order_columns": ["time", "sequence"],
        "event_column": "event",
        "observation_unit": "independent",
        "hyperparameters": {
            "n_estimators": 10,
            "max_iter": 30,
            "lags": 3,
            "horizon": 2,
        },
    }
    if method in adaptive.CLASSIFIERS:
        spec["target"] = "class"
    if method in adaptive.ORDERED:
        spec["features"] = ["x"]
    if method in INDEPENDENT:
        spec["features"] = ["x"]
    if method == "friedman":
        spec["features"] = ["x", "z", "w"]
    if method == "association_rules":
        spec["features"] = ["a", "b"]
    if method in adaptive.SURVIVAL:
        spec["target"] = "duration"
    if method == "seasonal_decompose":
        spec.update(features=["w"],target="",group="",order_columns=[],order_column="row_id")
    if method in FORECASTS:
        spec.update(features=["w"],target="",group="",order_columns=[],order_column="timestamp")
    if method in OPTIMIZATION_METHODS:
        spec.update(
            group="",order_column="",order_columns=[],objective={"x":1.0,"z":1.0},
            integer_features=["x"] if method=='mixed_integer_programming' else [],
        )
    if method in {'binomial_test','sign_test','chi_square_gof','poisson_regression'}:
        from ..support.analysis import apply_expansion_settings
        spec=apply_expansion_settings(spec,method)
    return AnalysisConfig(**spec)


@pytest.fixture(scope="module")
def population(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            storage,
            "DB_PATH",
            tmp_path_factory.mktemp("scope-policy") / "catalog.sqlite",
        )
        patch.delenv("DATA_VIZ_MODE", raising=False)
        data = frame(100001)
        source = storage.save("all-policy-paths", data)
        yield source, data


@pytest.mark.parametrize("method", METHODS)
def test_every_method_has_a_bounded_complete_row_plan(population, method):
    source, data = population
    request = config(method)
    if method == "seasonal_decompose":
        from app.features.analytics.regular_series import load_sql
        from app.features.analytics.regular_series_policy import options
        with e.session() as connection:
            selected=load_sql(connection,e.source(source["id"]),source,order=request.order_column,measure=request.features[0],**options(request))
        assert len(selected.values)==request.hyperparameters.series_window_rows==100000
        assert selected.native_order[0]==1 and selected.native_order[-1]==100000
        assert selected.receipt['source_rows']==100001 and selected.receipt['older_rows']==1
        assert selected.receipt['scope_applied']=='latest' and not selected.receipt['sampled']
        assert np.isfinite(selected.values).all()
        return
    if method in FORECASTS:
        from app.features.analytics.additional.sampling import load_sql,parameters
        spec = ADDITIONAL_METHODS[method]
        with e.session() as connection:
            selected, selection, series = load_sql(
                connection,e.source(source["id"]),request,source
            )
        expected = min(parameters(request)['window_rows'],spec['max_rows'])
        assert selection is None  # A contiguous series has no random-row receipt.
        assert len(selected) == len(series.values) == expected
        assert series.receipt['scope_applied'] == 'latest'
        assert series.receipt['source_rows'] == 100001
        assert series.receipt['older_rows'] == 100001 - expected
        assert not series.receipt['sampled']
        assert selected['timestamp'].iloc[0] == data['timestamp'].iloc[-expected]
        assert selected['timestamp'].iloc[-1] == data['timestamp'].iloc[-1]
        return
    if method in OPTIMIZATION_METHODS:
        from app.features.analytics.additional.sampling import load_sql
        with e.session() as connection:
            with pytest.raises(HTTPException,match='retains every constraint') as error:
                load_sql(connection,e.source(source["id"]),request,source)
        assert error.value.status_code == 422
        with e.session() as connection:
            with pytest.raises(HTTPException,match='dedicated contiguous-series/all-constraint loader') as error:
                adaptive.prepare_sql(connection,e.source(source["id"]),request,source)
        assert error.value.status_code == 422
        return
    with e.session() as connection:
        query, selection = adaptive.prepare_sql(
            connection, e.source(source["id"]), request, source
        )
        observed = e.rows(
            connection,
            f"SELECT count(*) AS n,min(row_id) AS lo,max(row_id) AS hi FROM ({query}) AS chosen",
        )[0]
        assert observed["n"] == selection.selected
        if adaptive.full(request):
            assert selection.strategy == "full" and selection.selected == 100001
        else:
            assert selection.selected <= adaptive.budget(request)
            if method in adaptive.ORDERED:
                assert (
                    selection.strategy == "latest"
                    and observed["lo"] == 100001 - selection.selected
                )
            elif method in adaptive.GROUPED | adaptive.CLASSIFIERS:
                assert selection.strategy == "stratified"
            else:
                assert selection.strategy == (
                    "subject_uniform" if method in adaptive.SURVIVAL else "uniform"
                )


@pytest.fixture
def small(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "catalog.sqlite")
    monkeypatch.setattr(adaptive, "budget", lambda request: 100)
    data = frame(500)
    return storage.save("small-budget", data), data


@pytest.mark.parametrize("engine", ["polars", "duckdb"])
@pytest.mark.parametrize(
    "method",
    [
        "normality",
        "ecdf",
        "paired_t",
        "friedman",
        "ridge",
        "logistic_classification",
        "kruskal",
        "lof",
        "dbscan",
        "kaplan_meier",
        "cox_ph",
        "cusum",
        "autoregression",
    ],
)
def test_actual_preflight_and_execution_agree_on_selected_rows(
    small, monkeypatch, engine, method
):
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    source, data = small
    request = config(method)
    checked = check(source["id"], request)
    assert checked["valid"], checked
    expected_selected=500 if method=='ecdf' else 100
    assert checked["automatic_selection"]["selected_rows"] == expected_selected
    result = sql_analysis.run(source["id"], request)
    assert result["parameters"]["execution_mode"] == "auto"
    assert result["used_rows"] == expected_selected and result["source_rows"] == 500
    assert result["automatic_selection"] == checked["automatic_selection"]
    assert result["dropped_rows"] == 500-expected_selected
    if method=='ecdf':
        assert result['automatic_selection']['strategy']=='full' and result['automatic_selection']['limit'] is None
        assert not result['sampled'] and result['distribution_diagnostic']['cohort_scope']=='full_filtered_source'
        assert result['plot']['distribution']['mode']=='exact'
        assert sum(point['count'] for point in result['plot']['data'])==500
        assert result['plot']['data'][-1]['value']==1
    assert (
        result["execution_scope"]["selected_scope"]
        if "selected_scope" in result["execution_scope"]
        else result["execution_scope"]["selection"]
    )
    if method in adaptive.ORDERED:
        assert result["analysis_window"]["first_order_key"] == "100 | 0"
        assert result["analysis_window"]["last_order_key"] == "124 | 3"
    again = sql_analysis.run(source["id"], request)
    assert again["metrics"] == result["metrics"]


def test_pairs_and_class_cohort_rows_are_never_sampled_column_by_column(small):
    source, original = small
    for method in ["paired_t", "kaplan_meier", "logistic_classification", "kruskal"]:
        request = config(method)
        with e.session() as connection:
            query, selection = adaptive.prepare_sql(
                connection, e.source(source["id"]), request, source
            )
            chosen = connection.execute(query).fetchdf()
        reference = original.set_index("row_id").loc[chosen.row_id]
        np.testing.assert_array_equal(chosen.x, reference.x)
        np.testing.assert_array_equal(chosen.z, reference.z)
        np.testing.assert_array_equal(chosen.event, reference.event)
        np.testing.assert_array_equal(chosen.duration, reference.duration)
        if method in adaptive.GROUPED | adaptive.CLASSIFIERS:
            assert (chosen["group"] == "rare").sum() == 5
            assert selection.strategy == "stratified"


def test_sparse_columns_use_all_eligible_values_without_sampling(small):
    data = frame(100001)
    data.loc[50:, "x"] = np.nan
    source = storage.save("sparse-large", data)
    request = config("normality")
    checked = check(source["id"], request)
    assert checked["valid"], checked
    result = sql_analysis.run(source["id"], request)
    assert result["automatic_selection"]["strategy"] == "valid_only"
    assert not result["sampled"] and result["used_rows"] == 50


def test_independent_columns_keep_separate_scope_receipts(small):
    _, data = small
    data.loc[:449, "z"] = np.nan
    source = storage.save("independent scopes", data)
    request = AnalysisConfig(method="normality", features=["x", "z"])
    result = sql_analysis.run(source["id"], request)
    assert result["automatic_selection"]["strategy"] == "per_column"
    assert result["used_rows"] is None and result["sample_rows"] is None
    assert [r["result"]["used_rows"] for r in result["column_results"]] == [100, 50]
    assert [
        r["result"]["automatic_selection"]["strategy"] for r in result["column_results"]
    ] == ["uniform", "full"]


def test_declared_dependency_does_not_trigger_inappropriate_random_sampling(small):
    source, _ = small
    request = config("normality").model_copy(update={"observation_unit": "grouped"})
    checked = check(source["id"], request)
    assert not checked["valid"] and any(
        "dependence" in message for message in checked["errors"]
    )
    with pytest.raises(HTTPException):
        sql_analysis.run(source["id"], request)


def test_direct_frames_and_database_paths_share_policy(small):
    _, data = small
    for method in ["normality", "kruskal", "paired_t", "cusum", "kaplan_meier"]:
        result = run(data, config(method))
        assert result["used_rows"] == 100 and result["source_rows"] == 500
        assert result["parameters"]["execution_mode"] == "auto"


def test_latest_mode_is_not_available_for_unordered_models(small):
    source, _ = small
    request = config("normality").model_copy(update={"execution_mode": "latest"})
    assert not check(source["id"], request)["valid"]
    with pytest.raises(HTTPException):
        sql_analysis.run(source["id"], request)


def test_spearman_keeps_pairwise_missingness_instead_of_requiring_complete_matrix(
    small,
):
    _, data = small
    # No row has all three variables, but x/z and x/w both have many valid pairs.
    data.loc[:249, "w"] = np.nan
    data.loc[250:, "z"] = np.nan
    source = storage.save("pairwise", data)
    request = AnalysisConfig(
        method="correlation", features=["x", "z", "w"], correlation="spearman"
    )
    checked = check(source["id"], request)
    assert checked["valid"], checked
    result = sql_analysis.run(source["id"], request)
    assert result["automatic_selection"]["strategy"] == "pairwise_uniform"
    assert result["sampled"] and result["used_rows"] == 100
    counts = result["tables"][1]["rows"]
    lookup = {r["column"]: r for r in counts}
    assert lookup["z"]["w"] == 0
    assert lookup["x"]["z"] > 0 and lookup["x"]["w"] > 0
    assert (
        next(r for r in result["tables"][0]["rows"] if r["column"] == "z")["w"] is None
    )
