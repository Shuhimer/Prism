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
        "regression": ["regression_selection", "regression_interactions", "regression_center_interactions"],
        "lasso": ["max_iter"],
        "elasticnet": ["max_iter", "l1_ratio"],
        "huber": ["max_iter", "epsilon"],
        "random_forest_regression": trees,
        "random_forest_classification": trees + ["class_weight"],
        "gradient_boosting_regression": boost,
        "gradient_boosting_classification": boost + ["class_weight"],
        "logistic_classification": ["max_iter", "class_weight", "logistic_solver", "logistic_tol"],
        "svr": [
            "svr_kernel",
            "gamma",
            "svr_epsilon",
            "svr_degree",
            "svr_coef0",
            "svr_max_iter",
        ],
        "pls_regression": ["components"],
        "pca": ["pca_components", "pca_solver", "seed"],
        "kmeans": ["kmeans_init", "max_iter", "kmeans_tol", "n_init", "kmeans_algorithm", "seed"],
        "isolation_forest": [
            "n_estimators",
            "seed",
            "iforest_max_samples",
            "iforest_max_features",
            "iforest_bootstrap",
        ],
        "dbscan": ["distance_metric", "neighbor_algorithm", "leaf_size"],
        "lof": ["neighbors", "distance_metric", "neighbor_algorithm", "leaf_size"],
        "mannwhitney": ["mannwhitney_alternative", "mannwhitney_continuity"],
        "wilcoxon": ["wilcoxon_alternative", "wilcoxon_zero_method", "wilcoxon_correction"],
        "levene": ["levene_center"],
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
        "onesample_t": ["null_mean","confidence_level"],
        "hotelling": ["null_mean","null_mean_by_feature"],
        "quantile_regression": ["alpha", "quantile"],
    }.items():
        controls[m]["settings"] = keys
    controls['hdbscan']['hyperparameters']=['hdbscan_min_cluster_size','hdbscan_min_samples','hdbscan_selection_method','hdbscan_allow_single_cluster','hdbscan_selection_epsilon','seed']
    controls['bootstrap_mean_ci']['hyperparameters']=['bootstrap_resamples','bootstrap_method','seed']
    controls['ttest']['settings']=['group','confidence_level']
    controls['paired_t']['settings']=['confidence_level']
    controls['bootstrap_mean_ci']['settings']=['confidence_level','observation_unit']
    controls['agglomerative_clustering']['hyperparameters']=['agglomerative_clusters','agglomerative_linkage','agglomerative_metric','seed']
    controls['seasonal_decompose']['hyperparameters']=['seasonal_period','seasonal_model','series_window_rows','series_grid','series_time_zone','seasonal_component_view']
    controls['seasonal_decompose']['settings']=['order_column']
    controls['seasonal_decompose']['display_only_hyperparameters']=['seasonal_component_view']
    controls['ks_2samp']['hyperparameters']=['ks_alternative','ks_p_method']
    controls['gaussian_mixture']['hyperparameters']=['mixture_components','covariance_type','reg_covar','mixture_init','gmm_n_init','mixture_tol','max_iter','seed']
    controls['fisher_exact']['settings']=['confidence_level']
    controls['mcnemar']['settings']=['positive_category']
    controls['binomial_test']['settings']=['positive_category','null_proportion','test_alternative','confidence_level']
    controls['sign_test']['settings']=['null_median','test_alternative','confidence_level']
    controls['chi_square_gof']['settings']=['gof_expected','gof_p_method','gof_resamples','gof_seed']
    controls['welch_anova']['settings']=['group','confidence_level','welch_contrasts','observation_unit']
    for method in ['logistic_classification','random_forest_classification','gradient_boosting_classification']:
        controls[method]['settings'].append('classification_positive_class')
    controls["ruptures"]["settings"] = ["change_points"]
    from .additional.catalog import METHODS,TARGETED,GROUPED,FORECASTS,CLASSIFIERS,SUPERVISED
    for method,spec in METHODS.items():
        settings=['algorithm_parameters']
        if method in TARGETED:settings.append('target')
        if method in GROUPED:settings.append('group')
        if method in FORECASTS:settings.append('order_column')
        if method in CLASSIFIERS:settings.append('classification_positive_class')
        if method in SUPERVISED:settings.append('observation_unit')
        if spec['family']=='optimization':settings+=['objective','integer_features','group']
        controls[method]={'hyperparameters':['series_grid','series_time_zone'] if method in FORECASTS else [],'settings':settings,'algorithm_parameters':spec['controls']}
    controls['poisson_regression']['settings'].append('confidence_level')
    return {
        "methods": controls,
        "schema": Hyperparameters.model_json_schema()["properties"],
        "notes": [
            "Only listed fields apply to a method. SVR degree applies to poly, coef0 to poly/sigmoid, gamma to nonlinear kernels.",
            "Batch KMeans/PCA use batch_hyperparameters. Ordinary-fit solver and algorithm options only apply to non-streaming fits.",
            "Neighbor-search leaf size applies to tree backends. PCA's random seed affects the randomized solver.",
            "One-component PCA uses a display-only zero strip for PC1; otherwise plots show PC1/PC2. All requested components remain in loadings and stored output.",
            "Applied estimator settings report actual fitted values, including CV-selected values.",
        ],
    }
