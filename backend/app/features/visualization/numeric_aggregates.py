"""Bounded native group reductions with explicit source/display accounting."""
from decimal import Decimal,localcontext
import math
import re
from fastapi import HTTPException
from ... import engine as e

COMPOSITION={'pie','donut','funnel','treemap'}


def number(value):
    if value is None:return None,'empty',None
    f=float(value)
    status='overflow' if not math.isfinite(f) else 'underflow' if f==0 and value!=0 else 'finite'
    return f if status=='finite' else None,status,format(value,'.40g')


def fields(value,prefix='value'):
    v,status,text=number(value)
    return {prefix:v,prefix+'_status':status,prefix+'_text':text}


def _reduce(source,base,keys,specs):
    """At most bounded groups leave SQL; float coefficients are shifted/summed
    as BIGNUM. Float exponent summaries stream in fixed-size batches; only one running Decimal per displayed group is retained in Python.
    """
    joins=[];terms=[*map(e.ident,keys),'count(*) AS source_count'];units={};medians=[]
    for i,(alias,column,aggregation) in enumerate(specs):
        dtype=source.columns[column].upper();native=f'b.v{i}';finite=f'b.f{i}'
        terms.append(f'count({finite}) AS n{i}')
        if aggregation in {'sum','mean'}:
            decimal=re.match(r'DECIMAL\(\d+,\s*(\d+)\)',dtype)
            if decimal:
                coefficient=f"CAST(replace(CAST({native} AS VARCHAR),'.','') AS BIGNUM)";units[i]=Decimal(10)**-int(decimal.group(1))
            elif 'INT' in dtype:
                coefficient=f'CAST({native} AS BIGNUM)';units[i]=Decimal(1)
            else:
                # DuckDB BIGNUM multiplication coerces to DOUBLE. Keep exact
                # exponent-bin sums in SQL and stream bounded summaries instead.
                units[i]=None
                terms.append(f'NULL::VARCHAR AS a{i}')
                continue
            terms.append(f'CAST(sum({coefficient}) FILTER(WHERE {finite} IS NOT NULL) AS VARCHAR) AS a{i}')
        elif aggregation=='count':terms.append(f'CAST(count({finite}) AS VARCHAR) AS a{i}')
        elif aggregation=='distinct_count':terms.append(f'CAST(count(DISTINCT {native}) AS VARCHAR) AS a{i}')
        elif aggregation in {'min','max'}:
            selected=native if 'INT' in dtype or dtype.startswith('DECIMAL') else finite
            terms.append(f'CAST({aggregation}({selected}) FILTER(WHERE {finite} IS NOT NULL) AS VARCHAR) AS a{i}')
        elif aggregation=='median':
            terms.append(f'NULL::VARCHAR AS a{i}');medians.append((i,alias,column,dtype))
        else:raise HTTPException(422,'Unsupported aggregate.')
    query=f'SELECT {",".join(terms)} FROM ({base}) b '+ ' '.join(joins)+(f' GROUP BY {",".join(map(e.ident,keys))}' if keys else '')
    cursor=source.connection.execute(query);names=[v[0] for v in cursor.description];rows=[dict(zip(names,row)) for row in cursor.fetchall()]
    with localcontext() as context:
        context.prec=1600
        for row in rows:
            row['_values']={}
            for i,(alias,column,aggregation) in enumerate(specs):
                text=row.pop(f'a{i}');n=row.pop(f'n{i}')
                value=Decimal(text) if text is not None else Decimal(0) if aggregation in {'sum','count','distinct_count'} else None
                if i in units and units[i] is not None and value is not None:value*=units[i]
                if aggregation=='mean' and value is not None:value=value/n if n else None
                row['_values'][alias]={'value':value,'contributing_count':n}
        mapping={tuple(row[key] for key in keys):row for row in rows}
        for i,(alias,column,aggregation) in enumerate(specs):
            if i not in units or units[i] is not None:continue
            exponent=f'CASE WHEN f{i}=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(f{i})))-54 AS INTEGER)) END'
            bins=f'SELECT {",".join(map(e.ident,keys))+"," if keys else ""}{exponent} AS exponent,CAST(sum(CAST(CAST(f{i}/pow(2.0,({exponent})) AS BIGINT) AS BIGNUM)) AS VARCHAR) AS coefficient FROM ({base}) WHERE f{i} IS NOT NULL GROUP BY '+(','.join(map(e.ident,keys))+',' if keys else '')+'exponent'
            cursor=source.connection.execute(bins);totals={};powers={}
            while True:
                batch=cursor.fetchmany(256)
                if not batch:break
                for item in batch:
                    key=tuple(item[:-2]);power=int(item[-2])
                    if power not in powers:powers[power]=Decimal.from_float(math.ldexp(1.,power))
                    totals[key]=totals.get(key,Decimal(0))+Decimal(item[-1])*powers[power]
            for key,row in mapping.items():
                n=row['_values'][alias]['contributing_count']
                total=totals.get(key,Decimal(0))
                row['_values'][alias]['value']=total/n if aggregation=='mean' and n else None if aggregation=='mean' else total
        for i,alias,column,dtype in medians:
            measure=f'v{i}' if 'INT' in dtype or dtype.startswith('DECIMAL') else f'f{i}'
            partition=f'PARTITION BY {",".join(map(e.ident,keys))} ' if keys else ''
            ranked=f'SELECT {",".join(map(e.ident,keys))+"," if keys else ""}{measure} AS v,row_number() OVER({partition}ORDER BY {measure}) AS rn,count(*) OVER({partition.strip()}) AS n FROM ({base}) WHERE f{i} IS NOT NULL'
            exact_native='INT' in dtype or dtype.startswith('DECIMAL')
            selected='CAST(v AS VARCHAR)' if exact_native else 'v'
            chosen=source.connection.execute(f'SELECT {",".join(map(e.ident,keys))+"," if keys else ""}{selected} FROM ({ranked}) WHERE rn IN ((n+1)//2,(n+2)//2)').fetchall()
            middle={}
            for record in chosen:
                value=Decimal(record[-1]) if exact_native else Decimal.from_float(float(record[-1]))
                middle.setdefault(tuple(record[:-1]),[]).append(value)
            for key,values in middle.items():mapping[key]['_values'][alias]['value']=sum(values)/len(values)
    return rows


def _negative_full_group(source,key_expressions):
    """Validate all aggregate signs, streaming one group at a time. This full
    grouping/sort may spill; bounded Python state is not constant SQL work.
    """
    from ..metrics.expressions import ACTIVE
    active=ACTIVE.get();ratio=bool(active and active.get('calculation')=='ratio')
    if active and active.get('calculation')=='distinct_count':return False
    specs=[(source.config.y,source.config.aggregation)]
    if ratio:specs=[(active['measure'],active['aggregation']),(active['denominator'],active['denominator_aggregation'])]
    if not ratio and specs[0][1]=='count':return False
    keys=[name for name,_ in key_expressions];prefix=','.join(map(e.ident,keys))
    selection=','.join(f'{expression} AS {e.ident(name)}' for name,expression in key_expressions)
    where=f' WHERE {source.x()} IS NOT NULL' if source.axis!='category' else ''
    arms=[]
    for tag,(column,aggregation) in enumerate(specs):
        dtype=source.columns[column].upper();native=e.ident(column)
        measure=native if ratio and aggregation=='count' or not e.numeric(dtype) else e.finite(column)
        base=f'SELECT {selection},{native} AS v,{measure} AS f FROM ({source.sql}){where}'
        if aggregation in {'sum','mean'}:
            decimal=re.match(r'DECIMAL\(\d+,\s*(\d+)\)',dtype)
            if decimal or 'INT' in dtype:
                coefficient="CAST(replace(CAST(v AS VARCHAR),'.','') AS BIGNUM)" if decimal else 'CAST(v AS BIGNUM)'
                arms.append(f'SELECT {prefix},{tag} AS tag,NULL::INTEGER AS exponent,CAST(sum({coefficient}) FILTER(WHERE f IS NOT NULL) AS VARCHAR) AS coefficient FROM ({base}) GROUP BY {prefix}')
            else:
                exponent='CASE WHEN f=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(f)))-54 AS INTEGER)) END'
                arms.append(f'SELECT {prefix},{tag} AS tag,{exponent} AS exponent,CAST(sum(CAST(CAST(f/pow(2.0,({exponent})) AS BIGINT) AS BIGNUM)) AS VARCHAR) AS coefficient FROM ({base}) WHERE f IS NOT NULL GROUP BY {prefix},exponent')
        elif aggregation=='count':
            arms.append(f'SELECT {prefix},{tag} AS tag,NULL::INTEGER AS exponent,CAST(count(f) AS VARCHAR) AS coefficient FROM ({base}) GROUP BY {prefix}')
        elif aggregation in {'min','max'}:
            chosen='v' if 'INT' in dtype or dtype.startswith('DECIMAL') else 'f'
            arms.append(f'SELECT {prefix},{tag} AS tag,NULL::INTEGER AS exponent,CAST({aggregation}({chosen}) FILTER(WHERE f IS NOT NULL) AS VARCHAR) AS coefficient FROM ({base}) GROUP BY {prefix}')
        else:
            chosen='v' if 'INT' in dtype or dtype.startswith('DECIMAL') else 'f'
            ranked=f'SELECT {prefix},{chosen} AS v,row_number() OVER(PARTITION BY {prefix} ORDER BY {chosen}) AS rn,count(*) OVER(PARTITION BY {prefix}) AS n FROM ({base}) WHERE f IS NOT NULL'
            arms.append(f'SELECT {prefix},{tag} AS tag,NULL::INTEGER AS exponent,CAST(v AS VARCHAR) AS coefficient FROM ({ranked}) WHERE rn IN ((n+1)//2,(n+2)//2)')
    cursor=source.connection.execute('SELECT * FROM ('+' UNION ALL '.join(arms)+f') ORDER BY {prefix},tag,exponent')
    current=None;totals={};powers={}
    def negative():
        a=totals.get(0,Decimal(0))
        if not ratio:return a<0
        b=totals.get(1,Decimal(0))
        return bool(a and b and (a<0)!=(b<0))
    with localcontext() as context:
        context.prec=1600
        while True:
            batch=cursor.fetchmany(256)
            if not batch:break
            for row in batch:
                key=tuple(row[:len(keys)])
                if current is not None and key!=current:
                    if negative():return True
                    totals={}
                current=key;tag,exponent,coefficient=row[-3:]
                if coefficient is None:continue
                value=Decimal(coefficient)
                if exponent is not None:
                    if exponent not in powers:powers[exponent]=Decimal.from_float(math.ldexp(1.,exponent))
                    value*=powers[exponent]
                totals[tag]=totals.get(tag,Decimal(0))+value
        return negative()


def collect(source,key_expressions,specs,limit,*,partial=False,nonnegative=False):
    keys=[name for name,_ in key_expressions]
    active=None
    from ..metrics.expressions import ACTIVE
    active=ACTIVE.get()
    original_specs=list(specs);ratio=None
    if active and active.get('calculation','aggregate')!='aggregate':
        specs=list(specs)
        for index,(alias,column,aggregation) in enumerate(specs):
            if column==active['measure']:
                if active['calculation']=='distinct_count':specs[index]=(alias,column,'distinct_count')
                else:
                    ratio=alias
                    specs[index]=(alias,column,active['aggregation'])
                    specs.append(('__denominator',active['denominator'],active['denominator_aggregation']))
                break
    select=[f'{expression} AS {e.ident(name)}' for name,expression in key_expressions]
    for i,(_,column,aggregation) in enumerate(specs):
        native_count=aggregation=='distinct_count' or bool(active and active.get('calculation')=='ratio' and aggregation=='count')
        observed=e.ident(column) if native_count or not e.numeric(source.columns[column]) else e.finite(column)
        select.extend([f'{e.ident(column)} AS v{i}',f'{observed} AS f{i}'])
    where=f' WHERE {source.x()} IS NOT NULL' if source.axis!='category' else ''
    base=f'SELECT {",".join(select)} FROM ({source.sql}){where}'
    grouped=f'SELECT {",".join(map(e.ident,keys))},count(*) AS source_count,count(f0) AS n FROM ({base}) GROUP BY {",".join(map(e.ident,keys))}'
    initial=source.connection.execute(f'SELECT *,count(*) OVER() AS total_groups,sum(source_count) OVER() AS full_rows,sum(n) OVER() AS full_n FROM ({grouped}) ORDER BY {",".join(map(e.ident,keys))} LIMIT {limit+1}').fetchall()
    if not initial:raise HTTPException(422,'No valid aggregate groups.')
    total=int(initial[0][-3]);fullrows=int(initial[0][-2]);fulln=int(initial[0][-1])
    if total>limit and (not partial or source.config.kind in COMPOSITION):
        raise HTTPException(422,f'This chart has {total} aggregate groups, exceeding the {limit} display limit. Filter categories or use a coarser grouping; partial compositions are not silently renormalized.')
    if partial and total>limit and nonnegative and _negative_full_group(source,key_expressions):
        raise HTTPException(422,'This chart requires non-negative exact aggregate values, including omitted categories.')
    chosen=initial[:limit]
    # A complete group set already bounds the reduction. Rejoining every key
    # needlessly copies category strings into each reduction query and builds a
    # hash join, including for the extra Float64 exponent/median passes.
    bounded=base
    if total>limit:
        values=','.join('('+','.join(e.literal(v) for v in row[:len(keys)])+')' for row in chosen)
        selected=f'(VALUES {values}) AS s({",".join(map(e.ident,keys))})'
        join=' AND '.join(f'b.{e.ident(key)} IS NOT DISTINCT FROM s.{e.ident(key)}' for key in keys)
        bounded=f'SELECT b.* FROM ({base}) b JOIN {selected} ON {join}'
    rows=_reduce(source,bounded,keys,specs)
    positions={tuple(row[:len(keys)]):i for i,row in enumerate(chosen)}
    rows.sort(key=lambda row:positions[tuple(row[k] for k in keys)])
    if ratio:
        for row in rows:
            a=row['_values'][ratio]['value'];b=row['_values']['__denominator']['value']
            # SQL SUM over no finite contributors is NULL for a saved ratio,
            # while legacy ordinary chart SUM deliberately retains zero.
            if active['aggregation']=='sum' and not row['_values'][ratio]['contributing_count']:a=None
            row['_values'][ratio]['value']=a/b if a is not None and b else None
    if nonnegative and any(item['value'] is not None and item['value']<0 for row in rows for alias,item in row['_values'].items() if not alias.startswith('__')):
        raise HTTPException(422,'This chart requires non-negative aggregate values.')
    additive=not ratio and original_specs[0][2] in {'sum','count'} and not(active and active.get('calculation')=='distinct_count')
    full=None;displayed=None;omitted=None
    with localcontext() as context:
        context.prec=1600
        displayed=sum((row['_values'][specs[0][0]]['value'] or Decimal(0) for row in rows),Decimal(0)) if additive else None
        if additive:
            full=displayed if total<=limit else _reduce(source,base,[],[specs[0]])[0]['_values'][specs[0][0]]['value']
            omitted=full-displayed
    receipt={'method':source.config.aggregation,'source_rows':fullrows,'contributing_rows':fulln,'excluded_rows':fullrows-fulln,'full_groups':total,'displayed_groups':len(rows),'omitted_groups':total-len(rows),'display_limit':limit,'overflow_policy':'bounded_prefix_with_exact_omissions' if partial and total>limit else 'complete_bounded_groups',
        'denominator_scope':'full_filtered_groups' if additive and total<=limit else 'not_applicable_to_nonadditive' if not additive else 'no_percentage_encoding_on_partial_groups','additive_mass':additive,
        **fields(full,'full_value'),**fields(displayed,'displayed_value'),**fields(omitted,'omitted_value'),
        'calculation':active.get('calculation','aggregate') if active else 'aggregate',
        'numeric_policy':'Native integer/Decimal coefficient sums; exact Float64 binary coefficient sums; full finite contributions; Float64 display with original-unit text/status. Full grouping/scans may spill; bounded output is not constant-cost work.'}
    details=[]
    for index,row in enumerate(rows):
        item=row['_values'][original_specs[0][0]]
        details.append({'index':index,**{key:row[key] for key in keys},'source_count':row['source_count'],'contributing_count':item['contributing_count'],'excluded_count':row['source_count']-item['contributing_count'],**fields(item['value'])})
    receipt['groups']=details
    return rows,receipt
