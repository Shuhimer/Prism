import json,resource,time,sys,tempfile,subprocess
from pathlib import Path
import polars as pl
if len(sys.argv)>1:
    path,mode=sys.argv[1:]
    frame=pl.scan_parquet(path)
    v=pl.col('v')
    expressions=[v.median().alias('value'),pl.len().alias('__rows'),v.count().alias('__n'),v.abs().max().alias('__absmax'),v.abs().filter(v!=0).min().alias('__absmin'),v.min().alias('__minimum'),v.max().alias('__maximum')]
    if mode=='bounded_middles':expressions.extend([v.quantile(.5,interpolation='lower').alias('__median_lower'),v.quantile(.5,interpolation='higher').alias('__median_upper')])
    plan=frame.group_by('g').agg(expressions).with_columns(pl.len().alias('__groups')).sort('g').limit(201)
    baseline=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;start=time.perf_counter();result=plan.collect(engine='streaming');elapsed=time.perf_counter()-start
    print(json.dumps({'mode':mode,'elapsed_seconds':elapsed,'rows_read':1000000,'groups_returned':result.height,'returned_scalar_cells':result.height*result.width,'precall_peak_rss_kib':baseline,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
else:
    with tempfile.TemporaryDirectory() as folder:
        path=str(Path(folder)/'range.parquet')
        pl.LazyFrame().select(pl.int_range(0,1000000).alias('i')).select((pl.col('i')%20).cast(pl.String).alias('g'),(pl.col('i')%997).cast(pl.Float64).alias('v')).sink_parquet(path)
        out={'source':'Polars lazy generated range→Parquet; no raw rows constructed/collected in Python','measurement':'Fresh process per plan; same median/count/min/max/window/sort and bounded201 output, only two middle quantile reductions differ','qualifications':'One local observation each, not100M/SLA/statistical speed comparison; absolute Linux ru_maxrss includes imports; highwater deltas are not allocations','cases':[]}
        for mode in ['baseline_median','bounded_middles']:
            item=json.loads(subprocess.check_output([sys.executable,__file__,path,mode],text=True));item['peak_delta_kib']=item['peak_rss_kib']-item['precall_peak_rss_kib'];out['cases'].append(item)
        target=Path('docs/validation/evidence/chart-analysis-reassessment/r07/test-results');target.mkdir(parents=True,exist_ok=True);(target/'compute-median-cost.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
