"""Affine standard coordinates for new numeric models, preserving finite differences."""
from decimal import Decimal, localcontext
import numpy as np
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def standardize(values):
    """Return coordinates and exact declared affine inverse coefficients.

    Finite differences are formed before division. When opposite extremes make
    subtraction overflow, use a zero anchor and finite max-absolute prescale.
    Constant columns use original-unit centering and unit scale.
    """
    constant = np.all(values == values[0], axis=0)
    anchors = values[0].copy()
    with np.errstate(over='ignore', invalid='ignore'):
        residuals = values - anchors
    fallback = ~np.isfinite(residuals).all(axis=0)
    anchors[fallback] = 0.
    residuals[:, fallback] = values[:, fallback]
    prescale = np.max(np.abs(residuals), axis=0)
    prescale[prescale == 0] = 1
    scaler = StandardScaler()
    with threadpool_limits(limits=1):
        scaled = scaler.fit_transform(residuals / prescale)
    with localcontext() as ctx:
        ctx.prec = 80
        centers = [Decimal.from_float(float(values[0, j])) if constant[j] else
                   Decimal.from_float(float(prescale[j])).fma(Decimal.from_float(float(scaler.mean_[j])),
                       Decimal.from_float(float(anchors[j]))) for j in range(values.shape[1])]
        scales = [Decimal(1) if constant[j] else Decimal.from_float(float(scaler.scale_[j])) *
                  Decimal.from_float(float(prescale[j])) for j in range(values.shape[1])]
    return scaled, centers, scales, constant
