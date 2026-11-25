"""Common estimator options shared by analysis and persisted model training."""


def forest_options(h, classification=False):
    features = {
        "default": "sqrt" if classification else 1.0,
        "all": 1.0,
        "sqrt": "sqrt",
        "log2": "log2",
    }[h.forest_max_features]
    return {
        "n_estimators": h.n_estimators,
        "max_depth": h.max_depth,
        "min_samples_leaf": h.min_samples_leaf,
        "min_samples_split": h.min_samples_split,
        "max_features": features,
        "bootstrap": h.forest_bootstrap,
        "n_jobs": 1,
        "random_state": h.seed,
    }


def boosting_options(h):
    return {
        "max_iter": h.max_iter,
        "max_depth": h.max_depth,
        "min_samples_leaf": h.min_samples_leaf,
        "learning_rate": h.learning_rate,
        "max_leaf_nodes": h.max_leaf_nodes,
        "l2_regularization": h.l2_regularization,
        "random_state": h.seed,
    }


def svr_options(request):
    h = request.hyperparameters
    return {
        "C": request.alpha,
        "kernel": h.svr_kernel,
        "gamma": h.gamma,
        "epsilon": h.svr_epsilon,
        "degree": h.svr_degree,
        "coef0": h.svr_coef0,
        "cache_size": 128,
        "max_iter": h.svr_max_iter,
    }


def kmeans_options(request, batch=False):
    h = request.hyperparameters
    common = {"n_clusters": request.k, "random_state": h.seed, "init": h.kmeans_init}
    return (
        {**common, "batch_size": h.batch_size}
        if batch
        else {
            **common, "n_init": h.n_init, "max_iter": h.max_iter,
            "tol": h.kmeans_tol, "algorithm": h.kmeans_algorithm,
        }
    )


def isolation_options(request, n):
    h = request.hyperparameters
    return {
        "contamination": request.contamination,
        "random_state": h.seed,
        "n_estimators": h.n_estimators,
        "max_samples": min(h.iforest_max_samples, n),
        "bootstrap": h.iforest_bootstrap,
        "max_features": h.iforest_max_features,
        "n_jobs": 1,
    }


def neighbor_options(h):
    return {
        "metric": h.distance_metric, "algorithm": h.neighbor_algorithm,
        "leaf_size": h.leaf_size, "n_jobs": 1,
    }


def pca_options(h):
    return {"n_components": h.pca_components, "svd_solver": h.pca_solver, "random_state": h.seed}


def validate_incremental_options(request):
    from fastapi import HTTPException

    h = request.hyperparameters
    if request.method == "pca" and h.pca_solver != "auto":
        raise HTTPException(422, "The selected PCA solver requires a non-streaming fit. Select an explicit sample or use the automatic solver for incremental fitting.")
    if request.method == "kmeans" and h.kmeans_algorithm != "lloyd":
        raise HTTPException(422, "The selected KMeans algorithm requires a non-streaming fit. Select an explicit sample or use the default algorithm for incremental fitting.")


def record(result, model, batch=False, passes=1):
    if hasattr(model, "steps"):
        model = model.steps[-1][1]
    result["applied_parameters"] = {
        "estimator": type(model).__name__,
        "parameters": {
            k: v
            for k, v in model.get_params(deep=False).items()
            if v is None or isinstance(v, (str, int, float, bool))
        },
    }
    if batch:
        params = result["applied_parameters"]["parameters"]
        for key in ["n_init", "max_iter", "tol", "max_no_improvement"]:
            params.pop(key, None)
        result["applied_parameters"].update(execution="partial_fit", passes=passes)
    if hasattr(model, "support_vectors_"):
        params = result["applied_parameters"]["parameters"]
        if model.kernel == "linear":
            for key in ["gamma", "degree", "coef0"]:
                params.pop(key, None)
        elif model.kernel == "rbf":
            for key in ["degree", "coef0"]:
                params.pop(key, None)
        elif model.kernel == "sigmoid":
            params.pop("degree", None)
    if hasattr(model, "_gamma") and getattr(model, "kernel", None) != "linear":
        result["applied_parameters"]["parameters"]["effective_gamma"] = float(
            model._gamma
        )
    if hasattr(model, "_fit_svd_solver"):
        result["applied_parameters"]["parameters"]["effective_svd_solver"] = model._fit_svd_solver
    if type(model).__name__ == "KernelPCA":
        params = result["applied_parameters"]["parameters"]
        if model.kernel != "poly":
            params.pop("degree", None)
            params.pop("coef0", None)
        if model.kernel == "cosine":
            params.pop("gamma", None)
    return result


def validate(request, features):
    from fastapi import HTTPException

    h = request.hyperparameters
    if request.method=='regression':
        from .ols_terms import interaction_pairs
        interaction_pairs(len(features),h.regression_interactions)
    if request.method=='vif':
        if not 2 <= len(features) <= 30 or len(set(features)) != len(features):
            raise HTTPException(422, 'Select 2–30 distinct numeric predictor columns.')
        if request.persist_model or request.tuning.enabled or request.scenario or request.scenario_run_id:
            raise HTTPException(422, 'VIF requires predictor columns only and does not support tuning, scenarios, or model storage.')
    if request.method=='hdbscan':
        from .density_hierarchy_policy import validate as validate_density_hierarchy
        validate_density_hierarchy(request,features)
    if request.method=='bootstrap_mean_ci':
        from .bootstrap_policy import validate as validate_bootstrap
        validate_bootstrap(request,features)
    if request.method=='agglomerative_clustering':
        from .agglomerative_policy import validate as validate_agglomerative
        validate_agglomerative(request,features)
    if request.method=='ks_2samp':
        from .ks_two_sample_scope import validate_settings
        validate_settings(request,features)
    if request.method=='gaussian_mixture':
        from .gaussian_mixture_policy import validate as validate_mixture
        validate_mixture(request,features)
    if (
        request.method
        in {"gradient_boosting_classification", "gradient_boosting_regression"}
        and h.max_iter > 200
    ):
        raise HTTPException(
            422,
            "Gradient boosting supports at most 200 iterations. Reduce maximum iterations.",
        )
    if (
        request.method == "pls_regression"
        and h.components is not None
        and h.components > len(features)
    ):
        raise HTTPException(
            422, "PLS components cannot exceed the selected predictor count."
        )
    if request.method == "pca" and h.pca_components > len(features):
        raise HTTPException(
            422, "PCA components cannot exceed the selected feature count."
        )


def public_parameters(value):
    if not isinstance(value, dict):
        return None
    parameters = value.get("parameters", {})
    if not isinstance(parameters, dict):
        return None
    return {
        "estimator": str(value.get("estimator", ""))[:100],
        "parameters": {
            str(k): v
            for k, v in parameters.items()
            if v is None or type(v) in (str, int, float, bool)
        },
        **{
            k: value[k]
            for k in ["execution", "passes"]
            if k in value and type(value[k]) in (str, int)
        },
    }
