"""Bounded numeric Gaussian-mixture fitting with explicit unit transformations."""
from decimal import Decimal, localcontext
import math
import warnings

import numpy as np
from fastapi import HTTPException
from sklearn.exceptions import ConvergenceWarning
from sklearn.mixture import GaussianMixture
from threadpoolctl import threadpool_limits

DISPLAY_LIMIT = 2000


def _reject(message):
    raise HTTPException(422, message)


def _number(value):
    """Represent unbounded original-unit arithmetic without misleading finite zeros."""
    result = float(value)
    if not math.isfinite(result):
        return None, "overflow"
    if result == 0 and value != 0:
        return None, "underflow"
    return result, "finite"


def _covariances(model, dimensions):
    if model.covariance_type == "full":
        return model.covariances_
    if model.covariance_type == "tied":
        return np.repeat(model.covariances_[None], model.n_components, axis=0)
    if model.covariance_type == "diag":
        return np.array([np.diag(row) for row in model.covariances_])
    return np.array([np.eye(dimensions) * value for value in model.covariances_])


def _parameter_count(components, dimensions, covariance_type):
    covariance = {"full": components * dimensions * (dimensions + 1) // 2,
                  "tied": dimensions * (dimensions + 1) // 2,
                  "diag": components * dimensions,
                  "spherical": components}[covariance_type]
    return covariance + components * dimensions + components - 1


def run(frame, request, features, result):
    from .gaussian_mixture_policy import options, validate

    resource_budget = validate(request, features)
    try:
        raw = frame[features].to_numpy(dtype=np.float64, na_value=np.nan)
    except (ValueError, TypeError, OverflowError) as exc:
        raise HTTPException(422, "Selected numeric features must be representable as finite Float64 values; rescale units first.") from exc
    valid = np.isfinite(raw).all(axis=1)
    values = raw[valid]
    n, dimensions = values.shape
    settings = options(request)
    components = settings["n_components"]
    if n < max(2, components):
        _reject(f"Gaussian mixture requires at least max(2, components) complete observations; {n} are available.")
    if n > resource_budget["row_budget"]:
        _reject("The selected fitting cohort exceeds this covariance/settings budget. Use automatic or explicit sample execution, or reduce components/features/starts/iterations.")
    if len(np.unique(values, axis=0)) < components:
        _reject("Component count cannot exceed distinct complete observations. A constant one-component baseline remains valid.")

    from .stable_coordinates import standardize
    standardized, centers, scales, constant = standardize(values)
    with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", ConvergenceWarning)
        if not np.isfinite(standardized).all():
            _reject("Standardization produced unrepresentable values; rescale the selected feature units.")
        try:
            model = GaussianMixture(**settings).fit(standardized)
            responsibilities = model.predict_proba(standardized)
            final_scores = model.score_samples(standardized)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
            raise HTTPException(422, "Mixture fitting failed for these observations/settings; review feature scaling, covariance regularization and component count.") from exc
    if (not np.isfinite(responsibilities).all() or not np.isfinite(final_scores).all()
            or not np.isfinite(model.means_).all() or not np.isfinite(model.weights_).all()
            or not np.isfinite(model.lower_bound_)):
        _reject("Mixture fitting produced nonfinite outputs; rescale features or increase covariance regularization.")

    covariance_z = _covariances(model, dimensions)
    if not np.isfinite(covariance_z).all():
        _reject("Mixture covariance is nonfinite; review scaling and regularization.")
    weights = model.weights_.astype(float).tolist()
    with localcontext() as context:
        context.prec = 50
        center_values, center_status = zip(*[_number(value) for value in centers])
        scale_values, scale_status = zip(*[_number(value) for value in scales])
        means_original, means_status = [], []
        for i in range(components):
            pairs = []
            for j in range(dimensions):
                term=scales[j]*Decimal.from_float(float(model.means_[i,j]))
                value=scales[j].fma(Decimal.from_float(float(model.means_[i,j])),centers[j])
                # Preserve the fitted affine parameter; do not substitute an
                # assignment/weighted descriptive mean for this EM parameter.
                resolution=Decimal.from_float(float(64*np.finfo(float).eps))*(abs(term)+abs(centers[j]))
                if term*centers[j]<0 and abs(value)<=resolution:
                    pairs.append((None,'unavailable_precision'))
                else:
                    pairs.append(_number(value))
            means_original.append([pair[0] for pair in pairs])
            means_status.append([pair[1] for pair in pairs])
        covariance_original, covariance_status = [], []
        for i in range(components):
            matrix, states = [], []
            for j in range(dimensions):
                pairs = [_number(Decimal(str(covariance_z[i, j, k])) * scales[j] * scales[k])
                         for k in range(dimensions)]
                matrix.append([pair[0] for pair in pairs])
                states.append([pair[1] for pair in pairs])
            covariance_original.append(matrix)
            covariance_status.append(states)

    log_likelihood = float(final_scores.sum())
    parameters = _parameter_count(components, dimensions, model.covariance_type)
    aic = float(-2 * log_likelihood + 2 * parameters)
    bic = float(-2 * log_likelihood + parameters * math.log(n))
    if not all(math.isfinite(value) for value in [log_likelihood, aic, bic]):
        _reject("Likelihood criteria overflowed numerical representation; rescale or reduce the fitting cohort.")
    maximum = responsibilities.max(axis=1)
    entropy = np.maximum(0., -np.sum(responsibilities * np.log(np.clip(responsibilities, np.finfo(float).tiny, 1)), axis=1))
    labels = responsibilities.argmax(axis=1)
    indices = np.linspace(0, n - 1, min(n, DISPLAY_LIMIT), dtype=int)
    membership = {"mean_max_responsibility": float(maximum.mean()), "mean_entropy": float(entropy.mean()),
                  "min_entropy": float(entropy.min()), "max_entropy": float(entropy.max())}
    model_receipt = {
        "features": list(features), "components": components, "covariance_type": model.covariance_type,
        "converged": bool(model.converged_), "n_iter": int(model.n_iter_),
        "lower_bound": float(model.lower_bound_), "log_likelihood": log_likelihood,
        "aic": aic, "bic": bic, "parameter_count": parameters,
        "likelihood_space": "standardized selected complete rows",
        "weights": weights, "means_original": means_original, "means_status": means_status,
        "raw_mean_precision_limited_count": sum(state=="unavailable_precision" for row in means_status for state in row),
        "covariances_original": covariance_original, "covariance_status": covariance_status,
        "scaler": {"center": list(center_values), "center_status": list(center_status),
                   "scale": list(scale_values), "scale_status": list(scale_status),
                   "constant_features": [feature for feature, flag in zip(features, constant) if flag],
                   "method": "StandardScaler with finite anchor differences before prescaling, zero-anchor overflow fallback; constant features use original-unit centering and unit scale"},
        "membership_summary": membership, "fitted_rows": n, "displayed_rows": len(indices),
        "projection_features": list(features[:2]), "resource_budget": resource_budget,
        "plot_coordinate_space": "standardized selected complete rows",
        "applied_parameters": settings,
    }
    notes = []
    if model_receipt["raw_mean_precision_limited_count"]:
        notes.append("Some fitted original-unit component means involve cancellation below the affine transform resolution and are unavailable_precision. Standardized fitted parameters remain valid; assigned or responsibility-weighted descriptive means are different statistics and are not substituted.")
    if not model.converged_ or any(issubclass(item.category, ConvergenceWarning) for item in captured):
        notes.append("Mixture fitting did not converge within the configured iterations. These are provisional exploratory parameters; increase iterations/starts or review the component/covariance settings.")
    if constant.any():
        notes.append("Constant features have no observed separation; their covariance depends on regularization. A one-component constant baseline does not discover groups.")
    numeric_states = [state for component in covariance_status for row in component for state in row]
    numeric_states += [state for row in means_status for state in row] + list(center_status) + list(scale_status)
    if any(state != "finite" for state in numeric_states):
        notes.append("Some original-unit means/scales/covariances overflow/underflow Float64 range or exceed affine-transform precision. Their null values carry explicit arithmetic status; standardized fitting and likelihood remain available.")
    notes.extend([
        "Responsibilities are fitted model membership, not calibrated confidence or validated class correctness. Component numbering is permutation-dependent.",
        "AIC/BIC and final log-likelihood use the same selected standardized complete-row cohort; compare only identical features, transforms and cohorts.",
        "The reported lower bound is an EM convergence diagnostic and need not equal the final score at nonconvergence.",
        "Displayed points use a bounded projection of the fitted standardized features; displayed-point reduction does not change the fitted cohort. Component means/covariances in the tables remain in original units.",
    ])
    fit_values = {"fitted_rows": n, "components": components, "features": dimensions,
                  "covariance_type": model.covariance_type, "converged": bool(model.converged_),
                  "iterations": int(model.n_iter_), "lower_bound": float(model.lower_bound_),
                  "log_likelihood": log_likelihood, "AIC": aic, "BIC": bic, "parameter_count": parameters}
    result.update(
        used_rows=n, dropped_rows=len(frame) - n, mixture_model=model_receipt,
        applied_parameters={"estimator": type(model).__name__, "parameters": settings},
        metrics=[{"label": "AIC (selected standardized cohort)", "value": aic},
                 {"label": "BIC (selected standardized cohort)", "value": bic},
                 {"label": "Mean membership entropy", "value": membership["mean_entropy"]}],
        tables=[
            {"title": "Mixture fit", "columns": list(fit_values), "rows": [fit_values]},
            {"title": "Component weights", "columns": ["component", "weight", "assigned_rows"],
             "rows": [{"component": i + 1, "weight": weights[i], "assigned_rows": int(np.count_nonzero(labels == i))}
                      for i in range(components)]},
            {"title": "Component means", "columns": ["component", "feature", "mean", "status"],
             "rows": [{"component": i + 1, "feature": feature, "mean": means_original[i][j], "status": means_status[i][j]}
                      for i in range(components) for j, feature in enumerate(features)]},
            {"title": "Component covariance", "columns": ["component", "row_feature", "column_feature", "covariance", "status"],
             "rows": [{"component": i + 1, "row_feature": features[j], "column_feature": features[k],
                       "covariance": covariance_original[i][j][k], "status": covariance_status[i][j][k]}
                      for i in range(components) for j in range(dimensions) for k in range(dimensions)]},
            {"title": "Scaling", "columns": ["feature", "center", "center_status", "scale", "scale_status", "constant"],
             "rows": [{"feature": feature, "center": center_values[j], "center_status": center_status[j],
                       "scale": scale_values[j], "scale_status": scale_status[j], "constant": bool(constant[j])}
                      for j, feature in enumerate(features)]},
        ],
        notes=notes + list(result.get("notes", [])),
        plot={"kind": "scatter", "x_label": f"{features[0]} (standardized)",
              "y_label": f"{features[1]} (standardized)" if dimensions > 1 else "Observation strip (one measured feature)",
              "coordinate_space": "standardized selected complete rows",
              "fitted_rows": n, "displayed_rows": len(indices), "projection_features": list(features[:2]),
              "data": [{"x": float(standardized[i, 0]), "y": float(standardized[i, 1]) if dimensions > 1 else 0.,
                        "group": f"Component {int(labels[i]) + 1}", "size": 1,
                        "max_responsibility": float(maximum[i]), "entropy": float(entropy[i])}
                       for i in indices]},
    )
    return result
