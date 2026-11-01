"""Prepare charts against the full dataset; bound only rendered output."""
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import HTTPException
from pydantic import BaseModel, Field

from .ingestion import records

ChartKind = Literal['line', 'area', 'bar', 'horizontal', 'stacked', 'scatter', 'bubble', 'histogram', 'box', 'pie', 'donut', 'heatmap', 'radar', 'funnel', 'treemap', 'waterfall']


class ChartConfig(BaseModel):
    kind: ChartKind = 'bar'
    title: str = Field(default='새 차트', max_length=120)
    x: str = ''
    y: str = ''
    group: str = ''
    size: str = ''
    aggregation: Literal['sum', 'mean', 'count', 'median', 'min', 'max'] = 'sum'
    bins: int = Field(default=15, ge=5, le=60)
    color: str = '#6855e8'
    filter_column: str = ''
    filter_op: Literal['contains', 'eq', 'gt', 'lt'] = 'contains'
    filter_value: str = ''


def filtered(frame: pd.DataFrame, config: ChartConfig):
    if not config.filter_column or not config.filter_value:
        return frame
    if config.filter_column not in frame:
        raise HTTPException(422, '필터 열을 확인해 주세요.')
    col = frame[config.filter_column]
    if config.filter_op in {'gt', 'lt'}:
        try:
            number = float(config.filter_value)
        except ValueError:
            raise HTTPException(422, '비교 필터에는 숫자를 입력해 주세요.') from None
        numeric = pd.to_numeric(col, errors='coerce')
        return frame[numeric.gt(number) if config.filter_op == 'gt' else numeric.lt(number)]
    text = col.astype(str)
    return frame[text.eq(config.filter_value) if config.filter_op == 'eq' else text.str.contains(config.filter_value, regex=False, case=False)]


def prepare(frame: pd.DataFrame, config: ChartConfig):
    frame = filtered(frame, config)
    if frame.empty:
        raise HTTPException(422, '필터 조건에 맞는 데이터가 없습니다.')
    numeric = frame.select_dtypes(include='number').columns.tolist()
    result = {'kind': config.kind, 'source_rows': len(frame), 'truncated': False, 'note': ''}
    if config.kind == 'heatmap':
        cols = numeric[:20]
        if len(cols) < 2:
            raise HTTPException(422, '상관 히트맵에는 수치형 열이 2개 이상 필요합니다.')
        corr = frame[cols].replace([np.inf, -np.inf], np.nan).corr()
        result['truncated'] = len(numeric) > 20
        result.update({'labels': cols, 'data': [[i, j, None if pd.isna(corr.iloc[j, i]) else round(float(corr.iloc[j, i]), 4)] for i in range(len(cols)) for j in range(len(cols))], 'note': '전체 행의 Pearson 상관계수 · 최대 20개 수치형 열'})
        return result
    count_category = config.aggregation == 'count' and config.kind not in {'scatter', 'bubble', 'histogram', 'box'} and config.y in frame
    if config.y not in numeric and not count_category:
        raise HTTPException(422, 'Y 값에는 수치형 열을 선택해 주세요.')
    if config.kind in {'scatter', 'bubble'}:
        if config.x not in numeric:
            raise HTTPException(422, '산점도의 X축에는 수치형 열을 선택해 주세요.')
        data = pd.DataFrame({'x': frame[config.x], 'y': frame[config.y]})
        data['size'] = frame[config.size].abs() if config.size in numeric else 1
        data['group'] = frame[config.group].fillna('(결측)').astype(str) if config.group in frame else '전체'
        data = data.replace([np.inf, -np.inf], np.nan).dropna(subset=['x', 'y'])
        if len(data) > 5000:
            result['truncated'] = True
            data = data.sample(5000, random_state=42)
        result.update({'data': records(data), 'note': '유효한 수치 쌍 · 최대 5,000개 재현 가능한 표본'})
    elif config.kind == 'histogram':
        values = frame[config.y].replace([np.inf, -np.inf], np.nan).dropna()
        if values.empty:
            raise HTTPException(422, '유효한 수치가 없습니다.')
        counts, edges = np.histogram(values, bins=config.bins)
        result['data'] = [{'label': f'{edges[i]:.3g}–{edges[i+1]:.3g}', 'value': int(count)} for i, count in enumerate(counts)]
        result['note'] = '전체 유효 수치의 구간별 빈도'
    elif config.kind == 'box':
        grouping = frame[config.x].fillna('(결측)').astype(str) if config.x in frame else pd.Series('전체', index=frame.index)
        data = []
        for label, group in frame.groupby(grouping, sort=True):
            values = group[config.y].replace([np.inf, -np.inf], np.nan).dropna()
            if values.empty:
                continue
            q1, median, q3 = values.quantile([.25, .5, .75])
            iqr = q3 - q1
            lower = values[values >= q1 - 1.5 * iqr].min()
            upper = values[values <= q3 + 1.5 * iqr].max()
            outliers = values[(values < lower) | (values > upper)].head(50)
            data.append({'label': str(label), 'values': [float(lower), float(q1), float(median), float(q3), float(upper)], 'outliers': outliers.tolist(), 'count': len(values)})
        result.update({'data': data[:60], 'truncated': len(data) > 60, 'note': 'Tukey 상자그림 · 1.5×IQR 수염 · 그룹별 이상치 최대 50개 · 최대 60그룹'})
    else:
        if config.x not in frame:
            raise HTTPException(422, '분류 기준이 될 X축 열을 선택해 주세요.')
        data = pd.DataFrame({'label': frame[config.x].fillna('(결측)').astype(str), 'value': frame[config.y].replace([np.inf, -np.inf], np.nan)})
        keys = ['label']
        if config.kind == 'stacked':
            if config.group not in frame:
                raise HTTPException(422, '누적 막대의 그룹 열을 선택해 주세요.')
            data['group'] = frame[config.group].fillna('(결측)').astype(str)
            keys.append('group')
        grouped = data.groupby(keys, sort=True, dropna=False)['value'].agg(config.aggregation).reset_index()
        grouped['value'] = grouped['value'].replace([np.inf, -np.inf], np.nan)
        if config.kind in {'pie', 'donut', 'treemap', 'funnel', 'radar'} and grouped['value'].dropna().lt(0).any():
            raise HTTPException(422, '이 차트에는 음수 값이 없는 집계 결과가 필요합니다.')
        limit = 20 if config.kind == 'radar' else 200
        result.update({'data': records(grouped.head(limit)), 'truncated': len(grouped) > limit, 'note': f'전체 행을 집계 · 분류 이름순 최대 {limit}개 조합 표시'})
    if not result.get('data'):
        raise HTTPException(422, '차트로 표시할 유효 데이터가 없습니다.')
    return result
