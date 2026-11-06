"""Bounded, data-only joint-input geometry; never prediction confidence.

A reference ellipsoid is a screening heuristic, not a density estimator. It can
miss holes/modes/nonlinear relations. Singular training geometry never certifies
an input as supported, but can identify departure from its observed subspace.
"""
import numpy as np

MAX_FEATURES = 20
METHOD = 'standardized_covariance_reference_v1'
NOTE = ('Joint-input diagnostics compare inputs with a bounded training-moment summary. '
        'The distance is not prediction confidence, a probability, an interval or a causal effect. '
        'Within-summary inputs may still be implausible in multimodal or nonlinear data.')


def unknown(reason, rows=None, features=None):
    return {'version': 1, 'method': METHOD, 'status': 'unknown', 'reason': reason,
            'training_rows': rows, 'feature_count': features}


def from_moments(rows, mean, covariance):
    p = len(mean)
    if p > MAX_FEATURES:
        return unknown('high_dimension', int(rows), p)
    if rows < max(30, 5*p):
        return unknown('insufficient_training_rows', int(rows), p)
    try:
        center = np.asarray(mean, dtype=float)
        cov = np.asarray(covariance, dtype=float)
        if not p or cov.shape != (p,p) or not np.isfinite(center).all() or not np.isfinite(cov).all():
            return unknown('invalid_moments', int(rows), p)
        diagonal = np.diag(cov)
        if (diagonal < 0).any():
            return unknown('invalid_moments', int(rows), p)
        scale = np.sqrt(diagonal)
        constant = scale == 0
        scale[constant] = 1.0
        correlation = cov / np.outer(scale, scale)
        eigenvalues, vectors = np.linalg.eigh((correlation + correlation.T)/2)
        tolerance = max(1.0, float(np.max(eigenvalues))) * max(1,p) * 1e-10
        if np.min(eigenvalues) < -tolerance:
            return unknown('invalid_moments', int(rows), p)
        active = eigenvalues > tolerance
        rank = int(active.sum())
        # A stated heuristic radius avoids implying calibrated probability.
        radius = max(3.0, np.sqrt(rank) + 2.0)
        return {'version': 1, 'method': METHOD, 'status': 'ready', 'training_rows': int(rows),
                'feature_count': p, 'rank': rank, 'mean': center.tolist(), 'scale': scale.tolist(),
                'constant': constant.tolist(), 'vectors': vectors.tolist(),
                'eigenvalues': np.maximum(eigenvalues,0).tolist(), 'active': active.tolist(),
                'radius': float(radius), 'null_tolerance': float(np.sqrt(tolerance)*10)}
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return unknown('invalid_moments', int(rows), p)


def summarize(values):
    x = np.asarray(values, dtype=float)
    if x.ndim != 2:
        return unknown('invalid_moments')
    n,p = x.shape
    if p > MAX_FEATURES or n < max(30,5*p):
        return unknown('high_dimension' if p>MAX_FEATURES else 'insufficient_training_rows',n,p)
    # Stable unit scaling before covariance, then reuse the common moment path.
    with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
        mean = x.mean(axis=0)
        deviations = x-mean
        magnitude = np.max(np.abs(deviations),axis=0)
        magnitude[magnitude==0] = 1
        scaled = deviations/magnitude
        covariance = np.atleast_2d(np.cov(scaled,rowvar=False,ddof=0))
        summary = from_moments(n, np.zeros(p), covariance)
        if summary['status']=='ready':
            summary['mean'] = mean.tolist()
            summary['scale'] = (np.asarray(summary['scale'])*magnitude).tolist()
            if not np.isfinite(summary['mean']).all() or not np.isfinite(summary['scale']).all():
                return unknown('invalid_moments',n,p)
        return summary


def diagnose(summary, values):
    if not summary:
        return unknown('not_recorded')
    result = {key: summary[key] for key in ('version','method','training_rows','feature_count','rank') if key in summary}
    if summary.get('status') != 'ready':
        return {**result,'status':'unknown','reason':summary.get('reason','invalid_moments')}
    try:
        with np.errstate(over='ignore',invalid='ignore',divide='ignore'):
            x = np.asarray(values,dtype=float)
            mean = np.asarray(summary['mean'])
            if x.shape != mean.shape or not np.isfinite(x).all():
                return {**result,'status':'unknown','reason':'invalid_input'}
            z = (x-mean)/summary['scale']
            constant = np.asarray(summary['constant'],dtype=bool)
            # Constant coordinates have no variance scale: any distinct input is outside.
            if np.any(x[constant] != mean[constant]):
                return {**result,'status':'outside','reason':'constant_feature_changed'}
            coordinates = np.asarray(summary['vectors']).T@z
            active = np.asarray(summary['active'],dtype=bool)
            null_distance = float(np.linalg.norm(coordinates[~active]))
            distance = float(np.sqrt(np.sum(coordinates[active]**2/np.asarray(summary['eigenvalues'])[active])))
        if not np.isfinite(distance) or not np.isfinite(null_distance):
            return {**result,'status':'unknown','reason':'numerical_overflow'}
        result.update(distance=distance,reference_radius=summary['radius'])
        if null_distance > summary['null_tolerance']:
            return {**result,'status':'outside','reason':'outside_training_subspace'}
        if distance > summary['radius']:
            return {**result,'status':'outside','reason':'outside_reference_radius'}
        if summary['rank'] < summary['feature_count']:
            return {**result,'status':'unknown','reason':'rank_deficient'}
        return {**result,'status':'within_summary','reason':'inside_reference_radius'}
    except (KeyError,TypeError,ValueError,FloatingPointError):
        return {**result,'status':'unknown','reason':'invalid_moments'}


def fields(diagnostic):
    """Flat cells survive table/CSV export and shared dashboard rendering."""
    return {'support_status': diagnostic['status'], 'support_reason': diagnostic.get('reason'),
            'support_distance': diagnostic.get('distance')}
