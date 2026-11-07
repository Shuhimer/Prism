"""Retention of the published incremental snapshot; source rows are never deleted."""
from datetime import datetime,timedelta,timezone
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import HTTPException
from ... import engine

class Retention(BaseModel):
    model_config=ConfigDict(extra='forbid')
    max_rows:int|None=Field(default=None,ge=1,le=1000000000)
    max_age_days:int|None=Field(default=None,ge=1,le=36600)
    time_column:str|None=Field(default=None,min_length=1,max_length=512)

    @model_validator(mode='after')
    def complete(self):
        if self.max_rows is None and self.max_age_days is None:raise ValueError('Set a maximum row count or retention period.')
        if bool(self.max_age_days)!=bool(self.time_column):raise ValueError('A retention period requires its date/time column.')
        return self


def utc_now():return datetime.now(timezone.utc)


def apply(connection,source,config,key,watermark,zone):
    policy=config.retention
    if policy is None:return source,None
    result=source;cutoff=None
    if policy.max_age_days:
        column=engine.ident(policy.time_column)
        text=f'TRIM(CAST({column} AS VARCHAR))'
        naive=f"COALESCE(TRY_CAST({text} AS TIMESTAMP),TRY_STRPTIME({text},'%Y%m%d%H%M%S'),TRY_STRPTIME({text},'%Y%m%d'))"
        timestamp=f"CASE WHEN regexp_matches({text},'[zZ]$|[T ].*[+-][0-9]{{2}}(:?[0-9]{{2}})?$') THEN TRY_CAST({text} AS TIMESTAMPTZ) ELSE timezone({engine.literal(zone)},{naive}) END"
        dtype=engine.schema(connection,source).get(policy.time_column,'')
        if 'TIME ZONE' in dtype or dtype=='TIMESTAMPTZ':timestamp=f'TRY_CAST({column} AS TIMESTAMPTZ)'
        if connection.execute(f'SELECT 1 FROM ({source}) WHERE {column} IS NULL OR ({timestamp}) IS NULL LIMIT 1').fetchone():
            raise HTTPException(422,'Retention time column requires valid non-null dates/timestamps (ISO or YYYYMMDD[HHmmss]). Previous version is preserved.')
        cutoff=(utc_now()-timedelta(days=policy.max_age_days)).isoformat()
        result=f'SELECT * FROM ({result}) WHERE ({timestamp})>=CAST({engine.literal(cutoff)} AS TIMESTAMPTZ)'
    if policy.max_rows:
        result=f'SELECT * FROM ({result}) ORDER BY {watermark} DESC,{key} DESC LIMIT {policy.max_rows}'
    return result,{'max_rows':policy.max_rows,'max_age_days':policy.max_age_days,'time_column':policy.time_column,'cutoff_at':cutoff}
