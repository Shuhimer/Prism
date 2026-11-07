"""Portable table contracts. Depends only on Pydantic, without storage or HTTP.

Single sort objects remain supported for older API clients.
"""
from typing import Literal, Annotated
from pydantic import BaseModel, Field, model_validator

class TableSort(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    direction: Literal['asc', 'desc'] = 'asc'


class TableFilter(BaseModel):
    column: str = Field(min_length=1, max_length=10000)
    operator: Literal['contains', 'not_contains', 'starts_with', 'ends_with', 'in', 'not_in', 'eq', 'neq', 'gt', 'gte', 'lt', 'lte', 'is_null', 'not_null'] = 'contains'
    value: str = Field(default='', max_length=1000)
    values: list[Annotated[str, Field(max_length=1000)]] = Field(default_factory=list, max_length=50)

    @model_validator(mode='after')
    def validate_membership(self):
        if self.operator in {'in','not_in'} and (not self.values or any(len(value)>1000 for value in self.values)):
            raise ValueError('Membership filters need 1–50 values, each at most 1000 characters.')
        return self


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
