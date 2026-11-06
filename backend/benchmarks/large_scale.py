"""Reproducible real-Parquet scale test, including joins, filters and virtual pivot.
Run: .venv/bin/python backend/benchmarks/large_scale.py --rows 100000001 --report /tmp/prism-scale.json
"""
import argparse
import json
import os
import resource
import shutil
import tempfile
import time
import threading
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow.parquet as pq
from app import engine, execution, relational, sql_charts, storage
from app.charts import ChartConfig
from app.query_models import JoinSpec, PivotSpec, CrossFilter, TableQuery


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--rows',type=int,default=100_000_001)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--directory',type=Path,default=Path('/tmp'))
    parser.add_argument('--engine',choices=['polars','duckdb'],default='polars')
    parser.add_argument('--keep-data',action='store_true')
    args=parser.parse_args()
    os.environ['DATA_VIZ_EXECUTION_ENGINE']=args.engine
    if args.rows<2000: parser.error('--rows must be at least 2000')
    args.directory.mkdir(parents=True,exist_ok=True)
    root=Path(tempfile.mkdtemp(prefix='prism-benchmark-',dir=args.directory))
    timings={};report={'passed':False,'execution_engine':args.engine,'rows':args.rows,'duckdb_version':duckdb.__version__,'query_memory':os.environ.get('DATA_VIZ_QUERY_MEMORY','256MB'),'query_threads':int(os.environ.get('DATA_VIZ_QUERY_THREADS','2')),'timings_seconds':timings}
    report['phase_rss_mib']={}
    def measure(name, fn):
        def rss():
            return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')/1024**2
        baseline=rss();peak=[baseline];stop=threading.Event()
        def sample():
            while not stop.wait(.02): peak[0]=max(peak[0],rss())
        monitor=threading.Thread(target=sample,daemon=True);monitor.start()
        print(f'{name}: starting',flush=True);started=time.monotonic()
        try: return fn()
        finally:
            stop.set();monitor.join();end=rss();peak[0]=max(peak[0],end)
            timings[name]=round(time.monotonic()-started,3)
            report['phase_rss_mib'][name]={'baseline':round(baseline,2),'sampled_peak':round(peak[0],2),'end':round(end,2),'cumulative_high_water':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2)}
            print(f'{name}: {timings[name]}s, sampled peak RSS {peak[0]:.2f}MiB',flush=True)
    try:
        with storage.use_catalog(root/'catalog.sqlite3'):
            path=root/'facts.parquet'
            def generate():
                with engine.session() as connection:
                    connection.execute(f"COPY (SELECT i AS id,i%1000 AS customer_id,CASE WHEN (i//1000)%2=0 THEN 'revenue' ELSE 'cost' END AS metric,CAST(i%100+1 AS DOUBLE) AS value FROM range({args.rows}) t(i)) TO {engine.literal(path)} (FORMAT PARQUET,COMPRESSION ZSTD,ROW_GROUP_SIZE 122880)")
            measure('write_real_parquet',generate)
            assert pq.ParquetFile(path).metadata.num_rows==args.rows
            report['parquet_bytes']=path.stat().st_size
            facts=measure('register_and_profile',lambda:storage.register('100M facts',{'kind':'file','path':'facts.parquet'}))
            assert facts['rows']==args.rows
            dimensions=storage.save('customers',pd.DataFrame({'customer_id':range(1000),'segment':[f'S{i%10}' for i in range(1000)]}))
            join=measure('virtual_join_and_profile',lambda:relational.create_join(JoinSpec(name='facts with segments',left_id=facts['id'],right_id=dimensions['id'],keys=[{'left':'customer_id','right':'customer_id'}])))
            assert join['rows']==args.rows
            conditions=[CrossFilter(column='customer_id',operator='range',lower=100,upper=899)]
            expected={f'S{i}':0. for i in range(10)};expected_revenue={key:0. for key in expected};expected_cost={key:0. for key in expected};expected_rows=0
            # Closed-form counts for each customer and metric, independent of DuckDB.
            for key in range(100,900):
                count=(args.rows-1-key)//1000+1 if key<args.rows else 0
                revenue=(count+1)//2;cost=count//2;value=key%100+1;segment=f'S{key%10}'
                expected[segment]+=count*value;expected_revenue[segment]+=revenue*value;expected_cost[segment]+=cost*value;expected_rows+=count
            chart=measure('filtered_join_chart_full_scan',lambda:execution.chart(join['id'],ChartConfig(kind='bar',x='segment',y='value',cross_filters=conditions)))
            assert chart['source_rows']==expected_rows
            assert {row['label']:row['value'] for row in chart['data']}==expected
            pivot=measure('virtual_pivot_and_profile',lambda:relational.create_pivot(join['id'],PivotSpec(name='virtual metric pivot',rows=['segment'],column='metric',value='value',values=['revenue','cost'],filters=conditions)))
            assert pivot['rows']==10
            table=measure('bounded_pivot_query',lambda:execution.query(pivot['id'],TableQuery(limit=10)))
            assert len(table['rows'])==10
            for row in table['rows']:
                assert row['revenue']==expected_revenue[row['segment']]
                assert row['cost']==expected_cost[row['segment']]
            pivot_chart=measure('pivot_chart',lambda:execution.chart(pivot['id'],ChartConfig(kind='bar',x='segment',y='revenue')))
            assert sum(row['value'] for row in pivot_chart['data'])==sum(expected_revenue.values())
            with engine.session() as connection:
                plan=connection.execute(f'EXPLAIN SELECT segment,sum(value) FROM ({engine.source(join["id"])}) WHERE customer_id BETWEEN 100 AND 899 GROUP BY segment').fetchone()[1]
            assert 'PARQUET' in plan and 'HASH_JOIN' in plan
            if args.engine=='polars':
                from app import polars_engine as p
                report['polars_version']=p.pl.__version__
                report['polars_plan']=p.source(join['id']).filter(p.pl.col('customer_id').is_between(100,899)).group_by('segment').agg(p.pl.col('value').sum()).explain(engine='streaming')
                report['polars_memory_limit_enforced']=False
            report.update(passed=True,matched_rows=expected_rows,filtered_sum=sum(expected.values()),pivot_revenue_sum=sum(expected_revenue.values()),pivot_cost_sum=sum(expected_cost.values()),join_rows=join['rows'],pivot_rows=pivot['rows'],preview_rows=len(facts['preview']),peak_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),query_plan=plan)
            assert report['peak_rss_mib']<2048,'Reference benchmark exceeded the 2 GiB process-RSS budget'
            report['passed']=True
    except BaseException as exc:
        report['passed']=False;report['error']=str(exc);raise
    finally:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        if not args.keep_data: shutil.rmtree(root,ignore_errors=True)
        print(f'Report: {args.report}',flush=True)
    print(json.dumps({key:value for key,value in report.items() if key!='query_plan'},ensure_ascii=False),flush=True)


if __name__=='__main__': main()
