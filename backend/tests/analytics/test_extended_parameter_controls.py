import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from scipy import stats

from app import models, sql_analysis, storage
from app.analysis import AnalysisConfig, run
from app.features.analytics.agent_catalog import discover
from app.features.analytics.preflight import check


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "extended-parameters.sqlite")
    rng = np.random.default_rng(52)
    x = rng.normal(size=96)
    z = rng.normal(size=96)
    frame = pd.DataFrame({
        "x": x + 5, "z": z + 5, "y": x + z * .6,
        "class": np.where(x < 0, "low", "high"),
    })
    return storage.save("parameter controls", frame)["id"]


@pytest.mark.parametrize("method,settings,expected", [
    ("kmeans", {"kmeans_algorithm": "elkan"}, {"algorithm": "elkan"}),
    ("pca", {"pca_solver": "randomized", "seed": 11},
     {"svd_solver": "randomized", "effective_svd_solver": "randomized", "random_state": 11}),
    ("dbscan", {"neighbor_algorithm": "kd_tree"}, {"algorithm": "kd_tree"}),
    ("lof", {"neighbor_algorithm": "ball_tree"}, {"algorithm": "ball_tree"}),
    ("gaussian_mixture", {"mixture_init": "random_from_data"}, {"init_params": "random_from_data"}),
    ("logistic_classification", {"logistic_solver": "newton-cg", "logistic_tol": .002},
     {"solver": "newton-cg", "tol": .002}),
])
def test_catalog_and_sql_report_applied_estimator_settings(source, method, settings, expected):
    detail = discover([method])["details"][method]
    assert settings.keys() <= detail["hyperparameter_schema"].keys()
    assert set(detail["parameter_controls"].get("batch_hyperparameters", [])) <= detail["hyperparameter_schema"].keys()
    request = AnalysisConfig(
        method=method, features=["x", "z"], target="class", observation_unit="independent",
        hyperparameters=settings, execution_mode="exact", persist_model=method == "pca",
    )
    assert check(source, request)["valid"]
    result = sql_analysis.run(source, request)
    parameters = result["applied_parameters"]["parameters"]
    assert {key: parameters[key] for key in expected} == expected
    if method == "pca":
        artifact = models.get(result["model_id"])["artifact"]
        assert artifact["configuration"]["hyperparameters"]["pca_solver"] == "randomized"


@pytest.mark.parametrize("method,settings,expected", [
    ("decision_tree_classification", {"min_samples_split": 5, "splitter": "random"},
     {"min_samples_split": 5, "splitter": "random"}),
    ("decision_tree_regression", {"min_samples_split": 6, "splitter": "random"},
     {"min_samples_split": 6, "splitter": "random"}),
    ("kernel_pca", {"kernel": "poly", "degree": 2, "coef0": .4}, {"degree": 2, "coef0": .4}),
    ("fast_ica", {"algorithm": "deflation", "fun": "exp"}, {"algorithm": "deflation", "fun": "exp"}),
    ("nmf", {"solver": "mu", "tolerance": .002}, {"solver": "mu", "tol": .002}),
])
def test_descriptor_controls_drive_sql_fit(source, method, settings, expected):
    detail = discover([method])["details"][method]
    assert settings.keys() <= detail["parameter_controls"]["algorithm_parameters"].keys()
    request = AnalysisConfig(
        method=method, features=["x", "z"], target="class" if method.endswith("classification") else "y",
        observation_unit="independent", algorithm_parameters=settings, execution_mode="exact",
    )
    assert check(source, request)["valid"]
    parameters = sql_analysis.run(source, request)["applied_parameters"]["parameters"]
    assert {key: parameters[key] for key in expected} == expected


def test_one_sided_and_variance_settings_match_scipy(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "inference-parameters.sqlite")
    first = np.array([1., 2., 2., 3., 6., 12.])
    second = np.array([2., 2., 5., 5., 8., 9.])
    frame = pd.DataFrame({"a": first, "b": second})
    # Source order differs from directional order.
    grouped = pd.DataFrame({"x": np.r_[second, first], "g": np.repeat(["B", "A"], 6)})
    tests = [
        (frame, "wilcoxon", ["a", "b"], {
            "wilcoxon_alternative": "less", "wilcoxon_zero_method": "pratt", "wilcoxon_correction": False,
        }, stats.wilcoxon(first, second, alternative="less", zero_method="pratt", correction=False, method="approx")),
        (grouped, "mannwhitney", ["x"], {
            "mannwhitney_alternative": "less", "mannwhitney_continuity": False,
        }, stats.mannwhitneyu(first, second, alternative="less", use_continuity=False, method="asymptotic")),
        (grouped, "levene", ["x"], {"levene_center": "mean"}, stats.levene(first, second, center="mean")),
    ]
    for data, method, columns, settings, expected in tests:
        request = AnalysisConfig(method=method, features=columns, group="g", hyperparameters=settings)
        identifier = storage.save(method, data)["id"]
        assert check(identifier, request)["valid"]
        for result in (run(data, request), sql_analysis.run(identifier, request)):
            assert result["metrics"][0]["value"] == pytest.approx(expected.statistic)
            assert result["metrics"][1]["value"] == pytest.approx(expected.pvalue)
            if method == "mannwhitney":
                actual = result["applied_parameters"]["parameters"]
                assert (actual["first_group"], actual["second_group"]) == ("A", "B")


@pytest.mark.parametrize("method,settings", [
    ("kmeans", {"kmeans_algorithm": "elkan"}),
    ("pca", {"pca_solver": "full"}),
])
def test_incremental_fits_reject_only_inapplicable_nondefault_settings(tmp_path, monkeypatch, method, settings):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "incremental.sqlite")
    x = np.arange(100001, dtype=float)
    identifier = storage.save("incremental", pd.DataFrame({"x": x, "z": x % 137}))["id"]
    request = AnalysisConfig(method=method, features=["x", "z"], hyperparameters=settings)
    checked = check(identifier, request)
    assert not checked["valid"]
    assert any("non-streaming" in error for error in checked["errors"])
    with pytest.raises(HTTPException, match="non-streaming"):
        sql_analysis.run(identifier, request)
    sampled = request.model_copy(update={"execution_mode": "sample", "sample_size": 100})
    assert check(identifier, sampled)["valid"]
    assert sql_analysis.run(identifier, sampled)["used_rows"] == 100
