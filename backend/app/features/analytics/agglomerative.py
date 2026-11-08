"""Bounded exploratory hierarchical clustering; never serializes leaves or assignments."""
from dataclasses import dataclass
from decimal import Decimal, localcontext
import math

import numpy as np
from fastapi import HTTPException
from sklearn.cluster import AgglomerativeClustering
from threadpoolctl import threadpool_limits


@dataclass
class Cohort:
    values: np.ndarray
    scaled: np.ndarray
    summary: dict
    centers: list
    scales: list
    constant: np.ndarray


def validate_cohort(frame, request, features):
    """Validate exactly the selected cohort without building any hierarchy."""
    from .agglomerative_policy import validate, budget, options
    validate(request, features)
    resource = budget(request, features)
    try:
        raw = frame[features].to_numpy(dtype=np.float64, na_value=np.nan)
    except (TypeError, ValueError, OverflowError) as exc:
        raise HTTPException(422, 'Features must have finite Float64 coordinates; rescale units.') from exc
    values = raw[np.isfinite(raw).all(axis=1)]
    n, d = values.shape
    if n < max(2, options(request)['n_clusters']):
        raise HTTPException(422, 'Require at least max(2, requested clusters) complete observations.')
    if n > resource['row_budget']:
        raise HTTPException(422, 'Selected fitting cohort exceeds the quadratic resource budget; use automatic or sample execution.')
    from .stable_coordinates import standardize
    scaled, centers, scales, constant = standardize(values)
    if not np.isfinite(scaled).all():
        raise HTTPException(422, 'Standardization produced nonfinite coordinates; rescale units.')
    if options(request)['metric'] == 'cosine' and np.any(np.linalg.norm(scaled, axis=1) == 0):
        raise HTTPException(422, 'Cosine distance is undefined for a zero vector after standardization; choose Euclidean/Manhattan or revise features.')
    return Cohort(values, scaled, {'source_rows': len(raw), 'eligible_rows': n, 'fitted_rows': n, 'excluded_invalid_rows': len(raw)-n,
        'feature_count': d, 'constant_features': [f for f, flag in zip(features, constant) if flag],
        'coordinate_space': 'standardized selected complete rows', 'resource_budget': resource}, centers, scales, constant)


def _display(value):
    number = float(value)
    status = 'overflow' if not math.isfinite(number) else 'underflow' if number == 0 and value != 0 else 'finite'
    return (number if status == 'finite' else None), status, str(value)


def run(frame, request, features, result):
    from .agglomerative_policy import options
    cohort = validate_cohort(frame, request, features)
    n, d = cohort.scaled.shape
    settings = options(request)
    with threadpool_limits(limits=1):
        try:
            model = AgglomerativeClustering(**settings).fit(cohort.scaled)
        except (ValueError, FloatingPointError) as exc:
            raise HTTPException(422, 'Hierarchical clustering failed for these coordinates/settings; review scaling and distance metric.') from exc
    if not np.isfinite(model.distances_).all():
        raise HTTPException(422, 'Merge distances are not representable; revise feature scaling.')
    labels = model.labels_
    clusters = settings['n_clusters']
    sizes = [{'cluster': i+1, 'count': int(np.sum(labels == i)), 'fraction': float(np.mean(labels == i))} for i in range(clusters)]
    from .stable_means import mean_rows
    means = []
    for i in range(clusters):
        raw_means = mean_rows(cohort.values[labels == i].T)
        for j, feature in enumerate(features):
            value=Decimal(str(raw_means[j]))
            number, status, text = _display(value)
            means.append({'cluster': i+1, 'feature': feature, 'mean': number, 'status': status, 'text': text})
    # Internal tree sizes are reduced to anonymous merge aggregates, without child IDs.
    counts = np.ones(2*n-1, dtype=np.int64)
    for i, (left, right) in enumerate(model.children_):
        counts[n+i] = counts[left] + counts[right]
    first = max(0, n-1-40)
    merges = [{'step': i+1, 'distance': float(model.distances_[i]), 'merged_size': int(counts[n+i])} for i in range(first, n-1)]
    semantics = 'sqrt(2 × increase in within-cluster sum of squares)' if settings['linkage'] == 'ward' else f"{settings['linkage']} linkage of {settings['metric']} distances"
    receipt = dict(cohort.summary, features=list(features), clusters=clusters, linkage=settings['linkage'], metric=settings['metric'],
        displayed_rows=n, projection_features=list(features[:2]), merge_count=n-1, displayed_merges=len(merges),
        omitted_merges=first, merge_distance_semantics=semantics,
        original_mean_nonfinite_count=sum(row['status'] != 'finite' for row in means),
        original_mean_range_status='unrepresentable' if any(row['status'] != 'finite' for row in means) else 'finite')
    notes = ['Exploratory hierarchical groups are not calibrated probabilities or validated classes. Cluster numbering is arbitrary; tied merge distances can produce input-order-dependent partitions.',
        'Standardized first-feature projection shows the same fitted cohort; hidden dimensions still affect clustering. Merge distances use standardized coordinates.',
        'The displayed merge profile contains anonymous aggregate sizes and distances, not a leaf dendrogram.']
    if cohort.constant.any():
        notes.insert(0, 'Constant features provide no separation. Zero-height splits and a one-cluster baseline do not establish natural groups.')
    if any(row['status'] != 'finite' for row in means):
        notes.insert(0, 'Some original-unit means are not representable as Float64; null values retain status and text while standardized fitting remains available.')
    result.update(used_rows=n, dropped_rows=len(frame)-n, agglomerative_model=receipt,
        metrics=[{'label': 'Fitted clusters', 'value': clusters}, {'label': 'Fitted observations', 'value': n}],
        tables=[{'title':'Cluster sizes','columns':['cluster','count','fraction'],'rows':sizes},
                {'title':'Cluster means','columns':['cluster','feature','mean','status','text'],'rows':means},
                {'title':'Merge profile','columns':['step','distance','merged_size'],'rows':merges}],
        notes=notes+list(result.get('notes', [])),
        plot={'kind':'scatter','coordinate_space':receipt['coordinate_space'],'projection_features':list(features[:2]),
              'x_label':f'{features[0]} (standardized)', 'y_label':f'{features[1]} (standardized)' if d>1 else 'Observation strip (one measured feature)',
              'fitted_rows':n,'displayed_rows':n,'data':[{'x':float(cohort.scaled[i,0]), 'y':float(cohort.scaled[i,1]) if d>1 else 0.,
              'group':f'Cluster {int(labels[i])+1}','size':1} for i in range(n)]})
    return result
