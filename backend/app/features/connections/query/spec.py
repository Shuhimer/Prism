"""Persist parameter recipes, never a registration-time date snapshot."""
from datetime import datetime, date, timedelta, timezone as utc_timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, Field, model_validator
from fastapi import HTTPException

class Parameter(BaseModel):
    source: Literal['literal','today','now','relative'] = 'literal'
    type: Literal['text','integer','number','boolean','date','datetime'] = 'text'
    value: str = Field(default='', max_length=4096)
    offset_days: int = Field(default=0, ge=-36600, le=36600)
    format: Literal['native','iso','compact_date','compact_datetime'] = 'native'

    @model_validator(mode='after')
    def relative_valid(self):
        if self.source=='relative':
            from .relative_dates import parse
            parse(self.value)
            if self.offset_days:raise ValueError('Relative expressions include their own offsets; offset_days must be zero.')
        return self

class QuerySpec(BaseModel):
    connection: str = Field(min_length=1,max_length=64)
    expected_connection_revision: int | None = Field(default=None,ge=0)
    name: str = Field(default='SQL dataset',min_length=1,max_length=120)
    sql: str = Field(min_length=1,max_length=50000)
    parameters: dict[str,Parameter] = Field(default_factory=dict,max_length=64)
    timezone: str = 'UTC'
    timeout_seconds: int = Field(default=60,ge=1,le=3600)

    @model_validator(mode='after')
    def timezone_valid(self):
        try: ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Choose an IANA time zone.')
        return self

def resolve(spec: QuerySpec, instant=None):
    clock=(instant or datetime.now(utc_timezone.utc)).astimezone(ZoneInfo(spec.timezone))
    values={}
    for name,p in spec.parameters.items():
        try:
            if p.source!='literal':
                if p.source=='relative':
                    from .relative_dates import evaluate
                    value,date_only=evaluate(p.value,clock)
                else:
                    value=clock+timedelta(days=p.offset_days)
                    date_only=p.source=='today'
                    if date_only:value=value.replace(hour=0,minute=0,second=0,microsecond=0)
                if p.format=='compact_date': value=value.strftime('%Y%m%d')
                elif p.format=='compact_datetime': value=value.strftime('%Y%m%d%H%M%S')
                elif p.format=='iso': value=value.date().isoformat() if date_only else value.isoformat()
                else: value=value.date() if date_only else value.replace(tzinfo=None)
            elif p.type=='integer': value=int(p.value)
            elif p.type=='number':
                import math
                value=float(p.value)
                if not math.isfinite(value): raise ValueError()
            elif p.type=='boolean':
                if p.value.lower() not in {'true','false'}: raise ValueError()
                value=p.value.lower()=='true'
            elif p.type=='date': value=date.fromisoformat(p.value)
            elif p.type=='datetime': value=datetime.fromisoformat(p.value)
            else: value=p.value
        except (ValueError,OverflowError): raise HTTPException(422,f'Invalid value for SQL parameter :{name}.')
        values[name]=value
    return values,clock.isoformat()
