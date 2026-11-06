from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from ...query_models import CrossFilter


class MetricReference(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1, max_length=200)
    version: int = Field(ge=1)


class Definition(BaseModel):
    model_config = ConfigDict(extra='forbid')
    data_policy: Literal['snapshot']
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default='', max_length=2000)
    unit: str = Field(default='', max_length=80)
    dataset_id: str = Field(min_length=1, max_length=200)
    physical_version_id: str | None = Field(default=None, min_length=1, max_length=200)
    calculation: Literal['aggregate','distinct_count','ratio'] = 'aggregate'
    denominator: str = Field(default='',max_length=10000)
    denominator_aggregation: Literal['sum','count'] = 'sum'
    measure: str = Field(min_length=1, max_length=10000)
    aggregation: Literal['sum', 'mean', 'count', 'median', 'min', 'max'] = 'sum'
    filters: list[CrossFilter] = Field(default_factory=list, max_length=80)
    filter_column: str = Field(default='', max_length=10000)
    filter_op: Literal['contains', 'eq', 'gt', 'lt'] = 'contains'
    filter_value: str = Field(default='', max_length=10000)
    grain_columns: list[str] = Field(default_factory=list, max_length=12)
    relationship_ids: list[str] = Field(default_factory=list, max_length=20)

    @field_validator('name')
    @classmethod
    def meaningful_name(cls, value):
        if not value.strip():
            raise ValueError('A metric name is required.')
        return value.strip()

    @field_validator('grain_columns', 'relationship_ids')
    @classmethod
    def distinct_nonempty(cls, values):
        if len(values) != len(set(values)) or any(not isinstance(x, str) or not x or len(x)>10000 for x in values):
            raise ValueError('Select distinct existing identifiers.')
        return values


class Revision(Definition):
    expected_version: int = Field(ge=1)
