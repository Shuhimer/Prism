"""Public execution-state contract shared by HTTP validation and generated TS."""
from typing import Any,Literal
from pydantic import BaseModel,Field

RunState=Literal['queued','submitting','running','waiting_jobs','waiting_user','ready','completed','paused','cancelled']

class RunLimits(BaseModel):
    calls:int|None=Field(ge=1)
    tokens:int|None=Field(ge=1)
    retention_days:int=Field(ge=1)

class RunView(BaseModel):
    id:str
    state:RunState
    phase:int=Field(ge=0)
    revision:int=Field(ge=1)
    active_job:str|None=None
    calls:int=Field(ge=0)
    tokens:int=Field(ge=0)
    error:str|None=None
    created_at:str
    updated_at:str
    request:dict[str,Any]
    reply:dict[str,Any]
    limits:RunLimits|None=None

class RunList(BaseModel):
    runs:list[RunView]
