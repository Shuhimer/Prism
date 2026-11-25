from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field


class Hyperparameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hdbscan_min_cluster_size: int = Field(5,ge=2,le=2000)
    hdbscan_min_samples: int = Field(0,ge=0,le=2000)
    hdbscan_selection_method: Literal['eom','leaf'] = 'eom'
    hdbscan_allow_single_cluster: bool = False
    hdbscan_selection_epsilon: float = Field(0,ge=0,le=10,allow_inf_nan=False)
    bootstrap_resamples: int = Field(9999,ge=199,le=100000)
    bootstrap_method: Literal['percentile','basic'] = 'percentile'
    agglomerative_clusters: int = Field(3,ge=1,le=20)
    agglomerative_linkage: Literal['ward','complete','average','single'] = 'ward'
    agglomerative_metric: Literal['euclidean','manhattan','cosine'] = 'euclidean'
    series_window_rows: int = Field(100000,ge=2,le=100000)
    series_grid: Literal['auto','elapsed','calendar'] = 'auto'
    series_time_zone: str = Field('UTC',max_length=200)
    seasonal_period: int = Field(12,ge=2,le=10000)
    seasonal_model: Literal['additive','multiplicative'] = 'additive'
    seasonal_component_view: Literal['observed_trend','seasonal','residual'] = 'observed_trend'
    ks_alternative: Literal['two-sided','less','greater'] = 'two-sided'
    ks_p_method: Literal['auto','exact','asymp'] = 'auto'
    mannwhitney_alternative: Literal['two-sided','less','greater'] = Field(
        'two-sided', description='Directional tests compare the first group in ascending label order against the second.')
    mannwhitney_continuity: bool = True
    wilcoxon_alternative: Literal['two-sided','less','greater'] = Field(
        'two-sided', description='Directional tests use first selected column minus second selected column.')
    wilcoxon_zero_method: Literal['wilcox','pratt','zsplit'] = 'wilcox'
    wilcoxon_correction: bool = True
    levene_center: Literal['median','mean'] = 'median'
    mixture_components: int = Field(3,ge=1,le=8)
    covariance_type: Literal['diag','spherical','full','tied'] = 'diag'
    mixture_init: Literal['kmeans','k-means++','random','random_from_data'] = 'kmeans'
    reg_covar: float = Field(1e-6,gt=0,le=1,allow_inf_nan=False)
    gmm_n_init: int = Field(1,ge=1,le=5)
    mixture_tol: float = Field(.001,gt=0,le=.1,allow_inf_nan=False)
    test_size: float = Field(0.25, ge=0.1, le=0.4, allow_inf_nan=False)
    regression_selection: Literal['none', 'forward', 'backward', 'stepwise'] = Field(
        'none', description='Training-only BIC term selection. Stepwise considers additions and removals.')
    regression_interactions: bool = Field(
        False, description='Include all pairwise products for 2–8 predictors. An interaction requires both parent effects.')
    regression_center_interactions: bool = Field(
        False, description='When two-way interactions are enabled, subtract each training predictor mean before fitting main effects and forming products.')
    seed: int = Field(42, ge=0, le=2147483647)
    n_estimators: int = Field(100, ge=10, le=200)
    max_depth: int = Field(8, ge=1, le=12)
    min_samples_leaf: int = Field(2, ge=1, le=100)
    learning_rate: float = Field(0.1, ge=0.001, le=1, allow_inf_nan=False)
    max_iter: int = Field(100, ge=20, le=1000)
    l1_ratio: float = Field(0.5, ge=0, le=1, allow_inf_nan=False)
    epsilon: float = Field(1.35, gt=1, le=3, allow_inf_nan=False)
    svr_epsilon: float = Field(0.1, ge=0, le=10, allow_inf_nan=False)
    gamma: (
        Literal["scale", "auto"]
        | Annotated[float, Field(gt=0, le=100000, allow_inf_nan=False)]
    ) = "scale"
    svr_kernel: Literal["rbf", "linear", "poly", "sigmoid"] = "rbf"
    svr_max_iter: int = Field(10000, ge=100, le=50000)
    svr_degree: int = Field(3, ge=2, le=5)
    svr_coef0: float = Field(0, ge=-10, le=10, allow_inf_nan=False)
    min_samples_split: int = Field(2, ge=2, le=200)
    forest_max_features: Literal["default", "all", "sqrt", "log2"] = "default"
    forest_bootstrap: bool = True
    max_leaf_nodes: int = Field(31, ge=2, le=128)
    l2_regularization: float = Field(0, ge=0, le=100000, allow_inf_nan=False)
    pca_components: int = Field(2, ge=1, le=10)
    pca_solver: Literal["auto", "full", "covariance_eigh", "randomized"] = Field(
        "auto", description="SVD solver for ordinary PCA; large whole-source fits use IncrementalPCA.")
    kmeans_init: Literal["k-means++", "random"] = "k-means++"
    kmeans_algorithm: Literal["lloyd", "elkan"] = Field(
        "lloyd", description="Algorithm for ordinary KMeans; large whole-source fits use MiniBatchKMeans.")
    kmeans_tol: float = Field(0.0001, gt=0, le=0.1, allow_inf_nan=False)
    batch_size: int = Field(8192, ge=128, le=32768)
    kmeans_batch_passes: int = Field(1, ge=1, le=10)
    iforest_max_samples: int = Field(256, ge=2, le=100000)
    iforest_max_features: float = Field(1.0, gt=0, le=1, allow_inf_nan=False)
    iforest_bootstrap: bool = False
    distance_metric: Literal["euclidean", "manhattan", "chebyshev"] = "euclidean"
    neighbor_algorithm: Literal["auto", "ball_tree", "kd_tree", "brute"] = Field(
        "auto", description="Neighbor-search backend. Leaf size applies to tree search.")
    leaf_size: int = Field(30, ge=10, le=100)
    components: int | None = Field(
        None,
        ge=1,
        le=10,
        description="PLS components; null chooses min(2, predictor count).",
    )
    neighbors: int = Field(20, ge=2, le=100)
    n_init: int = Field(10, ge=1, le=30)
    class_weight: Literal["none", "balanced"] = "none"
    logistic_solver: Literal["lbfgs", "newton-cg"] = "lbfgs"
    logistic_tol: float = Field(1e-4, ge=1e-8, le=0.1, allow_inf_nan=False)
    lags: int = Field(12, ge=1, le=60)
    horizon: int = Field(12, ge=1, le=100)
    min_support: float = Field(0.1, gt=0, le=1, allow_inf_nan=False)
    min_confidence: float = Field(0.5, gt=0, le=1, allow_inf_nan=False)
    max_itemset: int = Field(2, ge=2, le=3)
    survival_time: float = Field(10, gt=0, allow_inf_nan=False)


class Tuning(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    folds: int = Field(3, ge=2, le=5)
    trials: int = Field(4, ge=2, le=8)
