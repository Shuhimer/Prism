from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Key(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source: str = Field(min_length=1, max_length=10000)
    target: str = Field(min_length=1, max_length=10000)

class Relationship(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=200)
    target: str = Field(min_length=1, max_length=200)
    keys: list[Key] = Field(min_length=1, max_length=8)
    direction: Literal['forward', 'reverse', 'both'] = 'forward'
    cardinality: Literal['one_to_many', 'many_to_one', 'one_to_one', 'many_to_many'] = 'one_to_many'

class Position(BaseModel):
    x: float = Field(ge=-100000, le=100000, allow_inf_nan=False)
    y: float = Field(ge=-100000, le=100000, allow_inf_nan=False)

class Graph(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(default=0, ge=0)
    relationships: list[Relationship] = Field(default_factory=list, max_length=100)
    positions: dict[str, Position] = Field(default_factory=dict, max_length=100)

class RecommendationRequest(BaseModel):
    dataset_ids: list[str] = Field(min_length=2, max_length=30)


class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=30, ge=1, le=100)
    recommendation_offset: int = Field(default=0, ge=0, le=100)
    recommendation_limit: int = Field(default=20, ge=1, le=100)
    refresh: bool = False


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    relationship: Relationship
    max_rows: int = Field(default=10000, ge=100, le=50000)


class AnalysisPlanRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    base_id: str = Field(min_length=1, max_length=128)
    dataset_ids: list[str] = Field(min_length=1, max_length=5)
    revision: int = Field(ge=0)
    name: str = Field(default='Connected analysis', min_length=1, max_length=120)


class ExecuteAnalysisPlanRequest(AnalysisPlanRequest):
    versions: dict[str, str] = Field(min_length=2, max_length=9)
