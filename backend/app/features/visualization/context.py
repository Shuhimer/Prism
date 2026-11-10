"""Authorized SQL chart input shared by legacy and extended aggregators."""
import math
from fastapi import HTTPException
from ... import engine as e, storage

def context(identifier, config):
    profile=storage.chart_profile(identifier)
    columns={col['name']:col['dtype'] for col in profile['columns']}
    clauses=[e.where(config.cross_filters,columns)]
    if config.filter_column and config.filter_value:
        if config.filter_column not in columns: raise HTTPException(422,'필터 열을 확인해 주세요.')
        column=e.ident(config.filter_column)
        if config.filter_op in {'gt','lt'}:
            try: value=float(config.filter_value)
            except ValueError: raise HTTPException(422,'비교 필터에는 숫자를 입력해 주세요.') from None
            if not math.isfinite(value): raise HTTPException(422,'유한한 비교값이 필요합니다.')
            if not e.numeric(columns[config.filter_column]): column=f'TRY_CAST({column} AS DOUBLE)'
            clauses.append(f'{column} {">" if config.filter_op=="gt" else "<"} {e.literal(value)}')
        elif config.filter_op=='eq': clauses.append(f'CAST({column} AS VARCHAR)={e.literal(config.filter_value)}')
        else: clauses.append(f'contains(lower(CAST({column} AS VARCHAR)),lower({e.literal(config.filter_value)}))')
    sql=f'SELECT * FROM ({e.source(identifier)}) WHERE {" AND ".join(clauses)}'
    return profile,columns,sql
