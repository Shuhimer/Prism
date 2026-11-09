"""Full evaluation SQL reductions and external ranks before bounded diagnostics.

No source dataframe is collected. Exact signed mean uses bounded binary-exponent
integer sums; histogram moments use scaled positive reductions. Sorting/ranking
may spill and is not constant-cost merely because the response is bounded.
"""
from decimal import Decimal,localcontext
import math
from scipy.special import ndtri
from .residual_diagnostics import build_from_aggregates,unavailable


def build(connection,source,actual,prediction,*,evaluation=None,max_points=5000):
    projected=f'SELECT ({actual})::DOUBLE AS a,({prediction})::DOUBLE AS p FROM ({source}) AS evaluated'
    total=connection.execute(f'SELECT count(*) FROM ({projected})').fetchone()[0]
    valid=f'SELECT * FROM ({projected}) WHERE a IS NOT NULL AND p IS NOT NULL AND isfinite(a) AND isfinite(p)'
    n,rawscale,xscale=connection.execute(f'SELECT count(*),greatest(max(abs(a)),max(abs(p))),max(abs(p)) FROM ({valid})').fetchone()
    if not n:return unavailable('No finite evaluation pairs.',evaluation=evaluation,evaluation_rows=total)
    rawscale=rawscale or 1.;xscale=xscale or 1.
    residual=f'SELECT *,a-p AS dr,CASE WHEN isfinite(a-p) THEN (a-p)/{rawscale!r} ELSE a/{rawscale!r}-p/{rawscale!r} END AS r0 FROM ({valid})'
    maxr,max_finite_difference,overflowed=connection.execute(f'SELECT max(abs(r0)),max(abs(dr)) FILTER(WHERE isfinite(dr)),count(*) FILTER(WHERE NOT isfinite(dr)) FROM ({residual})').fetchone()
    candidate=rawscale*maxr
    # A huge common target/prediction offset can make r0 underflow although the
    # finite direct residual is nonzero. Prefer its own measured scale.
    yscale=(max_finite_difference or 1.) if not overflowed else candidate if math.isfinite(candidate) and candidate>0 else rawscale
    coords=f'SELECT *,((a-(dr-(dr-a)))-(p+(dr-a))) AS residual_low,p/{xscale!r} AS x,CASE WHEN isfinite(dr) THEN dr/{yscale!r} ELSE a/{yscale!r}-p/{yscale!r} END AS r FROM ({residual})'
    stats=connection.execute(f'SELECT min(r),max(r),min(x),max(x),avg(abs(r)),avg(r*r),count(*) FILTER(WHERE NOT isfinite(dr)),count(*) FILTER(WHERE (r=0 AND a<>p) OR (x=0 AND p<>0)) FROM ({coords})').fetchone()
    lo,hi,xlo,xhi,absmean,meansq,overflow,limited=stats
    # Every binary Float64 has an exact integer coefficient in a power-of-two
    # exponent bin. SUM(BIGNUM) avoids cancellation/overflow; <=2048 rows fetched.
    terms=f'SELECT a AS v,1 AS sign FROM ({valid}) UNION ALL SELECT p AS v,-1 AS sign FROM ({valid})'
    exponents=f'SELECT *,CASE WHEN v=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(v)))-54 AS INTEGER)) END AS exponent FROM ({terms})'
    sums=connection.execute(f'SELECT exponent,CAST(sum(CAST(sign*CAST(v/pow(2.0,exponent) AS BIGINT) AS BIGNUM)) AS VARCHAR) FROM ({exponents}) GROUP BY exponent').fetchall()
    with localcontext() as context:
        context.prec=1600
        mean=sum((Decimal(coefficient)*Decimal(2)**exponent for exponent,coefficient in sums),Decimal(0))/n
        scale=Decimal.from_float(yscale)
        summary={'evaluation_rows':total,'valid_rows':n,'excluded_rows':total-n,'mean_residual_text':str(mean),'mae_text':str(Decimal.from_float(absmean)*scale),'rmse_text':str(Decimal.from_float(meansq).sqrt()*scale),'fitted_coordinate_scale':xscale,'residual_coordinate_scale':yscale,'coordinate_limited_rows':limited,'numeric_policy':'Full finite Float64 evaluation; exact binary-exponent integer sum for signed mean; local-scale positive SQL moments; exact finite TwoDiff residual ordering before full external ranks before bounded display. SQL scans and ranks may spill.'}
        def raw(a,p):return Decimal.from_float(a)-Decimal.from_float(p)
        ranked=f'SELECT *,row_number() OVER(ORDER BY dr,residual_low,a,p) AS rn FROM ({coords})'
        # Overflowed raw differences cannot be ordered by DOUBLE correctly; retain
        # full scale-safe distribution but explicitly omit this component.
        qq=None;scatter=[]
        if not overflow:
            ranks=sorted(set([1,n]+[1+(i*(n-1))//(min(n,max_points)-1) for i in range(min(n,max_points))])) if n>1 else [1]
            quantile_ranks=set()
            for probability in [0,.25,.5,.75,1]:
                position=(n-1)*probability
                quantile_ranks.update([math.floor(position)+1,math.ceil(position)+1])
            chosen=sorted(set(ranks)|quantile_ranks)
            rows=connection.execute(f'SELECT a,p,x,r,rn FROM ({ranked}) WHERE rn IN ({",".join(map(str,chosen))}) ORDER BY rn').fetchall()
            byrank={int(rn):raw(a,p) for a,p,x,r,rn in rows}
            for probability,key in [(0,'min_residual_text'),(.25,'residual_q1_text'),(.5,'median_residual_text'),(.75,'residual_q3_text'),(1,'max_residual_text')]:
                position=Decimal(n-1)*Decimal(str(probability));lower=int(position)+1;upper=min(n,lower+1)
                value=byrank[lower]+(byrank[upper]-byrank[lower])*(position-int(position)) if upper in byrank else byrank[lower]
                summary[key]=str(value)
            qq=[{'x':float(ndtri((rn-.5)/n)),'y':r,'rank':rn,'residual_text':str(raw(a,p))} for a,p,x,r,rn in rows if rn in ranks]
            scatter=[{'x':x,'y':r,'actual_text':str(Decimal.from_float(a)),'predicted_text':str(Decimal.from_float(p)),'residual_text':str(raw(a,p))} for a,p,x,r,rn in rows if rn in ranks]
        else:
            rows=connection.execute(f'SELECT a,p,x,r FROM ({coords}) LIMIT {int(max_points)}').fetchall()
            scatter=[{'x':x,'y':r,'actual_text':str(Decimal.from_float(a)),'predicted_text':str(Decimal.from_float(p)),'residual_text':str(raw(a,p))} for a,p,x,r in rows]
            ends=connection.execute(f'(SELECT a,p FROM ({coords}) ORDER BY r LIMIT 1) UNION ALL (SELECT a,p FROM ({coords}) ORDER BY r DESC LIMIT 1)').fetchall()
            summary.update(min_residual_text=str(raw(*ends[0])),max_residual_text=str(raw(*ends[-1])))
        bins=1 if lo==hi else 20
        assignment='0' if bins==1 else f'least({bins-1},greatest(0,CAST(floor((r-({lo!r}))/({hi!r}-({lo!r}))*{bins}) AS INTEGER)))'
        counts=connection.execute(f'SELECT {assignment} AS bin,count(*) FROM ({coords}) GROUP BY bin').fetchall()
        histogram=[{'lower':lo+(hi-lo)*i/bins,'upper':lo+(hi-lo)*(i+1)/bins,'count':dict(counts).get(i,0),'upper_inclusive':i==bins-1} for i in range(bins)]
        pred_assignment='0' if xlo==xhi else f'least(9,greatest(0,CAST(floor((x-({xlo!r}))/({xhi!r}-({xlo!r}))*10) AS INTEGER)))'
        binned=f'SELECT *,{pred_assignment} AS bin FROM ({coords})'
        # Local scales prevent an unrelated huge-residual bin from erasing a
        # small bin's MAE/RMSE. Signed bin means use exact exponent sums too.
        local=f"""WITH b AS ({binned}), bounds AS (
            SELECT bin,CASE WHEN count(*) FILTER(WHERE NOT isfinite(dr))>0
                THEN greatest(max(abs(a)),max(abs(p)))
                ELSE coalesce(nullif(max(abs(dr)),0),1.0) END AS local_scale
            FROM b GROUP BY bin)
            SELECT b.*,bounds.local_scale,CASE WHEN isfinite(dr) THEN dr/local_scale
                ELSE a/local_scale-p/local_scale END AS local_residual
            FROM b JOIN bounds USING(bin)"""
        grouped=connection.execute(f'SELECT bin,count(*),local_scale,avg(abs(local_residual)),avg(local_residual*local_residual) FROM ({local}) GROUP BY bin,local_scale ORDER BY bin').fetchall()
        bin_terms=f'SELECT bin,a AS v,1 AS sign FROM ({binned}) UNION ALL SELECT bin,p AS v,-1 AS sign FROM ({binned})'
        bin_exp=f'SELECT *,CASE WHEN v=0 THEN 0 ELSE greatest(-1074,CAST(floor(log2(abs(v)))-54 AS INTEGER)) END AS exponent FROM ({bin_terms})'
        bin_sums=connection.execute(f'SELECT bin,exponent,CAST(sum(CAST(sign*CAST(v/pow(2.0,exponent) AS BIGINT) AS BIGNUM)) AS VARCHAR) FROM ({bin_exp}) GROUP BY bin,exponent').fetchall()
        totals={}
        for bucket,exponent,coefficient in bin_sums:
            totals[bucket]=totals.get(bucket,Decimal(0))+Decimal(coefficient)*Decimal(2)**exponent
        prediction_bins=[{'bin':i+1,'lower':xlo+(xhi-xlo)*i/10,'upper':xlo+(xhi-xlo)*(i+1)/10,'count':count,'mean_residual_text':str(totals[i]/count),'mae_text':str(Decimal.from_float(a)*Decimal.from_float(local_scale)),'rmse_text':str(Decimal.from_float(s).sqrt()*Decimal.from_float(local_scale))} for i,count,local_scale,a,s in grouped]

    return build_from_aggregates(summary,prediction_bins=prediction_bins,residual_hist=histogram,scatter_points=scatter,qq_points=qq,evaluation=evaluation,max_points=max_points)
