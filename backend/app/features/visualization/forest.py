"""Row-preserving supplied estimates/intervals; no fitted uncertainty or aggregation."""
from collections import Counter
from decimal import Decimal,localcontext
import json
import math
from fastapi import HTTPException
from ... import engine as e
from ...charts import selection
from ..analytics.categorical import allowed_dtype

MAX_ROWS=500


def _key(name,dtype):
    col=e.ident(name)
    return f"CASE WHEN {col}=0 THEN '0.0' ELSE CAST({col} AS VARCHAR) END" if dtype.upper() in {'FLOAT','REAL','DOUBLE','FLOAT4','FLOAT8'} else f'CAST({col} AS VARCHAR)'


def _condition(name,value,dtype):
    values=[value]
    if value is not None and dtype.upper() in {'FLOAT','REAL','DOUBLE','FLOAT4','FLOAT8'}:
        if value.lower()=='nan':values=['nan','NaN']
        elif Decimal(value)==0:values=['0.0','-0.0']
    return {'column':name,'operator':'in','values':values}


def _number(value):
    raw=float(value)
    return raw if math.isfinite(raw) else None,'overflow' if not math.isfinite(raw) else 'underflow' if raw==0 and value!=0 else 'finite'


def run(source,result):
    c=source.config
    roles=[c.x,c.y,c.lower,c.upper]
    if any(not role or role not in source.columns for role in roles):
        raise HTTPException(422,'Reported intervals require a label, estimate, supplied lower and supplied upper column.')
    types=[source.connection.execute(f'DESCRIBE SELECT {e.ident(role)} FROM ({source.sql})').fetchone()[1] for role in roles]
    if not allowed_dtype(types[0]) or not all(e.numeric(dtype) for dtype in types[1:]):
        raise HTTPException(422,'Forest labels must be scalar categories and estimate/lower/upper must be numeric.')
    if c.metric is not None or c.group or c.measures or c.dimensions:
        raise HTTPException(422,'Forest preserves supplied rows without metric formulas, grouping or extra dimensions.')
    if c.forest_reference not in (None,0,1):
        raise HTTPException(422,'Select no reference, reference zero, or reference one.')
    estimate,lower,upper=map(e.ident,roles[1:])
    missing=f'({estimate} IS NULL OR {lower} IS NULL OR {upper} IS NULL)'
    finite=f'(isfinite({estimate}) AND isfinite({lower}) AND isfinite({upper}))'
    valid=f'NOT {missing} AND {finite} AND {lower}<={upper}'
    original=f'({source.sql}) AS reported_intervals'
    stats=source.rows(f'''SELECT count(*) AS n,count(*) FILTER(WHERE {missing}) AS missing,
        count(*) FILTER(WHERE NOT {missing} AND NOT {finite}) AS nonfinite,
        count(*) FILTER(WHERE NOT {missing} AND {finite} AND {lower}>{upper}) AS reversed,
        count(*) FILTER(WHERE {valid}) AS valid FROM {original}''')[0]
    if stats['valid']>MAX_ROWS:
        raise HTTPException(422,'Reported interval forest supports at most 500 full valid rows. Filter reported estimates; no hidden thinning, sampling or category averaging is applied.')
    if not stats['valid']:
        raise HTTPException(422,f'No finite ordered reported intervals remain: missing={stats["missing"]}, nonfinite={stats["nonfinite"]}, reversed={stats["reversed"]}. Prepare or filter supplied rows.')
    fields=','.join(f'{_key(role,dtype)} AS k{i}' for i,(role,dtype) in enumerate(zip(roles,types)))
    rows=source.rows(f'SELECT {fields} FROM {original} WHERE {valid} ORDER BY 1 NULLS FIRST,{estimate},{lower},{upper} LIMIT {MAX_ROWS+1}')
    if len(rows)>MAX_ROWS:
        raise HTTPException(422,'Reported interval forest exceeds 500 full valid rows.')
    has_null=any(row['k0'] is None for row in rows)
    tuples=Counter(tuple(row[f'k{i}'] for i in range(4)) for row in rows)
    data,choices=[],[]
    with localcontext() as context:
        context.prec=1600
        values=[Decimal(row[f'k{i}']) for row in rows for i in [1,2,3]]
        if any(Decimal(row['k2'])>Decimal(row['k3']) for row in rows):
            raise HTTPException(422,'Reported bounds reverse under original numeric text; align mixed numeric endpoint types before drawing.')
        if c.forest_reference is not None:values.append(Decimal(c.forest_reference))
        lo,hi=min(values),max(values)
        width=hi-lo
        magnitude=max(abs(lo),abs(hi))
        origin=lo if width and lo*hi>0 and magnitude>width*1000000 else Decimal(0)
        extent=max(abs(lo-origin),abs(hi-origin))
        scale=Decimal(10)**max(-300,min(300,extent.adjusted())) if extent and (extent>Decimal('1e6') or extent<Decimal('1e-6')) else Decimal(1)
        limited=0
        for lane,row in enumerate(rows):
            label='(결측)' if row['k0'] is None else json.dumps(row['k0'],ensure_ascii=False) if has_null or row['k0']=='' else row['k0']
            item={'lane':lane,'label':label,'category_value':row['k0'],'matching_tuple_rows':tuples[tuple(row[f'k{i}'] for i in range(4))]}
            for name,index in [('estimate',1),('lower',2),('upper',3)]:
                value=Decimal(row[f'k{index}'])
                coordinate,status=_number((value-origin)/scale)
                raw,raw_status=_number(value)
                item.update({name:coordinate,name+'_text':row[f'k{index}'],name+'_status':raw_status,name+'_raw':raw,name+'_coordinate_status':status})
                limited+=status!='finite'
            item.update(x=item['estimate'],value=item['estimate'])
            data.append(item)
            choices.append(selection(f'{label} · supplied estimate {row["k1"]}, interval [{row["k2"]}, {row["k3"]}] · all matching tuples',*[_condition(role,row[f'k{i}'],dtype) for i,(role,dtype) in enumerate(zip(roles,types))]))
        reference=float((Decimal(c.forest_reference)-origin)/scale) if c.forest_reference is not None else None
    result.update(data=data,selections=choices,x_axis_type='value',y_axis_type='category',x_label=c.y,y_label=c.x,
                  forest={'source_rows':stats['n'],'valid_rows':stats['valid'],'displayed_rows':len(data),'excluded_rows':stats['n']-stats['valid'],
                          'exclusions':{'missing_numeric':stats['missing'],'nonfinite_numeric':stats['nonfinite'],'reversed_bounds':stats['reversed']},
                          'row_limit':MAX_ROWS,'reference_value':c.forest_reference,'reference_coordinate':reference,'coordinate_scale':float(scale),'coordinate_scale_text':str(scale),'coordinate_origin_text':str(origin),
                          'coordinate_type':'affine_engineering_float64','coordinate_limited_values':limited,'display_policy':'all_valid_rows','lane_identity':'ordinal_not_source_id','brush':False,
                          'interval_definition':'Supplied lower/upper per original row; no interval fitting, aggregation or inferred confidence level.',
                          'selection_scope':'Original label AND estimate AND lower AND upper; all identical native tuples.',
                          'projection_warning':'Original numeric text and native membership keys are retained; affine Float64 display may merge fine distinctions across very different magnitudes.'})
    result['note']='Full valid reported rows · Supplied interval bounds, not fitted confidence intervals · Duplicate labels retain separate lanes · Invalid numeric rows counted explicitly · Reference is an annotation; no derived brush/source row ID'
    return result
