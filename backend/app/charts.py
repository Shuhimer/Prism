"""Prepare charts against the full dataset; bound only rendered output."""
import math
import sys
from typing import Literal

from pydantic import BaseModel, Field, FiniteFloat, StrictBool, field_validator, model_validator


ChartKind = Literal['line', 'area', 'bar', 'horizontal', 'stacked', 'scatter', 'bubble', 'histogram', 'box', 'pie', 'donut', 'heatmap', 'radar', 'funnel', 'treemap', 'waterfall', 'grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo','ecdf','dumbbell','mosaic','candlestick','bland_altman','bump','acf','gantt','network','qq','missingness','pacf','forest']


from .query_models import CrossFilter, RelatedFilter


def value_condition(column: str, value: str | None):
    return {'column': column, 'operator': 'in', 'values': [value]}


def range_condition(column: str, lower: float, upper: float, upper_inclusive: bool = True):
    return {'column': column, 'operator': 'range', 'lower': float(lower), 'upper': float(upper), 'upper_inclusive': upper_inclusive}


def selection(label: str, *conditions):
    return {'label': label, 'conditions': list(conditions)}


from .features.metrics.schemas import MetricReference


class ChartAxisBounds(BaseModel):
    min: FiniteFloat | None = None
    max: FiniteFloat | None = None

    @model_validator(mode='after')
    def validate_range(self):
        if (self.min == sys.float_info.max or self.max == -sys.float_info.max or
            self.min is not None and self.max is not None and
            (self.min >= self.max or not math.isfinite(self.max - self.min))):
            raise ValueError('Enter valid limits with the minimum below the maximum.')
        return self


class ChartReferenceLine(BaseModel):
    axis: Literal['x','y']
    value: FiniteFloat
    label: str | None = Field(default=None, max_length=80)


class ChartPresentation(BaseModel):
    reference_line: ChartReferenceLine | None = None
    axis_limits: dict[Literal['x','y'], ChartAxisBounds] | None = None
    category_label_angle: Literal[0,45,90] | None = None
    hide_legend: bool = False
    hide_gridlines: bool = False
    show_bar_values: StrictBool = False
    bar_value_position: Literal['inside','outside'] | None = None
    bar_average_line: StrictBool = False
    scatter_line: Literal['x_mean'] | None = None
    combo_points: StrictBool | None = None


class ChartConfig(BaseModel):
    presentation: ChartPresentation | None = None
    @model_validator(mode='before')
    @classmethod
    def network_active_inputs(cls,value):
        if not isinstance(value,dict):return value
        if value.get('kind')=='qq':
            if value.get('metric') is not None:raise ValueError('Normal QQ uses ordinary native measurements; saved metric formulas are unsupported.')
            active={'kind','title','y','group','color','presentation','max_points','cross_filters','related_filters','relationship_revision','filter_column','filter_op','filter_value','preview_only','prompt_evidence'}
            return {key:item for key,item in value.items() if key in active}
        if value.get('kind')!='network':return value
        if value.get('metric') is not None:raise ValueError('Network uses ordinary edge rows/weight columns; saved metric formulas are unsupported.')
        active={'kind','title','x','group','y','color','presentation','cross_filters','related_filters','relationship_revision','filter_column','filter_op','filter_value','preview_only','prompt_evidence'}
        result={key:item for key,item in value.items() if key in active}
        if result.get('y') is None:result['y']=''
        result['aggregation']='sum' if result.get('y') else 'count'
        return result

    metric: MetricReference | None = None
    related_filters: list[RelatedFilter] = Field(default_factory=list, max_length=20)
    relationship_revision: int | None = Field(default=None, ge=0)
    kind: ChartKind = 'bar'
    resource: str = ''
    rank_order: Literal['high','low'] = 'high'
    series_scope: Literal['auto','full','latest'] = 'auto'
    series_window_rows: int = Field(100000,ge=2,le=100000)
    series_grid: Literal['auto','elapsed','calendar'] = 'auto'
    acf_lags: int = Field(40,ge=1,le=1000)
    pacf_lags: int = Field(40,ge=1,le=1000)
    missingness_view: Literal['patterns','co_missing'] = 'patterns'
    series_mode: Literal['single','group'] = 'single'
    measures: list[str] = Field(default_factory=list,max_length=6)
    dimensions: list[str] = Field(default_factory=list,max_length=20)
    secondary_y: str = ''
    lower: str = ''
    upper: str = ''
    forest_reference: Literal[0,1] | None = None
    target: str = ''
    x_type: Literal['auto','category','value','time'] = 'auto'
    time_unit: Literal['raw','hour','day','week','month','quarter','year'] = 'raw'
    time_zone: str = 'UTC'
    sort_by: Literal['x','value'] = 'x'
    sort_desc: bool = False
    bandwidth: float = Field(0,ge=0,le=1e12,allow_inf_nan=False)
    point_mode: Literal['sample','full'] = 'sample'
    max_points: int = Field(5000,ge=1,le=1_000_000_000)

    @field_validator('time_zone')
    @classmethod
    def valid_timezone(cls,value):
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:ZoneInfo(value)
        except (ValueError,ZoneInfoNotFoundError):raise ValueError('Unknown IANA time zone')
        return value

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

    @property
    def include_selections(self):
        return True


class ChartRequest(ChartConfig):
    """Rendering options specific to a chart computation request."""

    presentation: ChartPresentation | None = Field(default=None, exclude=True)
    preview_only: bool = False
    prompt_evidence: bool = False

    @property
    def include_selections(self):
        return not self.preview_only


def axis_type(config, columns):
    from . import engine
    dtype = columns.get(config.x, '')
    if config.x_type!='auto': return config.x_type
    if config.kind in {'bump','scatter', 'bubble', 'line', 'area', 'bar', 'horizontal'}:
        if engine.temporal(dtype): return 'time'
        if engine.numeric(dtype) and config.kind in {'bump','scatter', 'bubble', 'line', 'area'}: return 'value'
    return 'category'


def axis_selection(config, value, kind):
    return range_condition(config.x, value, value) if kind != 'category' else value_condition(config.x, value)


def finish_axes(result, config):
    from datetime import datetime, timezone
    kind = result['x_axis_type']
    if kind != 'category':
        for row in result.get('data', []):
            if 'label' in row:
                row['x'] = row['label']
                row['label'] = (datetime.fromtimestamp(row['x'] / 1000, timezone.utc).isoformat().replace('+00:00', 'Z')
                                if kind == 'time' else str(row['x']))
        result['note'] = result['note'].replace('분류 이름순', 'X축 오름차순').replace('수치 쌍', '좌표 쌍')
        if kind == 'time':
            result['note'] += ' · 시간축 UTC · 결측 시간 제외'
            for row, choice in zip(result.get('data', []), result.get('selections', [])):
                instant = datetime.fromtimestamp(row['x'] / 1000, timezone.utc).isoformat().replace('+00:00', 'Z')
                choice['label'] = f'{config.x}: {instant}'
    return display_categories(result)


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
