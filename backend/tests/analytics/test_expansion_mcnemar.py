"""Matched binary inference retains pairing, typed state identity and full N."""
from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import mcnemar


def spec(positive=1, **updates):
    request = AnalysisConfig.model_construct(method="mcnemar", features=["before", "after"])
    object.__setattr__(request, "positive_category", "" if positive is None else mcnemar.category_token(positive))
    return request.model_copy(update=updates)


def frame(counts=(4, 1, 9, 6)):
    return pd.DataFrame([(a, b) for (a, b), n in zip([(0, 0), (0, 1), (1, 0), (1, 1)], counts)
                         for _ in range(n)], columns=["before", "after"])


def sql_result(data, request):
    with duckdb.connect() as connection:
        connection.register("matched_input", data)
        profile = {"rows": len(data), "columns": [{"name": row[0], "dtype": row[1]}
                   for row in connection.execute("DESCRIBE matched_input").fetchall()]}
        return mcnemar.run_sql(connection, "SELECT * FROM matched_input", request, profile)


def metrics(result):
    return result["tables"][0]["rows"][0]


@pytest.mark.parametrize("runner", [mcnemar.run_frame, sql_result])
def test_reference_direction_rates_and_exact_p(runner):
    result = runner(frame(), spec())
    values = metrics(result)
    assert [values[k] for k in ["a", "b", "c", "d"]] == [4, 1, 9, 6]
    assert values["N"] == 20 and values["discordant_pairs"] == 10
    assert values["before_positive_rate"] == .75 and values["after_positive_rate"] == .35
    assert values["proportion_difference"] == -.4
    assert values["p_value"] == .021484375
    assert result["automatic_selection"]["selected_rows"] == 20
    assert result["plot"]["value_max"] == 9
    assert result["plot"]["value_format"] == "count"
    assert len(result["tables"][1]["rows"]) == 4


def test_role_and_positive_reversal_and_equal_discordants():
    base = metrics(mcnemar.run_frame(frame(), spec()))
    swapped = metrics(mcnemar.run_frame(frame().rename(columns={"before": "after", "after": "before"}), spec()))
    inverted = metrics(mcnemar.run_frame(frame(), spec(positive=0)))
    for actual in [swapped, inverted]:
        assert actual["proportion_difference"] == -base["proportion_difference"]
        assert actual["p_value"] == base["p_value"]
    assert metrics(mcnemar.run_frame(frame((1, 4, 4, 1)), spec()))["p_value"] == 1


@pytest.mark.parametrize("runner", [mcnemar.run_frame, sql_result])
def test_one_constant_occasion_and_zero_discordants(runner):
    one_constant = runner(frame((2, 3, 0, 0)), spec())
    assert metrics(one_constant)["p_value"] == .25
    assert one_constant["used_rows"] == 5
    agreed = runner(frame((4, 0, 0, 6)), spec())
    assert metrics(agreed)["p_value"] == 1
    assert metrics(agreed)["discordant_pairs"] == 0
    assert any("equivalence" in note for note in agreed["notes"])


def test_pairwise_union_not_source_union_and_exclusion_receipt():
    data = frame((2, 3, 1, 4)).astype(float)
    data.loc[len(data)] = [2., np.nan]
    data.loc[len(data)] = [np.inf, 1.]
    data.loc[len(data)] = [1., -np.inf]
    direct, sql = mcnemar.run_frame(data, spec()), sql_result(data, spec())
    assert direct["tables"] == sql["tables"]
    assert direct["used_rows"] == 10 and direct["dropped_rows"] == 3
    assert direct["automatic_selection"]["excluded_invalid_rows"] == 3
    assert direct["automatic_selection"]["eligible_rows"] == 10


def test_preflight_discovers_unset_and_rejects_stale_tokens():
    with duckdb.connect() as connection:
        connection.register("matched_input", frame())
        profile = {"rows": 20, "columns": [{"name": "before", "dtype": "BIGINT"}, {"name": "after", "dtype": "BIGINT"}]}
        source = "SELECT * FROM matched_input"
        unset = mcnemar.preflight(connection, source, spec(positive=None), profile)
        assert not unset["valid"] and unset["valid_rows"] == 20
        assert len(unset["category_levels"]) == 2
        assert {item["token"] for item in unset["category_levels"]} == {mcnemar.category_token(0), mcnemar.category_token(1)}
        ready = spec()
        assert mcnemar.preflight(connection, source, ready, profile)["valid"]
        ready.positive_category = mcnemar.category_token("1")
        stale = mcnemar.preflight(connection, source, ready, profile)
        assert not stale["valid"] and len(stale["category_levels"]) == 2
        with pytest.raises(HTTPException):
            mcnemar.run_sql(connection, source, ready, profile)


def test_typed_tokens_precision_signed_zero_and_blank_labels():
    values = [False, 0, "0", "false", True, 1, "1", Decimal("9007199254740993")]
    assert len(set(mcnemar.category_token(v) for v in values)) == len(values)
    assert mcnemar.category_token(-0.) == mcnemar.category_token(0)
    assert mcnemar.category_token(1.) == mcnemar.category_token(Decimal("1.000"))
    data = pd.DataFrame({"before": ["", " ", "", " "], "after": ["", "", " ", " "]})
    assert metrics(sql_result(data, spec(positive=" ")))["N"] == 4
    first, second = Decimal("123456789012345678901234567890.01"), Decimal("123456789012345678901234567890.02")
    data = pd.DataFrame({"before": [first, first, second, second], "after": [first, second, first, second]})
    assert mcnemar.run_frame(data, spec(positive=second))["tables"] == sql_result(data, spec(positive=second))["tables"]


@pytest.mark.parametrize("data", [
    pd.DataFrame({"before": [], "after": []}),
    pd.DataFrame({"before": [0, 0], "after": [0, 0]}),
    pd.DataFrame({"before": [0, 1], "after": [1, 2]}),
    pd.DataFrame({"before": pd.date_range("2020-01-01", periods=2), "after": [0, 1]}),
    pd.DataFrame({"before": [[0], [1]], "after": [0, 1]}),
    pd.DataFrame({"before": [b"0", b"1"], "after": [0, 1]}),
])
def test_invalid_state_union_and_types(data):
    with pytest.raises(HTTPException):
        mcnemar.run_frame(data, spec())


@pytest.mark.parametrize("updates", [{"execution_mode": "sample"}, {"execution_mode": "latest"}, {"persist_model": True}])
def test_reject_nonfull_and_prediction_modes(updates):
    with pytest.raises(HTTPException):
        mcnemar.run_frame(frame(), spec(**updates))


def test_tuning_roles_and_oversized_token_rejected():
    request = spec()
    request.tuning.enabled = True
    with pytest.raises(HTTPException):
        mcnemar.run_frame(frame(), request)
    request = spec(features=["before", "before"])
    with pytest.raises(HTTPException):
        mcnemar.run_frame(frame(), request)
    with pytest.raises(HTTPException):
        mcnemar.category_token("x" * 8193)


def test_full_sql_240k_no_raw_dataframe_required():
    with duckdb.connect() as connection:
        source = "SELECT i%2 AS before,(i//2)%2 AS after FROM range(240000) t(i)"
        profile = {"rows": 240000, "columns": [{"name": "before", "dtype": "BIGINT"}, {"name": "after", "dtype": "BIGINT"}]}
        result = mcnemar.run_sql(connection, source, spec(), profile)
    assert result["used_rows"] == 240000
    assert metrics(result)["a"] == metrics(result)["b"] == metrics(result)["c"] == metrics(result)["d"] == 60000
    assert metrics(result)["p_value"] == 1
    assert not result["sampled"]


@pytest.mark.parametrize("engine", ["duckdb", "polars"])
def test_public_preflight_discovery_full_run_and_filter_cohort(tmp_path, monkeypatch, engine):
    from app import analysis, sql_analysis, storage
    from app.features.analytics.preflight import check
    from app.query_models import CrossFilter
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "matched.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    monkeypatch.delenv("DATA_VIZ_MODE", raising=False)
    data = frame().astype(float)
    data["cohort"] = "original"
    data = pd.concat([data, pd.DataFrame({"before": [2., 0.], "after": [np.nan, 1.],
                                        "cohort": ["excluded", "extra"]})], ignore_index=True)
    dataset = storage.save("Matched state change", data)
    unset = AnalysisConfig(method="mcnemar", features=["before", "after"])
    discovery = check(dataset["id"], unset)
    assert not discovery["valid"] and len(discovery["category_levels"]) == 2
    assert discovery["valid_rows"] == 21
    ready = unset.model_copy(update={"positive_category": mcnemar.category_token(1)})
    assert check(dataset["id"], ready)["valid"]
    result = sql_analysis.run(dataset["id"], ready)
    assert result["tables"] == analysis.run(data, ready)["tables"]
    assert result["source_rows"] == 22 and result["used_rows"] == 21
    assert result["automatic_selection"]["excluded_invalid_rows"] == 1
    selected = sql_analysis.run(dataset["id"], ready, [CrossFilter(column="cohort", operator="in", values=["original"])])
    assert metrics(selected)["p_value"] == .021484375
    assert selected["source_rows"] == selected["used_rows"] == 20
