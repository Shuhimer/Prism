"""Portable table contracts. Depends only on Pydantic, without storage or HTTP.

Single sort objects remain supported for older API clients.
"""
from typing import Literal
from pydantic import BaseModel, Field, model_validator

class TableSort(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    direction: Literal['asc', 'desc'] = 'asc'


class TableFilter(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    operator: Literal['contains', 'not_contains', 'starts_with', 'ends_with', 'eq', 'neq', 'gt', 'gte', 'lt', 'lte', 'is_null', 'not_null'] = 'contains'
    value: str = Field(default='', max_length=1000)


class TableOrdering(BaseModel):
    # Preserve legacy single-column requests while new clients send priority lists.
    sort: TableSort | list[TableSort] | None = None

    @model_validator(mode='after')
    def validate_sorts(self):
        items = table_sorts(self)
        if len(items) > 5 or len({item.column for item in items}) != len(items):
            raise ValueError('Use at most five distinct sort columns.')
        return self


def table_sorts(spec):
    return spec.sort if isinstance(spec.sort, list) else [spec.sort] if spec.sort else []
