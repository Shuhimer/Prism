"""Column-local cleaning expressions for both sampled previews and materialization."""
import polars as pl
from fastapi import HTTPException


def present(col, dtype):
    if dtype.is_float():
        return col.is_finite().fill_null(False)
    if dtype == pl.String:
        return col.str.strip_chars().ne('').fill_null(False)
    return col.is_not_null()


def treat_outliers(frame, step):
    dtype = frame.collect_schema()[step.column]
    if not dtype.is_numeric():
        raise HTTPException(422, '이상치 처리는 수치형 컬럼을 선택하세요.')
    col = pl.col(step.column)
    values = col.filter(col.is_finite())
    method = step.outlier_method
    limit = step.outlier_limit
    if method == 'percentile':
        if limit >= 50:
            raise HTTPException(422, '양쪽 꼬리 백분율은 0 초과 50 미만이어야 합니다.')
        low = values.quantile(limit / 100, interpolation='linear')
        high = values.quantile(1 - limit / 100, interpolation='linear')
        usable = values.count() >= 2
    elif method == 'iqr':
        q1 = values.quantile(.25, interpolation='linear')
        q3 = values.quantile(.75, interpolation='linear')
        width = q3 - q1
        low, high = q1 - limit * width, q3 + limit * width
        usable = (values.count() >= 4) & (width > 0)
    else:
        center = values.mean() if method == 'zscore' else values.median()
        scale = values.std(ddof=0) if method == 'zscore' else (values-center).abs().median()*1.4826
        low, high = center - limit * scale, center + limit * scale
        usable = (values.count() >= 2) & (scale > 0)
    flagged = (col.is_finite() & usable & ((col < low) | (col > high))).fill_null(False)
    if step.outlier_action == 'remove':
        return frame.filter(~flagged)
    replacement = {'missing': pl.lit(None), 'clip': pl.when(col < low).then(low).otherwise(high), 'median': values.median()}[step.outlier_action]
    return frame.with_columns(pl.when(flagged).then(replacement).otherwise(col).alias(step.column))
