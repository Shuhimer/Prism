"""Actual estimator binding, safe scenarios and persisted multi-component outputs."""

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage, sql_analysis, models, execution
from app.analysis import AnalysisConfig, run
from app.features.analytics import supervised
from app.features.analytics.simulation import predict
from app.features.analytics.preflight import check
from app.query_models import TableQuery


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "params.sqlite")
    rng = np.random.default_rng(42)
    n = 240
    x = rng.normal(size=n)
    z = rng.normal(size=n)
    w = rng.normal(size=n)
    data = pd.DataFrame(
        {
            "x": x,
            "z": z,
            "w": w,
            "y": x * 2 - z * 0.5 + w * 0.1 + rng.normal(0, 0.1, n),
            "class": np.where(x > 0, "yes", "no"),
        }
    )
    return storage.save("parameters", data), data


@pytest.mark.parametrize(
    "method,options,expected",
    [
        (
            "random_forest_regression",
            {
                "forest_max_features": "log2",
                "forest_bootstrap": False,
                "min_samples_split": 6,
            },
            {"max_features": "log2", "bootstrap": False, "min_samples_split": 6},
        ),
        (
            "random_forest_classification",
            {
                "forest_max_features": "all",
                "forest_bootstrap": False,
                "min_samples_split": 8,
            },
            {"max_features": 1.0, "bootstrap": False, "min_samples_split": 8},
        ),
        (
            "gradient_boosting_regression",
            {
                "learning_rate": 0.17,
                "max_iter": 25,
                "max_leaf_nodes": 7,
                "l2_regularization": 0.4,
            },
            {
                "learning_rate": 0.17,
                "max_iter": 25,
                "max_leaf_nodes": 7,
                "l2_regularization": 0.4,
            },
        ),
        (
            "gradient_boosting_classification",
            {
                "learning_rate": 0.07,
                "max_iter": 30,
                "max_leaf_nodes": 9,
                "l2_regularization": 1.2,
            },
            {
                "learning_rate": 0.07,
                "max_iter": 30,
                "max_leaf_nodes": 9,
                "l2_regularization": 1.2,
            },
        ),
        (
            "kmeans",
            {"kmeans_init": "random", "kmeans_tol": 0.003, "n_init": 3, "max_iter": 60},
            {"init": "random", "tol": 0.003, "n_init": 3, "max_iter": 60},
        ),
        (
            "dbscan",
            {"distance_metric": "manhattan", "leaf_size": 45},
            {"metric": "manhattan", "leaf_size": 45},
        ),
        (
            "lof",
            {"distance_metric": "chebyshev", "leaf_size": 50, "neighbors": 12},
            {"metric": "chebyshev", "leaf_size": 50, "n_neighbors": 12},
        ),
        (
            "isolation_forest",
            {
                "iforest_max_samples": 32,
                "iforest_bootstrap": True,
                "iforest_max_features": 0.7,
            },
            {"max_samples": 32, "bootstrap": True, "max_features": 0.7},
        ),
    ],
)
def test_ui_parameter_names_reach_real_estimators(source, method, options, expected):
    profile, _ = source
    request = AnalysisConfig(
        method=method,
        features=["x", "z", "w"],
        target="class" if method.endswith("classification") else "y",
        observation_unit="independent",
        hyperparameters={"n_estimators": 10, **options},
    )
    assert check(profile["id"], request)["valid"]
    result = sql_analysis.run(profile["id"], request)
    actual = result["applied_parameters"]["parameters"]
    assert {k: actual[k] for k in expected} == expected
    if method in {"isolation_forest", "kmeans", "dbscan"}:
        stored = sql_analysis.run(
            profile["id"], request.model_copy(update={"persist_model": True})
        )
        assert models.get(stored["model_id"])["artifact"]["method"] == method


@pytest.mark.parametrize("kernel", ["rbf", "linear", "poly", "sigmoid"])
def test_changed_svr_kernel_retains_exact_portable_prediction_parity(
    source, monkeypatch, kernel
):
    _, data = source
    captured = {}
    original = supervised.fit

    def capture(*args, **kwargs):
        model = original(*args, **kwargs)
        captured["model"] = model
        return model

    monkeypatch.setattr(supervised, "fit", capture)
    request = AnalysisConfig(
        method="svr",
        features=["x", "z"],
        target="y",
        observation_unit="independent",
        hyperparameters={
            "svr_kernel": kernel,
            "gamma": 0.3,
            "svr_degree": 2,
            "svr_coef0": 0.2,
            "svr_max_iter": 5000,
        },
    )
    result = run(data, request)
    assert result["applied_parameters"]["parameters"]["kernel"] == kernel
    assert result["simulation"]["kernel"] == kernel
    for i in [0, 13, 150]:
        values = data[["x", "z"]].iloc[[i]]
        assert predict(result["simulation"], values.iloc[0].tolist())[
            "prediction"
        ] == pytest.approx(captured["model"].predict(values)[0], abs=1e-9)


def test_three_component_pca_persists_all_outputs_and_loadings(source):
    profile, _ = source
    request = AnalysisConfig(
        method="pca",
        features=["x", "z", "w"],
        persist_model=True,
        hyperparameters={"pca_components": 3},
    )
    assert check(profile["id"], request)["valid"]
    result = sql_analysis.run(profile["id"], request)
    assert result["applied_parameters"]["parameters"]["n_components"] == 3
    assert result["tables"][0]["columns"] == ["feature", "PC1", "PC2", "PC3"]
    assert len(result["metrics"]) == 3
    saved = models.get(result["model_id"])
    assert len(saved["artifact"]["parameters"]["components"]) == 3
    output = execution.query(result["output_dataset_id"], TableQuery(limit=5))
    assert "analysis_PC3" in output["columns"]
    predicted = models.predict(result["model_id"], profile["id"])
    assert storage.get(predicted["id"])["rows"] == 240


@pytest.mark.parametrize(
    "method,hyperparameters",
    [
        ("pca", {"pca_components": 3}),
        ("pls_regression", {"components": 3}),
        ("gradient_boosting_regression", {"max_iter": 300}),
    ],
)
def test_impossible_model_settings_are_explained_before_execution(
    source, method, hyperparameters
):
    profile, data = source
    request = AnalysisConfig(
        method=method, features=["x", "z"], target="y", hyperparameters=hyperparameters
    )
    result = check(profile["id"], request)
    assert not result["valid"] and result["errors"]
    with pytest.raises(HTTPException):
        run(data, request)


@pytest.mark.parametrize("method", ["kmeans", "pca"])
def test_custom_batch_settings_retain_every_row_and_tail(tmp_path, monkeypatch, method):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "batches.sqlite")
    n = 100001
    rng = np.random.default_rng(6)
    source = storage.save(
        "batch parameters",
        pd.DataFrame(rng.normal(size=(n, 3)), columns=["x", "z", "w"]),
    )
    request = AnalysisConfig(
        method=method,
        features=["x", "z", "w"],
        hyperparameters={
            "batch_size": 512,
            "kmeans_batch_passes": 2,
            "kmeans_init": "random",
            "pca_components": 3,
        },
    )
    result = sql_analysis.run(source["id"], request)
    assert result["used_rows"] == n
    assert result["training_rows"] == n * (2 if method == "kmeans" else 1)
    applied = result["applied_parameters"]
    assert (
        applied["execution"] == "partial_fit"
        and applied["parameters"]["batch_size"] == 512
    )
    assert (
        "n_init" not in applied["parameters"]
        and "max_iter" not in applied["parameters"]
    )
    if method == "pca":
        assert len(result["metrics"]) == 3
    saved = models.train(source["id"], request)
    assert saved["model_training"]["used_rows"] == n


def test_parameter_catalog_matches_typed_schema():
    from app.features.analytics.parameters import catalog
    from app.features.analytics.catalog import CATEGORIES

    value = catalog()
    assert set(value["methods"]) == {m for c in CATEGORIES for m in c["methods"]}
    for model in value["methods"].values():
        assert all(
            k in value["schema"]
            for k in model["hyperparameters"] + model.get("batch_hyperparameters", [])
        )


def test_custom_isolation_bootstrap_and_feature_fraction_match_native_scores(
    source, monkeypatch
):
    import sklearn.ensemble

    profile, data = source
    captured = {}
    original = sklearn.ensemble.IsolationForest.fit

    def capture(self, *args, **kwargs):
        value = original(self, *args, **kwargs)
        captured["model"] = self
        return value

    monkeypatch.setattr(sklearn.ensemble.IsolationForest, "fit", capture)
    request = AnalysisConfig(
        method="isolation_forest",
        features=["x", "z", "w"],
        hyperparameters={
            "n_estimators": 10,
            "iforest_max_samples": 32,
            "iforest_max_features": 0.7,
            "iforest_bootstrap": True,
        },
    )
    trained = models.train(profile["id"], request)
    artifact = models.get(trained["model_id"])["artifact"]
    values = data[["x", "z", "w"]].iloc[:5].to_numpy()
    params=artifact['parameters']
    training=data[['x','z','w']].to_numpy()
    conditioning=params['preconditioning']
    assert conditioning['anchor']==pytest.approx(training.min(axis=0))
    assert conditioning['prescale']==pytest.approx(training.max(axis=0)-training.min(axis=0))
    stage=(training-conditioning['anchor'])/conditioning['prescale']
    assert params['mean']==pytest.approx(stage.mean(axis=0))
    assert params['scale']==pytest.approx(stage.std(axis=0))
    standardized=((values-conditioning['anchor'])/conditioning['prescale']-params['mean'])/params['scale']
    expected = captured["model"].score_samples(standardized)
    assert models.infer(artifact, values)["anomaly_score"] == pytest.approx(
        expected, abs=1e-12
    )
