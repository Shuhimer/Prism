"""Discoverable controls; statistical inputs remain distinct from learned-model parameters."""

from .schema import Hyperparameters


def catalog():
    from .catalog import CATEGORIES

    split = ["test_size", "seed"]
    trees = [
        "n_estimators",
        "max_depth",
        "min_samples_leaf",
        "min_samples_split",
        "forest_max_features",
        "forest_bootstrap",
    ]
    boost = [
        "max_iter",
        "max_depth",
        "min_samples_leaf",
        "learning_rate",
        "max_leaf_nodes",
        "l2_regularization",
    ]
    controls = {
        m: {"hyperparameters": [], "settings": []}
        for c in CATEGORIES
        for m in c["methods"]
    }
    for m in [
        "regression",
        "regression_compare",
        "ridge",
        "lasso",
        "elasticnet",
        "huber",
        "quantile_regression",
        "random_forest_regression",
        "gradient_boosting_regression",
        "svr",
        "pls_regression",
        "logistic_classification",
        "random_forest_classification",
        "gradient_boosting_classification",
    ]:
        controls[m]["hyperparameters"] = list(split)
    for m in [
        "ridge",
        "lasso",
        "elasticnet",
        "huber",
        "quantile_regression",
        "svr",
        "regression_compare",
        "logistic_classification",
        "autoregression",
        "cox_ph",
    ]:
        controls[m]["settings"] = ["alpha"]
    extras = {
        "lasso": ["max_iter"],
        "elasticnet": ["max_iter", "l1_ratio"],
        "huber": ["max_iter", "epsilon"],
        "random_forest_regression": trees,
        "random_forest_classification": trees + ["class_weight"],
        "gradient_boosting_regression": boost,
        "gradient_boosting_classification": boost + ["class_weight"],
        "logistic_classification": ["max_iter", "class_weight"],
        "svr": [
            "svr_kernel",
            "gamma",
            "svr_epsilon",
            "svr_degree",
            "svr_coef0",
            "svr_max_iter",
        ],
        "pls_regression": ["components"],
        "pca": ["pca_components"],
        "kmeans": ["kmeans_init", "max_iter", "kmeans_tol", "n_init", "seed"],
        "isolation_forest": [
            "n_estimators",
            "seed",
            "iforest_max_samples",
            "iforest_max_features",
            "iforest_bootstrap",
        ],
        "dbscan": ["distance_metric", "leaf_size"],
        "lof": ["neighbors", "distance_metric", "leaf_size"],
        "autoregression": ["lags", "horizon", "test_size", "seed"],
        "association_rules": ["min_support", "min_confidence", "max_itemset"],
        "cox_ph": ["max_iter", "survival_time"],
    }
    for m, keys in extras.items():
        controls[m]["hyperparameters"] += keys
    controls["kmeans"]["batch_hyperparameters"] = [
        "kmeans_init",
        "seed",
        "batch_size",
        "kmeans_batch_passes",
    ]
    controls["pca"]["batch_hyperparameters"] = ["pca_components", "batch_size"]
    for m, keys in {
        "kmeans": ["k"],
        "dbscan": ["eps", "min_samples"],
        "lof": ["contamination"],
        "isolation_forest": ["contamination"],
        "correlation": ["correlation"],
        "onesample_t": ["null_mean"],
        "hotelling": ["null_mean"],
        "quantile_regression": ["alpha", "quantile"],
    }.items():
        controls[m]["settings"] = keys
    controls["ruptures"]["settings"] = ["change_points"]
    return {
        "methods": controls,
        "schema": Hyperparameters.model_json_schema()["properties"],
        "notes": [
            "Only listed fields apply to a method. SVR degree applies to poly, coef0 to poly/sigmoid, gamma to nonlinear kernels.",
            "Batch KMeans/PCA use batch_hyperparameters; partial_fit does not use Lloyd max_iter, n_init or tolerance.",
            "PCA plots show PC1/PC2; all requested components are retained in loadings and stored output.",
            "Applied estimator settings report actual fitted values, including CV-selected values.",
        ],
    }
