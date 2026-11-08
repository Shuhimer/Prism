"""Independent numeric/scientific checks for fitted Gaussian mixtures."""
import numpy as np
import pandas as pd
import pytest
from scipy.optimize import linear_sum_assignment
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import gaussian_mixture


def request(**updates):
    values = {"method": "gaussian_mixture", "features": ["a", "b", "c"], "execution_mode": "exact",
              "hyperparameters": {"mixture_components": 2, "covariance_type": "diag", "gmm_n_init": 1,
                                  "reg_covar": 1e-6, "mixture_tol": .001, "max_iter": 100, "seed": 42}}
    for key, value in updates.items():
        if key == "hyperparameters":
            values[key].update(value)
        else:
            values[key] = value
    return AnalysisConfig(**values)


def data():
    rng = np.random.default_rng(54)
    values = np.r_[rng.normal([-2, 1, 0], [.5, .4, .7], (100, 3)),
                   rng.normal([2, -1, 1], [.7, .6, .8], (100, 3))]
    return pd.DataFrame(values * [1000, .01, 5] + [5000, 1, -3], columns=["a", "b", "c"])


def execute(frame, spec):
    result = {"method": spec.method, "parameters": spec.model_dump(), "source_rows": len(frame),
              "used_rows": None, "dropped_rows": None, "metrics": [], "tables": [], "plot": None, "notes": []}
    return gaussian_mixture.run(frame, spec, spec.features, result)


def covariance_matrices(model, d):
    if model.covariance_type == "full":
        return model.covariances_
    if model.covariance_type == "tied":
        return np.repeat(model.covariances_[None], model.n_components, axis=0)
    if model.covariance_type == "diag":
        return np.array([np.diag(row) for row in model.covariances_])
    return np.array([np.eye(d) * value for value in model.covariances_])


@pytest.mark.parametrize("kind", ["diag", "spherical", "full", "tied"])
def test_independent_sklearn_fit_final_likelihood_and_raw_covariance(kind):
    frame = data()
    spec = request(hyperparameters={"covariance_type": kind})
    result = execute(frame, spec)
    receipt = result["mixture_model"]
    scaler = StandardScaler()
    standardized = scaler.fit_transform(frame)
    with threadpool_limits(limits=1):
        expected = GaussianMixture(n_components=2, covariance_type=kind, reg_covar=1e-6,
                                  n_init=1, max_iter=100, tol=.001, random_state=42).fit(standardized)
        responsibilities = expected.predict_proba(standardized)
        log_likelihood = expected.score_samples(standardized).sum()
    means = np.array(receipt["means_original"])
    raw_expected = scaler.inverse_transform(expected.means_)
    row, col = linear_sum_assignment(((means[:, None] - raw_expected[None]) ** 2).sum(axis=2))
    assert means[row] == pytest.approx(raw_expected[col], rel=1e-6, abs=1e-8)
    assert np.array(receipt["weights"])[row] == pytest.approx(expected.weights_[col], abs=1e-7)
    expected_cov = covariance_matrices(expected, 3) * scaler.scale_[None, :, None] * scaler.scale_[None, None, :]
    assert np.array(receipt["covariances_original"])[row] == pytest.approx(expected_cov[col], rel=1e-6, abs=1e-8)
    q = {"full": 2*3*4/2+2*3+1, "tied": 3*4/2+2*3+1,
         "diag": 2*2*3+1, "spherical": 2+2*3+1}[kind]
    assert receipt["log_likelihood"] == pytest.approx(log_likelihood, abs=1e-5)
    assert receipt["aic"] == pytest.approx(-2*log_likelihood+2*q, abs=1e-5)
    assert receipt["bic"] == pytest.approx(-2*log_likelihood+q*np.log(len(frame)), abs=1e-5)
    assert receipt["parameter_count"] == q
    assert responsibilities.sum(axis=1) == pytest.approx(np.ones(len(frame)), abs=1e-12)
    assert sum(receipt["weights"]) == pytest.approx(1)
    expected_entropy = -np.sum(responsibilities * np.log(np.clip(responsibilities, np.finfo(float).tiny, 1)), axis=1)
    assert receipt["membership_summary"]["mean_entropy"] == pytest.approx(expected_entropy.mean(), abs=1e-7)
    assert receipt["membership_summary"]["mean_max_responsibility"] == pytest.approx(responsibilities.max(axis=1).mean(), abs=1e-7)
    assert 0 <= receipt["membership_summary"]["mean_entropy"] <= np.log(2)
    assert receipt["likelihood_space"] == "standardized selected complete rows"


def test_one_dimensional_one_component_constant_baseline_is_not_confidence():
    frame = pd.DataFrame({"a": [7.] * 10})
    result = execute(frame, request(features=["a"], hyperparameters={"mixture_components": 1}))
    receipt = result["mixture_model"]
    assert receipt["components"] == 1 and receipt["weights"] == [1.]
    assert receipt["means_original"] == [[7.]]
    assert receipt["scaler"]["constant_features"] == ["a"]
    assert receipt["membership_summary"]["mean_max_responsibility"] == 1
    assert receipt["membership_summary"]["mean_entropy"] == 0
    assert any("constant" in note.lower() for note in result["notes"])
    assert any("confidence" in note.lower() for note in result["notes"])
    assert result["plot"]["y_label"].lower().startswith("observation strip")
    assert all(point["y"] == 0 for point in result["plot"]["data"])


def test_spherical_raw_units_are_not_falsely_isotropic():
    result = execute(data(), request(hyperparameters={"covariance_type": "spherical"}))
    covariance = np.array(result["mixture_model"]["covariances_original"])
    assert covariance[:, 0, 0].min() > covariance[:, 1, 1].max() * 1e6
    assert covariance[:, 0, 1] == pytest.approx(np.zeros(2))


def test_nonconvergence_is_visible_and_final_aic_uses_final_score():
    rng = np.random.default_rng(3)
    frame = pd.DataFrame(rng.normal(size=(600, 3)), columns=["a", "b", "c"])
    result = execute(frame, request(hyperparameters={"mixture_components": 6, "covariance_type": "full",
                                                    "mixture_tol": 1e-12, "max_iter": 20}))
    assert result["mixture_model"]["converged"] is False
    assert result["mixture_model"]["n_iter"] == 20
    assert "converg" in result["notes"][0].lower()
    assert result["mixture_model"]["aic"] == pytest.approx(
        -2*result["mixture_model"]["log_likelihood"] + 2*result["mixture_model"]["parameter_count"])


def test_extreme_finite_inputs_fit_without_scaler_overflow_and_covariance_status():
    frame = pd.DataFrame({"a": [-1e308, -8e307, 8e307, 1e308] * 10})
    result = execute(frame, request(features=["a"]))
    receipt = result["mixture_model"]
    assert np.isfinite(np.array(receipt["means_original"])).all()
    assert np.isfinite(receipt["aic"]) and np.isfinite(receipt["bic"])
    assert all(value[0][0] is None for value in receipt["covariances_original"])
    assert all(value[0][0] == "overflow" for value in receipt["covariance_status"])
    assert any("overflow" in note.lower() for note in result["notes"])
    assert receipt["plot_coordinate_space"] == "standardized selected complete rows"
    assert all(abs(point["x"]) < 2 for point in result["plot"]["data"])
    assert "standardized" in result["plot"]["x_label"]


def test_complete_rows_near_singular_model_and_display_cap():
    rng = np.random.default_rng(12)
    x = rng.normal(size=2300)
    frame = pd.DataFrame({"a": x, "b": 2*x, "c": 1.})
    frame.loc[0, "a"] = np.inf
    frame.loc[1, "b"] = np.nan
    result = execute(frame, request(hyperparameters={"covariance_type": "full"}))
    assert result["used_rows"] == 2298 and result["dropped_rows"] == 2
    assert result["mixture_model"]["fitted_rows"] == 2298
    assert result["mixture_model"]["displayed_rows"] == len(result["plot"]["data"]) <= 2000
    assert result["mixture_model"]["scaler"]["constant_features"] == ["c"]
    assert all(value == "finite" for component in result["mixture_model"]["covariance_status"]
               for row in component for value in row)


def test_invalid_distinct_observations_and_prediction_options():
    with pytest.raises(HTTPException):
        execute(pd.DataFrame({"a": [1., 1., 1.]}), request(features=["a"]))
    with pytest.raises(HTTPException):
        execute(data(), request(persist_model=True))
    spec = request()
    spec.tuning.enabled = True
    with pytest.raises(HTTPException):
        execute(data(), spec)


@pytest.mark.parametrize("engine", ["duckdb", "polars"])
def test_public_frame_sql_preflight_and_filtered_numeric_cohort(tmp_path, monkeypatch, engine):
    from app import analysis, sql_analysis, storage
    from app.features.analytics.preflight import check
    from app.query_models import CrossFilter
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "mixture.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE", engine)
    monkeypatch.delenv("DATA_VIZ_MODE", raising=False)
    frame = data()
    frame["cohort"] = ["first"] * 100 + ["second"] * 100
    frame["unused"] = None
    frame.loc[0, "a"] = np.nan
    frame.loc[1, "b"] = np.inf
    dataset = storage.save("Numeric mixture", frame)
    config = request(execution_mode="auto", target="unused", group="unused", order_column="unused")
    with monkeypatch.context() as context:
        context.setattr(gaussian_mixture, "run", lambda *args: (_ for _ in ()).throw(AssertionError("preflight fitted")))
        checked = check(dataset["id"], config)
    assert checked["valid"] and checked["valid_rows"] == 198
    result = sql_analysis.run(dataset["id"], config)
    direct = analysis.run(frame, config)
    assert result["used_rows"] == direct["used_rows"] == 198
    assert result["mixture_model"]["bic"] == pytest.approx(direct["mixture_model"]["bic"], abs=1e-5)
    assert result["automatic_selection"]["excluded_invalid_rows"] == 2
    assert result["mixture_model"]["resource_budget"]["row_budget"] == checked["scope"]["valid_limit"]
    filtered = sql_analysis.run(dataset["id"], config, [CrossFilter(column="cohort", operator="in", values=["second"])])
    assert filtered["source_rows"] == filtered["used_rows"] == 100
    constant = storage.save("One constant baseline", pd.DataFrame({"a": [7.] * 10}))
    config = request(features=["a"], hyperparameters={"mixture_components": 1})
    assert check(constant["id"], config)["valid"]
    assert sql_analysis.run(constant["id"], config)["mixture_model"]["weights"] == [1.]


def test_public_auto_fit_budget_and_display_cohort_are_distinct():
    from app import analysis
    frame = pd.concat([data()] * 100, ignore_index=True)
    result = analysis.run(frame, request(execution_mode="auto"))
    assert result["source_rows"] == 20000
    assert result["used_rows"] == result["mixture_model"]["fitted_rows"] == 10000
    assert result["automatic_selection"]["selected_rows"] == 10000
    assert result["automatic_selection"]["eligible_rows"] == 20000
    assert result["mixture_model"]["displayed_rows"] == 2000


@pytest.mark.parametrize("kind", ["spherical", "full"])
def test_constant_feature_actual_affine_transform_and_raw_covariance(kind):
    variable = np.random.default_rng(23).normal(30, 4, size=80)
    covariance_at_values = []
    for constant_value in [7., 14.]:
        frame = pd.DataFrame({"a": variable, "b": constant_value})
        config = request(features=["a", "b"], hyperparameters={"mixture_components": 1, "covariance_type": kind})
        result = execute(frame, config)
        receipt = result["mixture_model"]
        assert receipt["scaler"]["center"][1] == constant_value
        assert receipt["scaler"]["scale"][1] == 1
        standardized = (frame.to_numpy() - np.array(receipt["scaler"]["center"])) / np.array(receipt["scaler"]["scale"])
        assert standardized[:, 1] == pytest.approx(np.zeros(len(frame)))
        with threadpool_limits(limits=1):
            reference = GaussianMixture(n_components=1, covariance_type=kind, reg_covar=1e-6,
                                        n_init=1, max_iter=100, tol=.001, random_state=42).fit(standardized)
        expected_cov = covariance_matrices(reference, 2) * np.array(receipt["scaler"]["scale"])[None, :, None] * np.array(receipt["scaler"]["scale"])[None, None, :]
        assert np.array(receipt["covariances_original"]) == pytest.approx(expected_cov, abs=1e-10)
        for point in result["plot"]["data"]:
            assert point["y"] == 0
        covariance_at_values.append(receipt["covariances_original"][0][1][1])
    assert covariance_at_values[0] == covariance_at_values[1]



@pytest.mark.parametrize('kind',['diag','full','tied','spherical'])
def test_exact_large_translation_preserves_all_covariance_geometry(kind):
    from app.features.analytics.stable_coordinates import standardize
    from decimal import Decimal
    values=np.array([[0.,0.],[2.,1.],[4.,0.],[6.,1.]])
    shifted=values+np.array([1e16,0.])
    z,centers,scales,constant=standardize(shifted)
    assert z==pytest.approx(StandardScaler().fit_transform(values),abs=1e-14)
    assert centers[0]==Decimal(10000000000000003)
    receipts=[]
    for data_values in [values,shifted]:
        frame=pd.DataFrame(data_values,columns=['a','b'])
        spec=request(features=['a','b'],hyperparameters={'mixture_components':1,'covariance_type':kind})
        receipt=execute(frame,spec)['mixture_model']
        receipts.append(receipt)
        cov=np.array(receipt['covariances_original'][0])
        assert np.diag(cov)==pytest.approx([5.000005,.25000025],rel=1e-12)
        assert cov[0,1]==pytest.approx(.5 if kind in ['full','tied'] else 0,abs=1e-14)
    assert receipts[0]['covariances_original']==pytest.approx(np.array(receipts[1]['covariances_original']),rel=1e-12)
    # A fitted EM mean near zero can round either side of the half-ULP
    # original-unit tie; the affine center itself is tested exactly above.
    assert receipts[1]['means_original'][0][0]==pytest.approx(float(10000000000000003),abs=2,rel=0)


def test_cancelled_fitted_original_mean_is_qualified_not_replaced_with_descriptive_mean():
    frame=pd.DataFrame({'a':[1e16,1.,1.,1.,1.]})
    result=execute(frame,request(features=['a'],hyperparameters={'mixture_components':2}))
    receipt=result['mixture_model']
    assert receipt['raw_mean_precision_limited_count']>=1
    limited=[row for row in result['tables'][2]['rows'] if row['status']=='unavailable_precision']
    assert limited and all(row['mean'] is None for row in limited)
    assert any('different statistics' in note for note in result['notes'])
