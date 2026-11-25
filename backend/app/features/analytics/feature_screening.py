"""Rank numeric predictors by association with a regression or classification outcome."""

import math
from typing import Literal

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from ... import engine, storage
from ...cluster.blobs import cache_scope
from .categorical import MAX_LEVELS, allowed_dtype
from .stable_coordinates import from_bounds, precondition

SAMPLE_ROWS = 2_000
SAMPLE_CELLS = 2_000_000
BATCH_COLUMNS = 32
MIN_PAIRS = 3
MIN_CLASS_ROWS = 2
SEED = 42


class FeatureScreeningRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target: str
    task: Literal['regression', 'classification'] = 'regression'


class ScreenedFeature(BaseModel):
    column: str
    score: float | None = None
    valid_rows: int | None = None
    reason: Literal['target', 'non_numeric', 'insufficient_pairs', 'constant_feature',
                    'constant_target', 'too_many_classes', 'insufficient_class_support',
                    'numerical_failure'] | None = None


class FeatureScreeningResult(BaseModel):
    target: str
    source_rows: int
    sampled_rows: int
    score_kind: Literal['absolute_pearson', 'correlation_ratio']
    candidates: list[ScreenedFeature]


def _center(values, low, high):
    projected = precondition(values, from_bounds(low, high))
    return projected - projected.mean(axis=0)


def _pearson(feature, target):
    values = np.column_stack((feature, target))
    low, high = values.min(axis=0), values.max(axis=0)
    if low[1] == high[1]:
        return None, 'constant_target'
    if low[0] == high[0]:
        return None, 'constant_feature'
    left, right = _center(values, low, high).T
    denominator = math.sqrt(np.sum(left * left) * np.sum(right * right))
    return (abs(np.sum(left * right) / denominator) if denominator > 0 else math.nan), None


def _correlation_ratio(feature, target, class_count):
    """Eta is the square root of the share of variation between class means."""
    if class_count > MAX_LEVELS:
        return None, 'too_many_classes'
    codes = target.astype(np.intp)
    counts = np.bincount(codes, minlength=class_count)
    if np.count_nonzero(counts) < 2:
        return None, 'constant_target'
    if np.any(counts < MIN_CLASS_ROWS):
        return None, 'insufficient_class_support'
    low, high = feature.min(), feature.max()
    if low == high:
        return None, 'constant_feature'
    dev = _center(feature[:, None], [low], [high]).ravel()
    class_sums = np.bincount(codes, weights=dev, minlength=class_count)
    between = math.fsum(class_sums * class_sums / counts)
    total = np.sum(dev * dev)
    return (math.sqrt(between / total) if total > 0 else math.nan), None


def _screen(column, feature, target, class_count):
    finite = np.isfinite(feature) & np.isfinite(target)
    valid_rows = int(np.count_nonzero(finite))
    candidate = ScreenedFeature(column=column, valid_rows=valid_rows)
    if valid_rows < MIN_PAIRS:
        candidate.reason = 'insufficient_pairs'
        return candidate

    if class_count is None:
        score, candidate.reason = _pearson(feature[finite], target[finite])
    else:
        score, candidate.reason = _correlation_ratio(feature[finite], target[finite], class_count)
    if score is not None and math.isfinite(score):
        candidate.score = min(1.0, float(score))
    elif candidate.reason is None:
        candidate.reason = 'numerical_failure'
    return candidate


@storage.pinned_entry
@storage.metadata_entry
def screen(identifier: str, request: FeatureScreeningRequest) -> dict:
    target = request.target
    classification = request.task == 'classification'
    storage.authorize_payload({'identifier': identifier})
    # One seeded reservoir supplies every batch, even if the source's native
    # order is unspecified. Keep the projected sample in DuckDB and bring
    # only one narrow batch at a time into NumPy.
    with cache_scope(), engine.session() as connection:
        connection.execute('SET threads=1')
        source = engine.source(identifier)
        columns = engine.schema(connection, source)
        numeric = {name for name, dtype in columns.items() if engine.numeric(dtype)}
        if classification and (target not in columns or not allowed_dtype(columns[target])):
            raise HTTPException(422, 'Select a categorical outcome column with text, boolean, or numeric class codes.')
        if not classification and target not in numeric:
            raise HTTPException(422, 'Select a numeric outcome column from the dataset.')

        target_ident = engine.ident(target)
        target_value = engine.finite(target)
        if classification:
            # Preserve native numeric identity when validating class codes.
            target_value = (f'CASE WHEN {target_value} IS NOT NULL THEN {target_ident} END'
                            if target in numeric else target_ident)
        features = [name for name in columns if name != target and name in numeric]
        projection = [f'{target_value} AS {target_ident}', *(
            f'{engine.finite(name)} AS {engine.ident(name)}' for name in features
        )]
        source_rows = connection.execute(f'SELECT count(*) FROM ({source})').fetchone()[0]
        sample_limit = min(SAMPLE_ROWS, max(1, SAMPLE_CELLS // len(projection)))
        sample = f'SELECT {",".join(projection)} FROM ({source})'
        if source_rows > sample_limit:
            sample = f'SELECT * FROM ({sample}) USING SAMPLE reservoir({sample_limit} ROWS) REPEATABLE({SEED})'
        if classification:
            # Encode equal labels identically after the cohort has been chosen.
            rank = f'dense_rank() OVER (ORDER BY {target_ident} NULLS LAST) - 1'
            sample = (f'SELECT * REPLACE (CASE WHEN {target_ident} IS NOT NULL THEN ({rank})::DOUBLE '
                      f'END AS {target_ident}) FROM ({sample})')
        connection.execute(f'CREATE TEMP TABLE screening_sample AS {sample}')
        class_total = f'count(DISTINCT {target_ident})' if classification else 'NULL'
        sampled_rows, target_valid, class_count = connection.execute(
            f'SELECT count(*), count({target_ident}), {class_total} FROM screening_sample').fetchone()

        candidates = [ScreenedFeature(column=target, valid_rows=target_valid, reason='target')]
        candidates.extend(ScreenedFeature(column=name, reason='non_numeric')
                          for name in columns if name != target and name not in numeric)
        for offset in range(0, len(features), BATCH_COLUMNS):
            batch = features[offset:offset + BATCH_COLUMNS]
            batch_projection = ','.join(engine.ident(name) for name in (target, *batch))
            values = connection.execute(f'SELECT {batch_projection} FROM screening_sample').fetchnumpy()
            outcome = np.ma.filled(values[target], np.nan)
            candidates.extend(_screen(name, np.ma.filled(values[name], np.nan), outcome, class_count)
                              for name in batch)

    candidates.sort(key=lambda candidate: (
        candidate.score is None, -(candidate.score or 0.0), candidate.column
    ))
    score_kind = 'correlation_ratio' if classification else 'absolute_pearson'
    return FeatureScreeningResult(target=target, source_rows=source_rows, sampled_rows=sampled_rows,
                                  score_kind=score_kind, candidates=candidates).model_dump()
