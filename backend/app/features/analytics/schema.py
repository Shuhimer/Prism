from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field


class Hyperparameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    test_size: float = Field(0.25, ge=0.1, le=0.4, allow_inf_nan=False)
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
    pca_components: int = Field(2, ge=2, le=10)
    kmeans_init: Literal["k-means++", "random"] = "k-means++"
    kmeans_tol: float = Field(0.0001, gt=0, le=0.1, allow_inf_nan=False)
    batch_size: int = Field(8192, ge=128, le=32768)
    kmeans_batch_passes: int = Field(1, ge=1, le=10)
    iforest_max_samples: int = Field(256, ge=2, le=100000)
    iforest_max_features: float = Field(1.0, gt=0, le=1, allow_inf_nan=False)
    iforest_bootstrap: bool = False
    distance_metric: Literal["euclidean", "manhattan", "chebyshev"] = "euclidean"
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
