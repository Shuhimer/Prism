"""Deterministic hierarchical subset selection using training-only OLS moments."""
from itertools import combinations
import math

import numpy as np
from fastapi import HTTPException


MAX_INTERACTION_PREDICTORS = 8
MAX_BASELINE_DESIGN_CHECK_PREDICTORS = 8
MAX_CANDIDATE_MODELS = 2048
MAX_ACCEPTED_STEPS = 64
RANK_TOLERANCE = 1e-14
COLLINEARITY_CONDITION = 30


def configured(h):
    return h is not None and (h.regression_interactions or h.regression_selection != 'none')


def interaction_pairs(count, enabled):
    if not enabled:
        return []
    if not 2 <= count <= MAX_INTERACTION_PREDICTORS:
        raise HTTPException(422, f'Two-way interactions require 2–{MAX_INTERACTION_PREDICTORS} numeric predictors.')
    return list(combinations(range(count), 2))


def required_rows(count, h, minimum=5):
    return max(minimum, count + len(interaction_pairs(count, h.regression_interactions)) + 2)


def term_labels(features, pairs):
    return [*features, *(f'{features[i]} × {features[j]}' for i, j in pairs)]


def standardized_covariance(covariance):
    std = np.sqrt(np.maximum(np.diag(covariance), 0))
    safe_std = np.where(std > 0, std, 1)
    correlation = (covariance / safe_std[:, None]) / safe_std[None, :]
    return (correlation + correlation.T) / 2, std, safe_std


def inspect_design(covariance, labels):
    """Report dependencies in the standardized candidate matrix before model selection."""
    correlation, std, _ = standardized_covariance(covariance)
    if not np.isfinite(correlation).all():
        raise HTTPException(422, 'The OLS design is numerically unavailable in normalized coordinates.')
    try:
        values = np.linalg.eigvalsh(correlation)
    except np.linalg.LinAlgError as exc:
        raise HTTPException(422, 'The normalized OLS design rank could not be determined.') from exc
    rank = int((values > max(float(values[-1]), 0) * RANK_TOLERANCE).sum())
    condition = float(np.sqrt(values[-1] / values[0])) if rank == len(labels) else None
    return {
        'candidate_terms': len(labels), 'rank': rank, 'condition_number': condition,
        'constant_terms': [label for label, scale in zip(labels, std) if scale == 0],
    }


def fit(covariance, cross, variance, rows, count, pairs, selection):
    """Choose terms by BIC, using effective rank and the same cohort each time."""
    size = len(covariance)
    correlation, std, safe_std = standardized_covariance(covariance)
    if not np.any(std[:count] > 0):
        raise HTTPException(422, 'The configured OLS design requires at least one varying training predictor.')
    rhs = cross / safe_std
    if not np.isfinite(correlation).all() or not np.isfinite(rhs).all():
        raise HTTPException(422, 'The configured OLS design is numerically unavailable in normalized coordinates.')
    dependencies = {count + k: frozenset(pair) for k, pair in enumerate(pairs)}
    full = frozenset(range(size))
    scored = {}

    def solve(terms):
        indices = sorted(terms)
        try:
            values, vectors = np.linalg.eigh(correlation[np.ix_(indices, indices)])
        except np.linalg.LinAlgError as exc:
            raise HTTPException(422, 'The configured OLS design could not be solved in normalized coordinates.') from exc
        cutoff = max(float(values[-1]), 0) * RANK_TOLERANCE if len(values) else 0
        positive = values > cutoff
        projection = vectors[:, positive].T @ rhs[indices]
        standardized = vectors[:, positive] @ (projection / values[positive])
        explained = float(standardized @ rhs[indices])
        rank = int(positive.sum())
        # At perfect fit, covariance roundoff can place RSS on either side of zero.
        relative_rss = max(1 - explained / variance, 32 * np.finfo(float).eps)
        score = rows * (math.log(variance) + math.log(relative_rss)) + (rank + 1) * math.log(rows)
        return score, rank, indices, standardized / safe_std[indices]

    def score(terms):
        if terms not in scored:
            if len(scored) == MAX_CANDIDATE_MODELS:
                raise HTTPException(422, f'Stepwise regression exceeded {MAX_CANDIDATE_MODELS:,} candidate models. Reduce the number of predictors or disable interactions.')
            scored[terms] = solve(terms)[0]
        return scored[terms]

    current = full if selection in {'none', 'backward'} else frozenset()
    path = []
    if selection != 'none':
        while True:
            neighbors = []
            if selection in {'forward', 'stepwise'}:
                neighbors.extend(current | {i} for i in sorted(full - current) if dependencies.get(i, frozenset()) <= current)
                # Add the missing parent terms together with their product so
                # interaction-only effects can enter a strong-hierarchy model.
                neighbors.extend(current | {i} | dependencies[i] for i in dependencies if i not in current and not dependencies[i] <= current)
            if selection in {'backward', 'stepwise'}:
                neighbors.extend(current - ({i} | {j for j in current if i in dependencies.get(j, ())}) for i in sorted(current))
            if not neighbors:
                break
            best = min(neighbors, key=score)
            delta_bic = score(best) - score(current)
            if delta_bic >= -1e-9:
                break
            if len(path) == MAX_ACCEPTED_STEPS:
                raise HTTPException(422, f'Stepwise regression exceeded {MAX_ACCEPTED_STEPS} accepted steps. Reduce the number of predictors or disable interactions.')
            path.append((sorted(best - current), sorted(current - best), score(best), delta_bic))
            current = best
    _, rank, indices, selected_coefficients = solve(current)
    coefficients = np.zeros(size)
    coefficients[indices] = selected_coefficients
    return coefficients, rank, indices, len(scored), path
