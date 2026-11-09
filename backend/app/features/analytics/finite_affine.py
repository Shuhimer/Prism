"""Keep finite affine outputs when intermediate Float64 products overflow."""
from decimal import Decimal, localcontext

import numpy as np


def dot(values, coefficients, intercept):
    """Ordinary NumPy fast path, exact finite-input fallback only for bad outputs.

    Prediction batches are bounded by callers. A genuinely unrepresentable
    result stays nonfinite for their existing explicit status/error handling.
    """
    x=np.asarray(values,dtype=float);c=np.asarray(coefficients,dtype=float)
    if x.ndim not in (1,2) or c.ndim not in (1,2):raise ValueError('Affine coordinates must be vectors or matrices.')
    single=x.ndim==1;single_output=c.ndim==1
    matrix=np.atleast_2d(x);weights=np.atleast_2d(c)
    if matrix.shape[1]!=weights.shape[1]:raise ValueError('Affine feature dimensions do not match.')
    bias=np.broadcast_to(np.asarray(intercept,dtype=float),(len(weights),))
    with np.errstate(over='ignore',invalid='ignore',under='ignore'):
        output=matrix@weights.T+bias
    for row,column in np.argwhere(~np.isfinite(output)):
        if not (np.isfinite(matrix[row]).all() and np.isfinite(weights[column]).all() and np.isfinite(bias[column])):
            continue
        with localcontext() as context:
            context.prec=1600
            value=Decimal.from_float(float(bias[column]))+sum(
                (Decimal.from_float(float(a))*Decimal.from_float(float(b)) for a,b in zip(matrix[row],weights[column])),Decimal(0))
        output[row,column]=float(value)
    if single and single_output:return output[0,0]
    if single:return output[0]
    if single_output:return output[:,0]
    return output
