"""Portable full-source compute probes; fresh process per case, no raw pandas N."""
import argparse
import json
import importlib.metadata
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))


def measure(case,rows):
    import polars as pl
    from app import storage,sql_charts,polars_charts,sql_analysis
    from app.charts import ChartConfig
    from app.analysis import AnalysisConfig
    with tempfile.TemporaryDirectory(prefix='prism-reassessment-compute-') as directory:
        storage.DB_PATH=Path(directory)/'metadata.sqlite'
        path=Path(directory)/'generated.parquet'
        pl.LazyFrame().select(pl.int_range(0,rows,dtype=pl.Int64).alias('i')).with_columns(
            (pl.col('i')%10).cast(pl.String).alias('g'),pl.lit('All').alias('category'),
            ((pl.col('i')%101)+1).cast(pl.Float64).alias('v'),(pl.col('i')/1000).alias('x'),
            (2*pl.col('i')/1000+(pl.col('i').cast(pl.Float64).sin())).alias('y')
        ).drop('i').sink_parquet(path)
        saved=storage.register('Portable benchmark',{'kind':'file','path':'generated.parquet'})
        baseline=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        start=time.perf_counter()
        if case=='polars_native':result=polars_charts.prepare(saved['id'],ChartConfig(kind='bar',x='g',y='v'))
        elif case=='sql_stable':result=sql_charts.prepare(saved['id'],ChartConfig(kind='bar',x='g',y='v'))
        elif case=='percent':result=sql_charts.prepare(saved['id'],ChartConfig(kind='percent_stacked',x='category',group='g',y='v'))
        elif case=='anova':result=sql_analysis.run(saved['id'],AnalysisConfig(method='anova',features=['v'],group='g',execution_mode='exact'))
        else:result=sql_analysis.run(saved['id'],AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact',observation_unit='independent'))
        elapsed=time.perf_counter()-start
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        wire=json.dumps(result,ensure_ascii=False,allow_nan=False).encode()
        receipt={'case':case,'source_rows':result['source_rows'],'used_rows':result.get('used_rows'),'elapsed_seconds':elapsed,'pre_call_process_highwater_kib':baseline,'post_call_process_highwater_kib':peak,'highwater_increment_kib':max(0,peak-baseline),'output_bytes':len(wire),'engine':result.get('engine'),'data_rows':len(result.get('data',[])),'full_groups':result.get('aggregation',{}).get('full_groups')}
        if case=='ols':receipt.update(evaluation_rows=result['evaluation']['test_rows'],diagnostic_counts={key:value['receipt'].get('valid_rows') for key,value in result['diagnostics'].items()})
        return receipt


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--rows',type=int,default=1000000);parser.add_argument('--case',choices=['polars_native','sql_stable','percent','anova','ols']);parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.case:print(json.dumps(measure(args.case,args.rows)));return
    cases=[]
    for case in ['polars_native','sql_stable','percent','anova','ols']:
        value=subprocess.run([sys.executable,__file__,'--rows',str(args.rows),'--case',case],cwd=ROOT,capture_output=True,text=True,check=True)
        cases.append(json.loads(value.stdout))
    evidence={'cases':cases,'installed_versions':{key:importlib.metadata.version(key) for key in ['duckdb','polars','numpy','scipy']},'scope':'Actual prepare/run entrypoints over portable Polars lazy range/sink_parquet, no raw pandas source collection. File generation/profile are excluded from call time; their/import memory remains in pre-call RSS baseline. Fresh process per case.','qualification':'One-million-row local measurement, not100M verification or SLA. Native Polars fast path and explicit DuckDB paths named truthfully. Process RSS includes native allocations; delta is highwater change, not isolated allocation. No spill/no-spill assertion.'}
    if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(evidence,indent=2))

if __name__=='__main__':main()
