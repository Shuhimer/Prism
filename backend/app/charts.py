"""Prepare charts against the full dataset; bound only rendered output."""
from typing import Literal

from pydantic import BaseModel, Field


ChartKind = Literal['line', 'area', 'bar', 'horizontal', 'stacked', 'scatter', 'bubble', 'histogram', 'box', 'pie', 'donut', 'heatmap', 'radar', 'funnel', 'treemap', 'waterfall']


from .query_models import CrossFilter


def value_condition(column: str, value: str | None):
    return {'column': column, 'operator': 'in', 'values': [value]}


def range_condition(column: str, lower: float, upper: float, upper_inclusive: bool = True):
    return {'column': column, 'operator': 'range', 'lower': float(lower), 'upper': float(upper), 'upper_inclusive': upper_inclusive}


def selection(label: str, *conditions):
    return {'label': label, 'conditions': list(conditions)}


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
    cross_filters: list[CrossFilter] = Field(default_factory=list, max_length=100)


def display_categories(result):
    """Render labels only after typed selection predicates have been constructed.

    If a NULL is visible, JSON-quote string labels so no literal string can
    collide with the NULL label. The predicates retain their original values.
    """
    import json
    rows = result.get('data', [])
    for key in ('label', 'group'):
        if any(isinstance(row, dict) and key in row and row[key] is None for row in rows):
            for row in rows:
                if isinstance(row, dict) and key in row:
                    row[key] = '(결측)' if row[key] is None else json.dumps(row[key], ensure_ascii=False)
    return result
