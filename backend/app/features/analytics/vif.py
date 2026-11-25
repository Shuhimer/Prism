"""Auxiliary predictor regressions on a shared complete-case cohort."""
import numpy as np
from fastapi import HTTPException


def run(complete, features, result):
    if len(complete) < 2:
        raise HTTPException(422, 'Variance inflation factors require at least two common finite observations.')

    values = complete.to_numpy(dtype=np.float64)
    # Scale by powers of two before differencing to avoid overflow, including
    # for opposite-signed values near Float64 limits. Shifting before taking the
    # mean preserves small variation around large offsets.
    exponents = np.frexp(np.max(np.abs(values), axis=0))[1]
    centered = np.ldexp(values, -exponents)
    centered -= centered[0].copy()
    centered -= centered.mean(axis=0)
    norms = np.linalg.norm(centered, axis=0)
    varying = norms > 0
    rows = [{'predictor': feature, 'vif': None, 'vif_status': 'constant'} for feature in features]

    if varying.any():
        # A single QR reduces further operations to the number of predictors.
        # Centering performs the same adjustment as including an intercept.
        reduced = np.linalg.qr(centered[:, varying] / norms[varying], mode='r')
        roundoff = np.finfo(reduced.dtype).eps * max(reduced.shape)
        for index, row_index in enumerate(np.flatnonzero(varying)):
            target = reduced[:, index]
            peers = np.delete(reduced, index, axis=1)
            basis, singular, _ = np.linalg.svd(peers, full_matrices=True)
            rank = int((singular > roundoff * singular.max(initial=1.)).sum())
            # Project directly onto the residual subspace. Subtracting R² from
            # one would lose precision when the residual fraction is small.
            residual = np.linalg.norm(basis[:, rank:].T @ target)
            if residual <= roundoff:
                rows[row_index].update(vif_status='unbounded')
            else:
                rows[row_index].update(vif=max(1., float((np.linalg.norm(target) / residual) ** 2)), vif_status='finite')

    result['tables'] = [{'title': 'Variance inflation factors (VIF)', 'columns': ['predictor', 'vif', 'vif_status'], 'rows': rows}]
    result['notes'] = [
        'Every factor uses the same rows with finite values in all selected predictor columns.',
        'Each factor is the inverse of the fraction of variation left unexplained when predicting that column from the others with a linear model and an intercept.',
        'Unbounded indicates linear dependence within numerical precision. A constant predictor has an undefined VIF.',
    ]
    if len(complete) <= np.count_nonzero(varying):
        result['notes'].append('The number of complete observations is no greater than the number of varying predictors. With an intercept, this forces linear dependence in the selected cohort.')
    return result
