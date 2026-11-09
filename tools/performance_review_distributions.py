"""Compare categorical aggregation with committed code on the same local frames."""
import argparse
import json
import statistics
import subprocess
import time
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
import polars as pl
from app.features.datasets import distributions as current


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='9c59e2d')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    source=subprocess.check_output(['git','show',f'{args.base}:backend/app/features/datasets/distributions.py'],cwd=ROOT,text=True)
    previous={'__package__':'app.features.datasets','__name__':'performance_previous_distributions'}
    exec(compile(source,'committed_distributions.py','exec'),previous)
    cases=[]
    for categories in [20,100000]:
        frame=pl.DataFrame({'value':[f'category_{i%categories:06}' for i in range(500000)]}).lazy()
        spec=current.DistributionRequest(column='value',top_n=10)
        times={'before':[],'after':[]}
        answers={}
        for _ in range(3):
            for name,aggregate in [('before',previous['aggregate']),('after',current.aggregate)]:
                started=time.perf_counter();answers[name]=aggregate(frame,numeric=False,spec=spec)
                times[name].append((time.perf_counter()-started)*1000)
        assert answers['before']==answers['after']
        cases.append({'rows':500000,'categories':categories,'milliseconds':times,'median_ms':{name:statistics.median(values) for name,values in times.items()},'results_equal':True})
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps({'base':args.base,'cases':cases,'note':'Local CPU timings; no production latency guarantee.'},indent=2)+'\n')
    print(f'Distribution comparison passed: {args.output}')


if __name__=='__main__':main()
