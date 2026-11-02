"""Construct validated, reusable join and virtual-pivot dataset definitions."""
from fastapi import HTTPException
from . import engine, storage
from .query_models import JoinSpec, PivotSpec, TableQuery


def describe(identifier):
    return {column['name']:column['dtype'] for column in storage.get(identifier)['columns']}


def create_join(spec: JoinSpec):
    left_info,right_info=storage.get(spec.left_id),storage.get(spec.right_id)
    left={col['name']:col['dtype'] for col in left_info['columns']};right={col['name']:col['dtype'] for col in right_info['columns']}
    left_null={col['name'] for col in left_info['columns'] if col['missing']==left_info['rows']}
    right_null={col['name'] for col in right_info['columns'] if col['missing']==right_info['rows']}
    for key in spec.keys:
        if key.left not in left or key.right not in right: raise HTTPException(422,'연결 키를 확인해 주세요.')
        if engine.numeric(left[key.left]) != engine.numeric(right[key.right]) and key.left not in left_null and key.right not in right_null: raise HTTPException(422,'연결 키의 자료형이 호환되지 않습니다. 문자열/수치형 키를 맞춰 주세요.')
    with engine.session() as connection:
        checks=[]
        if spec.relationship in {'many_to_one','one_to_one'}: checks.append((spec.right_id,[key.right for key in spec.keys]))
        if spec.relationship in {'one_to_many','one_to_one'}: checks.append((spec.left_id,[key.left for key in spec.keys]))
        for identifier,keys in checks:
            names=','.join(engine.ident(key) for key in keys)
            nonnull=' AND '.join(f'{engine.ident(key)} IS NOT NULL' for key in keys)
            duplicate=connection.execute(f'SELECT 1 FROM ({engine.source(identifier)}) WHERE {nonnull} GROUP BY {names} HAVING count(*)>1 LIMIT 1').fetchone()
            if duplicate: raise HTTPException(422,'연결 키가 중복되어 행이 늘어납니다. 관계를 확인하거나 many_to_many를 명시해 주세요.')
    used=set(left); aliases={}
    for name in right:
        alias=name
        while alias in used: alias='right__'+alias
        aliases[name]=alias; used.add(alias)
    definition={**spec.model_dump(),'kind':'join','left_columns':list(left),'right_columns':aliases}
    return storage.register(spec.name,definition)


def create_pivot(identifier, spec: PivotSpec):
    columns=describe(identifier)
    if len(set(spec.rows)) != len(spec.rows): raise HTTPException(422,'행 기준 열을 중복해서 선택할 수 없습니다.')
    for col in spec.rows+[spec.column,spec.value]:
        if col not in columns: raise HTTPException(422,f'열이 없습니다: {col}')
    if spec.column in spec.rows: raise HTTPException(422,'열 피벗 기준과 행 기준은 달라야 합니다.')
    if spec.aggregation!='count' and not engine.numeric(columns[spec.value]): raise HTTPException(422,'집계 값에는 수치형 열이 필요합니다.')
    clause=engine.where(spec.filters,columns)
    values=list(dict.fromkeys(spec.values))
    if not values:
        with engine.session() as connection:
            rows=connection.execute(f'SELECT DISTINCT CAST({engine.ident(spec.column)} AS VARCHAR) AS key FROM ({engine.source(identifier)}) WHERE ({clause}) AND {engine.ident(spec.column)} IS NOT NULL ORDER BY key LIMIT 51').fetchall()
        values=[row[0] for row in rows]
        if len(values)>50: raise HTTPException(422,'피벗 열은 최대 50개입니다. 필터나 피벗 값을 지정해 주세요.')
    if not values or set(values)&set(spec.rows): raise HTTPException(422,'피벗 값은 비어 있거나 행 열 이름과 겹칠 수 없습니다.')
    definition={**spec.model_dump(),'kind':'pivot','source_id':identifier,'values':values,'source_columns':columns}
    return storage.register(spec.name,definition)


def table_query(identifier, spec: TableQuery):
    columns=describe(identifier)
    selected=spec.columns or list(columns)
    if len(set(selected))!=len(selected) or any(col not in columns for col in selected): raise HTTPException(422,'조회할 열을 확인해 주세요.')
    clause=engine.where(spec.filters,columns)
    with engine.session() as connection:
        data=engine.rows(connection,f'SELECT {",".join(engine.ident(c) for c in selected)} FROM ({engine.source(identifier)}) WHERE {clause} LIMIT {spec.limit+1} OFFSET {spec.offset}')
    return {'columns':selected,'rows':data[:spec.limit],'returned_rows':min(len(data),spec.limit),'has_more':len(data)>spec.limit,'limit':spec.limit,'offset':spec.offset}
