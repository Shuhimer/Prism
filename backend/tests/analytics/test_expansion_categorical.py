"""Scientific contracts for full-count categorical independence."""
from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import categorical


def request(**updates):
    return AnalysisConfig.model_construct(method="chi_square", features=["a", "b"], **updates)


def frame_from_counts(counts):
    return pd.DataFrame([(str(i), str(j)) for i, row in enumerate(counts)
                         for j, n in enumerate(row) for _ in range(n)], columns=["a", "b"])


def sql_result(frame, spec=None):
    with duckdb.connect() as connection:
        connection.register("input_frame", frame)
        columns = [{"name": row[0], "dtype": row[1]} for row in
                   connection.execute("DESCRIBE input_frame").fetchall()]
        return categorical.run_sql(connection, "SELECT * FROM input_frame",
                                   spec or request(), {"columns": columns, "rows": len(frame)})


def metrics(result):
    return result["tables"][0]["rows"][0]


@pytest.mark.parametrize("runner", [categorical.run_frame, lambda f, r: sql_result(f, r)])
def test_reference_and_sparse_counts(runner):
    result = runner(frame_from_counts([[10, 20], [20, 10]]), request())
    values = metrics(result)
    assert values["N"] == result["used_rows"] == 60
    assert values["chi_square"] == pytest.approx(20/3, abs=1e-12)
    assert values["p_value"] == pytest.approx(.009823274507519247, abs=1e-12)
    assert values["cramers_v"] == pytest.approx(1/3, abs=1e-12)
    assert values["df"] == 1 and values["correction"] is False
    assert [r["value"] for r in result["tables"][2]["rows"]] == [15.] * 4
    residuals = [r["value"] for r in result["tables"][3]["rows"]]
    assert sum(x*x for x in residuals) == pytest.approx(20/3)
    sparse = runner(frame_from_counts([[1, 0], [0, 1]]), request())
    assert metrics(sparse)["p_value"] == pytest.approx(.15729920705028105)
    assert metrics(sparse)["expected_lt5_fraction"] == 1
    assert any("Sparse" in note for note in sparse["notes"])
    assert len(sparse["tables"][1]["rows"]) == 4
    assert sparse["notes"][0].startswith("Sparse")
    assert result["plot"]["value_min"] == 0
    assert result["plot"]["value_max"] == 20
    assert result["plot"]["value_format"] == "count"


def test_rectangular_marginals_permutation_and_scaling():
    source = np.array([[10, 12, 15], [20, 15, 11]])
    result = categorical.run_frame(frame_from_counts(source), request())
    expected = np.array([r["value"] for r in result["tables"][2]["rows"]]).reshape(2, 3)
    assert expected.sum(axis=0) == pytest.approx(source.sum(axis=0))
    assert expected.sum(axis=1) == pytest.approx(source.sum(axis=1))
    for changed in [source[::-1, ::-1], source.T]:
        other = metrics(categorical.run_frame(frame_from_counts(changed), request()))
        for key in ["chi_square", "p_value", "cramers_v", "df"]:
            assert other[key] == pytest.approx(metrics(result)[key])
    scaled = metrics(categorical.run_frame(frame_from_counts(source * 4), request()))
    assert scaled["chi_square"] == pytest.approx(metrics(result)["chi_square"] * 4)
    assert scaled["cramers_v"] == pytest.approx(metrics(result)["cramers_v"])
    assert len(result["plot"]["x_labels"]) == 3
    assert len(result["plot"]["y_labels"]) == 2


def test_complete_pairs_blanks_boolean_and_finite_codes():
    frame = pd.DataFrame({"a": [0., 0., 1., 1., np.inf, -np.inf, np.nan, 0.],
                          "b": ["", " ", "", " ", "", "", "", None]})
    a, b = categorical.run_frame(frame, request()), sql_result(frame)
    assert a["tables"] == b["tables"]
    assert a["used_rows"] == 4 and a["dropped_rows"] == 4
    assert a["automatic_selection"]["eligible_rows"] == 4
    assert a["automatic_selection"]["population_rows"] == 8
    boolean = pd.DataFrame({"a": [False, False, True, True], "b": ["x", "y", "x", "y"]})
    assert metrics(sql_result(boolean))["N"] == 4


def test_typed_categories_and_unobserved_categorical_levels():
    frame = pd.DataFrame({"a": pd.Series([False, 0, "0", False, 0, "0"], dtype=object),
                          "b": ["x", "x", "x", "y", "y", "y"]})
    result = categorical.run_frame(frame, request())
    assert len(result["plot"]["y_labels"]) == 3
    frame = pd.DataFrame({"a": pd.Categorical(["x", "x", "y", "y"], categories=["x", "y", "unused"]),
                          "b": ["x", "y", "x", "y"]})
    assert len(categorical.run_frame(frame, request())["plot"]["y_labels"]) == 2


@pytest.mark.parametrize("mode", ["sample", "latest"])
def test_reject_nonfull_modes(mode):
    with pytest.raises(HTTPException, match="whole-data"):
        categorical.run_frame(frame_from_counts([[1, 1], [1, 1]]), request(execution_mode=mode))


@pytest.mark.parametrize("updates", [{"persist_model": True}, {"tuning": {"enabled": True}}])
def test_reject_prediction_options(updates):
    spec = request()
    if "tuning" in updates:
        spec.tuning.enabled = True
    else:
        spec.persist_model = True
    with pytest.raises(HTTPException):
        categorical.run_frame(frame_from_counts([[1, 1], [1, 1]]), spec)


@pytest.mark.parametrize("frame", [
    pd.DataFrame({"a": [], "b": []}),
    pd.DataFrame({"a": ["x", "x"], "b": ["x", "y"]}),
    pd.DataFrame({"a": list(range(21)), "b": [0, 1] * 10 + [0]}),
    pd.DataFrame({"a": pd.date_range("2020-01-01", periods=4), "b": [0, 1, 0, 1]}),
    pd.DataFrame({"a": [[1], [2], [1], [2]], "b": [0, 1, 0, 1]}),
    pd.DataFrame({"a": [b"x", b"y", b"x", b"y"], "b": [0, 1, 0, 1]}),
])
def test_invalid_shape_and_types(frame):
    with pytest.raises(HTTPException):
        categorical.run_frame(frame, request())


def test_full_sql_over_100k_without_materializing_source():
    with duckdb.connect() as connection:
        source = "SELECT i%2 AS a, (i//2)%3 AS b FROM range(240006) t(i)"
        profile = {"rows": 240006, "columns": [{"name": "a", "dtype": "BIGINT"}, {"name": "b", "dtype": "BIGINT"}]}
        auto = categorical.run_sql(connection, source, request(), profile)
        exact = categorical.run_sql(connection, source, request(execution_mode="exact"), profile)
    assert auto["tables"] == exact["tables"]
    assert auto["used_rows"] == 240006
    assert auto["automatic_selection"]["strategy"] == "full"
    assert metrics(auto)["p_value"] == pytest.approx(1)


def test_preflight_and_role_errors():
    with duckdb.connect() as connection:
        source = "SELECT * FROM (VALUES ('x','u'),('x','v'),('y','u'),('y','v')) t(a,b)"
        profile = {"rows": 4, "columns": [{"name": "a", "dtype": "VARCHAR"}, {"name": "b", "dtype": "VARCHAR"}]}
        assert categorical.preflight(connection, source, request(), profile)["valid"]
        bad = request()
        bad.features = ["a", "a"]
        assert not categorical.preflight(connection, source, bad, profile)["valid"]


def test_high_precision_numeric_identity_and_decimal_adapter_parity():
    first = Decimal("123456789012345678901234567890.01")
    second = Decimal("123456789012345678901234567890.02")
    frame = pd.DataFrame({"a": [first, first, second, second], "b": ["x", "y", "x", "y"]})
    direct, sql = categorical.run_frame(frame, request()), sql_result(frame)
    assert direct["tables"] == sql["tables"]
    assert len(direct["plot"]["y_labels"]) == 2
    assert direct["plot"]["y_labels"] == [str(first), str(second)]
    with duckdb.connect() as connection:
        source = "SELECT 123456789012345678901234567890::HUGEINT+i%2 AS a, (i//2)%2 AS b FROM range(4) t(i)"
        profile = {"columns": [{"name": "a", "dtype": "HUGEINT"}, {"name": "b", "dtype": "BIGINT"}]}
        result = categorical.run_sql(connection, source, request(), profile)
        assert len(result["plot"]["y_labels"]) == 2
        assert metrics(result)["p_value"] == 1


@pytest.mark.parametrize("engine", ["duckdb", "polars"])
def test_public_execution_preflight_filters_and_full_receipt(tmp_path, monkeypatch, engine):
    from app import analysis, sql_analysis, storage
    from app.features.analytics.preflight import check
    from app.query_models import CrossFilter
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "categories.sqlite")
    monkeypatch.delenv("DATA_VIZ_MODE", raising=False)
    frame = frame_from_counts([[10, 20], [20, 10]])
    frame.loc[len(frame)] = [None, "0"]
    dataset = storage.save("Categorical inference", frame)
    spec = AnalysisConfig(method="chi_square", features=["a", "b"])
    checked = check(dataset["id"], spec)
    assert checked["valid"] and checked["valid_rows"] == 60
    assert checked["feature_policy"]["mode"] == "categorical_pair"
    assert checked["scope"]["source_limit"] is None
    result = sql_analysis.run(dataset["id"], spec)
    direct = analysis.run(frame, spec)
    assert result["tables"] == direct["tables"]
    assert result["source_rows"] == 61 and result["dropped_rows"] == 1
    assert result["automatic_selection"]["selected_rows"] == 60
    assert result["execution_scope"]["effective_mode"] == "exact"
    # A filter retaining both row/column levels must change the full source,
    # never filter the already constructed contingency table.
    filtered = sql_analysis.run(dataset["id"], spec, [CrossFilter(column="a", operator="in", values=["0", "1"])])
    assert filtered["source_rows"] == filtered["used_rows"] == 60
    assert filtered["tables"][1:] == result["tables"][1:]
    assert metrics(filtered)["p_value"] == metrics(result)["p_value"]


@pytest.mark.parametrize("dtype", ["VARCHAR[]", "INTEGER[2]", "BLOB", "DATE", "TIMESTAMP", "STRUCT(a VARCHAR)"])
def test_sql_nested_temporal_binary_metadata_rejected(dtype):
    with pytest.raises(HTTPException):
        categorical.validate_roles(request(), {"a": dtype, "b": "VARCHAR"})
