from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Hyperparameters(BaseModel):
    model_config = ConfigDict(extra='forbid')
    test_size: float = Field(.25, ge=.1, le=.4, allow_inf_nan=False)
    seed: int = Field(42, ge=0, le=2147483647)
    n_estimators: int = Field(100, ge=10, le=200)
    max_depth: int = Field(8, ge=1, le=12)
    min_samples_leaf: int = Field(2, ge=1, le=100)
    learning_rate: float = Field(.1, ge=.001, le=1, allow_inf_nan=False)
    max_iter: int = Field(100, ge=20, le=1000)
    l1_ratio: float = Field(.5, ge=0, le=1, allow_inf_nan=False)
    epsilon: float = Field(1.35, gt=1, le=3, allow_inf_nan=False)
    svr_epsilon: float = Field(.1, ge=0, le=10, allow_inf_nan=False)
    gamma: Literal['scale', 'auto'] = 'scale'
    components: int = Field(2, ge=1, le=10)
    neighbors: int = Field(20, ge=2, le=100)
    n_init: int = Field(10, ge=1, le=30)
    class_weight: Literal['none', 'balanced'] = 'none'
    lags: int = Field(12, ge=1, le=60)
    horizon: int = Field(12, ge=1, le=100)
    min_support: float = Field(.1, gt=0, le=1, allow_inf_nan=False)
    min_confidence: float = Field(.5, gt=0, le=1, allow_inf_nan=False)
    max_itemset: int = Field(2, ge=2, le=3)
    survival_time: float = Field(10, gt=0, allow_inf_nan=False)


class Tuning(BaseModel):
    model_config = ConfigDict(extra='forbid')
    enabled: bool = False
    folds: int = Field(3, ge=2, le=5)
    trials: int = Field(4, ge=2, le=8)
