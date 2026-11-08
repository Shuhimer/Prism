"""Data-only KS input, native group identity and bounded cohort helpers."""
import numpy as np
from fastapi import HTTPException
from ... import engine as e
from .categorical import _key,_labels,_sort_key,allowed_dtype

MAX_ROWS=10000


def validate_settings(request,features=None):
    if request.execution_mode not in {'auto','exact','sample'}:
        raise HTTPException(422,'Two-sample KS supports auto, exact or within-group sample execution.')
    if request.persist_model or request.tuning.enabled or request.scenario_run_id or request.scenario is not None:
        raise HTTPException(422,'Two-sample KS does not support model storage, scenarios or parameter search.')
    if features is not None and (len(features)!=1 or not request.group or request.group in features):
        raise HTTPException(422,'Each KS comparison requires one numeric measurement and a different group column.')


def _dtype(columns,name):
    value=columns[name]
    return str(value.get('dtype','')) if isinstance(value,dict) else str(value)


def native_value(value,dtype):
    # DuckDB FLOAT is Float32, but fetchall promotes it to a Python float.
    return np.float32(value) if dtype.upper() in {'FLOAT','FLOAT32','REAL'} else value


def groups_sql(connection,source,request,columns):
    validate_settings(request,request.features)
    if request.group not in columns or not allowed_dtype(_dtype(columns,request.group)):
        raise HTTPException(422,'KS group must be an existing scalar text, boolean or numeric column; temporal/nested/binary groups are unsupported.')
    g=e.ident(request.group);v=e.finite(request.features[0]);dtype=_dtype(columns,request.group)
    where=f'{v} IS NOT NULL AND {g} IS NOT NULL'
    if e.numeric(dtype):where+=f' AND isfinite({g})'
    # Native fetch is required: Arrow maps UHUGEINT max to Decimal(-1).
    rows=connection.execute(f'SELECT {g},CAST({g} AS VARCHAR),count(*) FROM ({source}) AS raw_input WHERE {where} GROUP BY {g} ORDER BY {g} LIMIT 3').fetchall()
    if len(rows)!=2:raise HTTPException(422,'Two-sample KS requires exactly two groups with at least one finite measurement each.')
    ordered=sorted([(_key(native_value(value,dtype)),str(raw_label),int(n)) for value,raw_label,n in rows],key=lambda row:_sort_key(row[0]))
    labels=_labels([row[0] for row in ordered])
    terms=','.join(f'count(*) FILTER(WHERE {e.category(request.group)}={e.literal(row[1])}) AS n{i}' for i,row in enumerate(ordered))
    sources=connection.execute(f'SELECT {terms} FROM ({source}) AS raw_input').fetchone()
    return [{'key':key,'raw_label':raw_label,'label':label,'source_rows':int(sources[i]),'eligible_rows':n,'selected_rows':n}
            for i,((key,raw_label,n),label) in enumerate(zip(ordered,labels))]


def groups_frame(frame,request):
    validate_settings(request,request.features)
    if request.group not in frame:raise HTTPException(422,'Choose an existing group column.')
    values=frame[request.features[0]].to_numpy(dtype=np.float64,na_value=np.nan)
    keys=[_key(value) for value in frame[request.group].to_numpy()]
    sources={};eligible={}
    for key,valid in zip(keys,np.isfinite(values)):
        if key is None:continue
        sources[key]=sources.get(key,0)+1
        if valid:eligible[key]=eligible.get(key,0)+1
    ordered=sorted(eligible,key=_sort_key)
    if len(ordered)!=2:raise HTTPException(422,'Two-sample KS requires exactly two groups with at least one finite measurement each.')
    labels=_labels(ordered)
    records=[{'key':key,'label':label,'source_rows':sources[key],'eligible_rows':eligible[key],'selected_rows':eligible[key]} for key,label in zip(ordered,labels)]
    valid=np.array([key is not None for key in keys]) & np.isfinite(values)
    return records,keys,valid


def public_groups(records,selected=None):
    return [{'label':r['label'],'source_rows':r['source_rows'],'eligible_rows':r['eligible_rows'],
             'selected_rows':int(selected[i]) if selected is not None else r['eligible_rows']} for i,r in enumerate(records)]


def frame_from_query(connection,query,group,dtype):
    import pandas as pd
    cursor=connection.execute(query)
    names=[column[0] for column in cursor.description]
    rows=cursor.fetchall()  # Caller supplies LIMIT <=10,001; never raw source rows.
    frame=pd.DataFrame.from_records(rows,columns=names,coerce_float=False)
    position=names.index(group)
    values=[row[position] for row in rows]
    frame[group]=pd.Series([native_value(v,dtype) for v in values],dtype=np.float32 if dtype.upper() in {'FLOAT','FLOAT32','REAL'} else object)
    return frame
