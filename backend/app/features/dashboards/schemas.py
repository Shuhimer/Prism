from typing import Any
from pydantic import BaseModel, Field


class BoardBody(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    widgets: list[dict[str,Any]] = Field(default_factory=list,max_length=100)
    revision: int | None = Field(default=None,ge=1)
