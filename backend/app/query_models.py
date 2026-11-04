"""Validated, declarative query plans; never accept raw SQL from clients."""
import math
from typing import Literal
from pydantic import BaseModel, Field, model_validator


class CrossFilter(BaseModel):
    column: str
    operator: Literal['in', 'range']
    values: list[str | None] = Field(default_factory=list, max_length=200)
    lower: float | None = None
    upper: float | None = None
    upper_inclusive: bool = True

    @model_validator(mode='after')
    def validate_condition(self):
        if self.operator == 'in' and not self.values:
            raise ValueError('선택할 항목이 필요합니다.')
        if self.operator == 'range':
            bounds = [v for v in [self.lower, self.upper] if v is not None]
            if not bounds or not all(math.isfinite(v) for v in bounds):
                raise ValueError('유한한 범위 경계가 필요합니다.')
            if self.lower is not None and self.upper is not None and self.lower > self.upper:
                raise ValueError('범위 경계를 확인해 주세요.')
        return self


class RelatedFilter(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=200)
    filters: list[CrossFilter] = Field(min_length=1, max_length=100)


class JoinKey(BaseModel):
    left: str
    right: str


class JoinSpec(BaseModel):
    name: str = Field(default='Joined dataset', min_length=1, max_length=120)
    left_id: str
    right_id: str
    how: Literal['inner', 'left', 'right', 'full'] = 'left'
    keys: list[JoinKey] = Field(min_length=1, max_length=8)
    relationship: Literal['many_to_one', 'one_to_one', 'one_to_many', 'many_to_many'] = 'many_to_one'


class PivotSpec(BaseModel):
    name: str = Field(default='Virtual pivot', min_length=1, max_length=120)
    rows: list[str] = Field(min_length=1, max_length=8)
    column: str
    value: str
    values: list[str] = Field(default_factory=list, max_length=50)
    aggregation: Literal['sum', 'mean', 'count', 'median', 'min', 'max'] = 'sum'
    filters: list[CrossFilter] = Field(default_factory=list, max_length=100)


class TableSort(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    direction: Literal['asc', 'desc'] = 'asc'


class TableFilter(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    operator: Literal['contains', 'eq', 'neq', 'gt', 'lt', 'is_null', 'not_null'] = 'contains'
    value: str = Field(default='', max_length=1000)


class TableQuery(BaseModel):
    related_filters: list[RelatedFilter] = Field(default_factory=list, max_length=20)
    relationship_revision: int | None = Field(default=None, ge=0)
    sort: TableSort | None = None
    table_filters: list[TableFilter] = Field(default_factory=list, max_length=100)
    columns: list[str] = Field(default_factory=list)
    column_offset: int = Field(default=0, ge=0)
    column_limit: int = Field(default=100, ge=1, le=1000)
    filters: list[CrossFilter] = Field(default_factory=list, max_length=100)
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class ImportSpec(BaseModel):
    path: str
    name: str = Field(default='', max_length=120)
