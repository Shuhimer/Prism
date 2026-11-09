"""Full-source two-pass anchored moments; only bounded group summaries leave SQL."""
from decimal import Decimal,localcontext
from ... import engine as e


def collect(connection,source,feature,group):
    g=e.ident(group);v=e.finite(feature)
    query=f'''WITH base AS(SELECT {g} AS g,{v} AS v FROM ({source}) WHERE {g} IS NOT NULL),
    bounds AS(SELECT g,count(v) AS n,min(v) AS a,max(v) AS z FROM base GROUP BY g),
    scales AS(SELECT *,CASE WHEN z=a OR n=0 THEN 1.0 WHEN isfinite(z-a) THEN z-a ELSE greatest(abs(a),abs(z)) END AS s FROM bounds),
    residuals AS(SELECT b.g,CASE WHEN b.v IS NULL THEN NULL WHEN isfinite(b.v-s.a) THEN (b.v-s.a)/s.s ELSE b.v/s.s-s.a/s.s END AS d FROM base b JOIN scales s ON b.g=s.g)
    SELECT CAST(s.g AS VARCHAR),s.n,s.a,s.s,avg(r.d),var_samp(r.d) FROM scales s LEFT JOIN residuals r ON s.g=r.g GROUP BY s.g,s.n,s.a,s.s ORDER BY s.g LIMIT 21'''
    rows=connection.execute(query).fetchall();summaries=[];public=[]
    if len(rows)>20:
        from fastapi import HTTPException
        raise HTTPException(422,'Welch t requires exactly two source groups; bound categorical roles before inference.')
    # Group moments may use anchor-centered reductions, but reconstructing the
    # raw mean from anchor+scaled mean can erase cancellation residues. Exact
    # Float64 coefficients are summed by bounded binary exponent/group bins.
    base=f'SELECT CAST({g} AS VARCHAR) AS label,{v} AS v FROM ({source}) WHERE {g} IS NOT NULL AND {v} IS NOT NULL'
    exponents=f'SELECT *,CASE WHEN v=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(v)))-54 AS INTEGER)) END AS exponent FROM ({base})'
    coefficients=connection.execute(f'SELECT label,exponent,CAST(sum(CAST(CAST(v/pow(2.0,exponent) AS BIGINT) AS BIGNUM)) AS VARCHAR) FROM ({exponents}) GROUP BY label,exponent').fetchall()
    totals={}
    with localcontext() as context:
        context.prec=1600
        for label,exponent,coefficient in coefficients:
            totals[label]=totals.get(label,Decimal(0))+Decimal(coefficient)*Decimal(2)**exponent
    with localcontext() as context:
        context.prec=1100
        for label,n,anchor,scale,mean,variance in rows:
            if not n: summaries.append({'n':0,'mean':None,'variance':None});public.append({'group':label,'count':0,'mean':None,'std':None});continue
            center=totals[label]/n
            var=None if variance is None else Decimal.from_float(variance)*Decimal.from_float(scale)**2
            summaries.append({'n':n,'mean':center,'variance':var})
            def number(x):
                import math
                y=float(x) if x is not None else None
                return y if y is None or math.isfinite(y) else None
            public.append({'group':label,'count':n,'mean':number(center),'std':number(var.sqrt()) if var is not None else None,'mean_text':str(center),'variance_text':str(var)})
    return public,summaries
