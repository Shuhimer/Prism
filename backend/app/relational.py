"""Construct validated, reusable join and virtual-pivot dataset definitions."""
from fastapi import HTTPException
from . import engine, storage
from .query_models import JoinSpec, PivotSpec, TableQuery


def describe(identifier):
    return {column['name']:column['dtype'] for column in storage.metadata_profile(identifier)['columns']}


def numeric_join_family(dtype):
    """Only widen within exact integer or floating-point key families.

    A float comparison can round an integer above 2**53 or a precise Decimal,
    producing false matches. Decimal keys retain their declared precision/scale.
    """
    value=dtype.upper().replace(' ','')
    if value.startswith(('DECIMAL','NUMERIC','NUMBER')):return value
    return 'float' if value.startswith(('FLOAT','DOUBLE','REAL')) else 'integer'


@storage.pinned_entry
def create_join(spec: JoinSpec):
    pins=[{'dataset_id':identifier,'version_id':storage.resolve_identifier(identifier)} for identifier in (spec.left_id,spec.right_id) if storage.resolve_identifier(identifier)!=identifier]
    spec=spec.model_copy(update={'left_id':storage.resolve_identifier(spec.left_id),'right_id':storage.resolve_identifier(spec.right_id)})
    left_info,right_info=storage.get(spec.left_id),storage.get(spec.right_id)
    left={col['name']:col['dtype'] for col in left_info['columns']};right={col['name']:col['dtype'] for col in right_info['columns']}
    left_null={col['name'] for col in left_info['columns'] if col['missing']==left_info['rows']}
    right_null={col['name'] for col in right_info['columns'] if col['missing']==right_info['rows']}
    for key in spec.keys:
        if key.left not in left or key.right not in right: raise HTTPException(422,'연결 키를 확인해 주세요.')
        if engine.numeric(left[key.left]) != engine.numeric(right[key.right]) and key.left not in left_null and key.right not in right_null: raise HTTPException(422,'연결 키의 자료형이 호환되지 않습니다. 문자열/수치형 키를 맞춰 주세요.')
        if key.left not in left_null and key.right not in right_null and engine.numeric(left[key.left]) and engine.numeric(right[key.right]) and numeric_join_family(left[key.left])!=numeric_join_family(right[key.right]):
            raise HTTPException(422,'Numeric Join keys must use compatible types without lossy conversion. Prepare matching column types first.')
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
    definition={**spec.model_dump(),'pinned_dependencies':pins,'kind':'join','null_join_key':any(key.left in left_null or key.right in right_null for key in spec.keys),'left_columns':list(left),'right_columns':aliases}
    return storage.register(spec.name,definition)


@storage.pinned_entry
def create_pivot(identifier, spec: PivotSpec):
    original=identifier;identifier=storage.resolve_identifier(identifier)
    pins=[{'dataset_id':original,'version_id':identifier}] if original!=identifier else []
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
    definition={**spec.model_dump(),'pinned_dependencies':pins,'kind':'pivot','source_id':identifier,'values':values,'source_columns':columns}
    return storage.register(spec.name,definition)


@storage.pinned_entry
def table_query(identifier, spec: TableQuery, *, profile=None, definition=None):
    if profile is None:
        profile=storage.metadata_profile(identifier) if spec.related_filters else storage.get(identifier, dimensions_only=True)
    columns={column['name']:column['dtype'] for column in profile['columns']}
    selected,limit,window=engine.query_window(columns,spec)
    from .features.tables import operations as table_operations, paging
    clause=table_operations.sql_where(spec,columns)
    if definition is None:
        definition=storage.definition(identifier)
    filtered=bool(spec.filters or spec.related_filters or spec.table_filters)
    row_order='user_sorted' if spec.sort else 'snapshot' if definition['kind']=='file' else 'lexicographic_all_columns'
    if not selected:
        return {'columns':[],'rows':[],'returned_rows':0,'has_more':False,'limit':limit,'offset':spec.offset,**window,'row_order':row_order,'total_rows':None if filtered else profile['rows']}
    key=paging.count_key(identifier,spec,definition,'duckdb') if filtered else None
    with engine.session() as connection:
        names,descending,ordinal=(),(),None
        if row_order!='snapshot':
            names,descending,ordinal=table_operations.ordering(spec,columns,physical_profile=profile if definition['kind']=='file' else None)
        # A snapshot scan or ordinal needs a single ordered reader. Other
        # explicit ordering plans can use the configured parallel spill.
        if row_order=='snapshot' or ordinal is not None:
            connection.execute('SET threads=1')
            connection.execute('SET preserve_insertion_order=true')
        if ordinal is None:
            source=engine.source(identifier,as_relation=True)
        else:
            from .features.relationships.execution import sql as apply_relationships
            scan=engine.source(identifier,seen=set(),as_relation=True)
            projection='*'
            if not spec.related_filters:
                required=list(dict.fromkeys([*selected,*names[:-1],
                                              *(item.column for item in spec.filters),
                                              *(item.column for item in spec.table_filters)]))
                projection=','.join(engine.ident(name) for name in required)
            indexed=f'SELECT {projection},row_number() OVER () AS {engine.ident(ordinal)} FROM {scan}'
            source=f'({apply_relationships(identifier,indexed)})'
        ordering='' if row_order=='snapshot' else ' ORDER BY '+','.join(f'{engine.ident(c)} {"DESC" if desc else "ASC"} NULLS LAST' for c,desc in zip(names,descending))
        data=engine.rows(connection,f'SELECT {",".join(engine.ident(c) for c in selected)} FROM {source} WHERE {clause}{ordering} LIMIT {limit+1} OFFSET {spec.offset}',exact_decimals=True)
        total_rows=profile['rows']
        if filtered:
            total_rows = paging.filtered_total(
                key, offset=spec.offset, limit=limit, page_size=len(data),
                count=lambda: int(connection.execute(f'SELECT count(*) FROM {source} WHERE {clause}').fetchone()[0]),
            )
    return {'columns':selected,'column_types':{c:columns[c] for c in selected},'rows':data[:limit],'returned_rows':min(len(data),limit),'has_more':len(data)>limit,'limit':limit,'offset':spec.offset,**window,'total_rows':total_rows,'row_order':row_order}
