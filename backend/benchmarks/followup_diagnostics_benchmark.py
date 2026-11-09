"""Standalone aggregate/kernel costs; imports production modules, never tests.

Run from the repository root, for example:
  .venv/bin/python backend/benchmarks/followup_diagnostics_benchmark.py co_missing

The default DuckDB budget matches the normal service: two threads and256MB.
Missingness input is a materialized synthetic table; creation/imports are outside
the kernel timer but inside process RSS. This is not a browser timing or SLA.
"""
import argparse
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=['patterns','co_missing','residual'])
    parser.add_argument('--rows',type=int)
    parser.add_argument('--threads',type=int,default=2)
    parser.add_argument('--memory-limit',default='256MB')
    args=parser.parse_args()
    n=args.rows if args.rows is not None else 100000 if args.case=='residual' else 1000000
    if n<1 or args.threads<1:
        parser.error('Rows and threads must be positive.')
    if args.case=='residual':
        import numpy as np
        from app.features.analytics.residual_diagnostics import evaluate
        predicted=np.linspace(-100,100,n)
        actual=predicted+np.sin(np.arange(n)*.1)*(1+predicted**2/100)
        before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        started=time.perf_counter()
        result=evaluate(actual,predicted,evaluation={'evaluation_kind':'holdout','test_rows':n})
        elapsed=time.perf_counter()-started
        detail={'evaluation_rows':n,'scatter_rows':len(result['residual_vs_fitted']['plot']['data']),
                'qq_rows':len(result['residual_qq']['plot']['data'])}
    else:
        import duckdb
        from app.charts import ChartConfig
        from app.features.visualization.source import Source
        from app.features.visualization.missingness import run
        pattern=args.case=='patterns'
        names=[f'c{i}' for i in range(8 if pattern else 20)]
        expressions=[f'CASE WHEN (i & {1<<j})!=0 THEN NULL ELSE i END AS {name}' if pattern
                     else f'CASE WHEN i%{j+2}=0 THEN NULL ELSE i END AS {name}' for j,name in enumerate(names)]
        with tempfile.TemporaryDirectory(prefix='followup-diagnostic-benchmark-') as folder:
            with duckdb.connect(config={'threads':args.threads,'memory_limit':args.memory_limit,
                                        'temp_directory':folder,'preserve_insertion_order':False}) as con:
                con.execute('CREATE TABLE input AS SELECT '+','.join(expressions)+f' FROM range({n}) t(i)')
                columns={row[0]:row[1] for row in con.execute('DESCRIBE input').fetchall()}
                config=SimpleNamespace(**{**ChartConfig().model_dump(),'kind':'missingness','dimensions':names,
                                          'missingness_view':'patterns' if pattern else 'co_missing'})
                source=Source(con,'SELECT * FROM input',columns,config)
                before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                started=time.perf_counter()
                result=run(source,{'kind':'missingness','source_rows':n,'total_rows':n,'note':''})
                elapsed=time.perf_counter()-started
                detail={'source_rows':n,'columns':len(names),'displayed_rows':len(result['data']),
                        'patterns':len(result['missingness']['patterns']),'pairs':len(result['missingness']['pairs'])}
    kernel_peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    payload_bytes=len(json.dumps(result,allow_nan=False).encode())
    print(json.dumps({'case':args.case,**detail,'threads':args.threads,'memory_limit':args.memory_limit,
                      'wall_seconds':elapsed,'json_bytes':payload_bytes,'pre_kernel_peak_kib':before,
                      'kernel_peak_kib':kernel_peak,'absolute_peak_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      'scope':'Single local process; source creation/imports excluded from kernel time but included in RSS. JSON serialization excluded from time, included in absolute RSS. Not browser timing or SLA.'}))


if __name__=='__main__':
    main()
