"""Spill-capable distribution summaries with the same observation contract."""
import numpy as np
from ... import engine


def summarize(identifier,spec):
    from ... import storage
    import re
    from ..tables.operations import sql_where
    from ...query_models import TableQuery
    materialized=storage.definition(identifier)['kind']=='file'
    with engine.session() as conn:
        source_sql=engine.source(identifier)
        columns=engine.schema(conn,source_sql)
        if spec.column not in columns:
            from fastapi import HTTPException
            raise HTTPException(422,'Unknown distribution column')
        if re.search(r'\[\]|\b(?:ARRAY|STRUCT|LIST|MAP|UNION|BLOB|BINARY)\b',columns[spec.column],re.I):
            from .distributions import unavailable
            return unavailable()
        numeric=engine.numeric(columns[spec.column])
        clause=sql_where(TableQuery(filters=spec.filters,table_filters=spec.table_filters),columns)
        raw_source=f'SELECT * FROM ({source_sql}) WHERE {clause}'
        source=f'SELECT {engine.ident(spec.column)} AS value FROM ({raw_source})'
        if materialized and spec.mode!='all':
            conn.execute('SET threads=1')
            conn.execute('SET preserve_insertion_order=true')
        total=None if spec.mode=='all' else conn.execute(f'SELECT count(*) FROM ({source})').fetchone()[0]
        mode=('random' if total>100000 else 'all') if spec.mode=='auto' else spec.mode
        n=min(total,spec.row_limit) if total is not None else 0;selected=source
        if mode!='all' and n<total:
            # Joins/pivots do not preserve input order. Use the same canonical
            # whole-row order for every column so sampled indices stay aligned.
            order='' if materialized else 'ORDER BY '+','.join(engine.ident(name) for name in columns)
            indexed=f'SELECT {engine.ident(spec.column)} AS value,row_number() OVER ({order})-1 AS ordinal FROM ({raw_source})'
            if mode=='random':
                indices=np.random.default_rng(42).choice(total,size=n,replace=False).tolist()
                conn.execute(f'CREATE TEMP TABLE observed AS SELECT value FROM ({indexed}) WHERE ordinal IN (SELECT unnest(?::BIGINT[]))',[indices])
            else:
                condition=f'ordinal<{n}' if mode=='first' else f'ordinal>={total-n}'
                conn.execute(f'CREATE TEMP TABLE observed AS SELECT value FROM ({indexed}) WHERE {condition}')
            selected='SELECT value FROM observed'
        valid='value IS NOT NULL AND isfinite(TRY_CAST(value AS DOUBLE))' if numeric else 'value IS NOT NULL'
        stats=conn.execute(f'SELECT count(*),count(*) FILTER(WHERE value IS NULL),count(*) FILTER(WHERE {valid})'+(f',min(value) FILTER(WHERE {valid}),max(value) FILTER(WHERE {valid})' if numeric else '')+f' FROM ({selected})').fetchone()
        count,missing,usable=stats[:3]
        if total is None:total=count
        result={'total_rows':total,'observation_basis':mode,'requested_rows':None if mode=='all' else spec.row_limit,
                'coverage':'full' if count==total else 'partial','kind':'numeric' if numeric else 'categorical',
                'analyzed_rows':count,'denominator':count,'missing_count':missing,'invalid_count':count-missing-usable,
                'valid_count':usable,'bins':[],'categories':[],'other_count':0,'engine':'duckdb'}
        if not usable:return result
        if numeric:
            from .exact_bins import edges as precise_edges,bin_value,literal
            precise=precise_edges(stats[3],stats[4],spec.bins)
            low,high=map(float,stats[3:])
            if precise is not None:
                if len(precise)==1:result['bins']=[bin_value(precise[0],precise[0],usable,True)]
                else:
                    expressions=[f'count(*) FILTER(WHERE {valid} AND value>={literal(lower)} AND value{ "<=" if i==len(precise)-2 else "<"}{literal(upper)})' for i,(lower,upper) in enumerate(zip(precise,precise[1:]))]
                    counts=conn.execute('SELECT '+','.join(expressions)+f' FROM ({selected})').fetchone()
                    result['bins']=[bin_value(lower,upper,counts[i],i==len(precise)-2) for i,(lower,upper) in enumerate(zip(precise,precise[1:]))]
            elif low==high:result['bins']=[{'lower':low,'upper':high,'upper_inclusive':True,'count':usable}]
            else:
                edges=sorted(set([low]+[low*(1-i/spec.bins)+high*(i/spec.bins) for i in range(1,spec.bins)]+[high]))
                expressions=[f'count(*) FILTER(WHERE {valid} AND value>={engine.literal(lower)} AND value{ "<=" if i==len(edges)-2 else "<"}{engine.literal(upper)})' for i,(lower,upper) in enumerate(zip(edges,edges[1:]))]
                counts=conn.execute('SELECT '+','.join(expressions)+f' FROM ({selected})').fetchone()
                result['bins']=[{'lower':lower,'upper':upper,'upper_inclusive':i==len(edges)-2,'count':counts[i]} for i,(lower,upper) in enumerate(zip(edges,edges[1:]))]
        else:
            search=f' AND contains(lower(CAST(value AS VARCHAR)),lower({engine.literal(spec.category_search)}))' if spec.category_search else ''
            grouped=f'SELECT CAST(value AS VARCHAR) AS category,count(*) AS n FROM ({selected}) WHERE ({valid}){search} GROUP BY 1'
            ranked=conn.execute(f'SELECT category,n,count(*) OVER () FROM ({grouped}) ORDER BY n DESC,category LIMIT {spec.top_n} OFFSET {spec.category_offset}').fetchall()
            result['category_total']=ranked[0][2] if ranked else conn.execute(f'SELECT count(*) FROM ({grouped})').fetchone()[0]
            result['category_offset']=spec.category_offset
            result['has_more_categories']=spec.category_offset+spec.top_n<result['category_total']
            result['categories']=[{'value':v,'count':n,'percentage':n/count*100} for v,n,_ in ranked]
            result['other_count']=usable-sum(n for _,n,_ in ranked)
        return result
