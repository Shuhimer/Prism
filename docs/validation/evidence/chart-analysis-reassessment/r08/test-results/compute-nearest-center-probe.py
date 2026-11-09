"""Run from repo root with .venv Python and PYTHONPATH=backend."""
import json,resource,subprocess,sys,time
from pathlib import Path
from decimal import Decimal,localcontext
import numpy as np
from app.features.analytics.nearest_centers import assign


def oracle(rows,centers):
    with localcontext() as precision:
        precision.prec=4096
        return [min(range(len(centers)),key=lambda j:sum(((Decimal.from_float(float(a))-Decimal.from_float(float(b)))**2 for a,b in zip(row,centers[j])),Decimal(0))) for row in rows]

if len(sys.argv)>1:
    mode=sys.argv[1];rng=np.random.default_rng(710)
    centers=rng.normal(size=(12,30));values=rng.normal(size=(8192,30))
    if mode=='risky_unique':values*=1e155
    if mode=='risky_repeated':values=np.tile(values[:2]*1e155,(4096,1))
    baseline=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;start=time.perf_counter()
    labels=np.argmin(np.sum((values[:,None,:]-centers[None,:,:])**2,axis=2),axis=1) if mode=='ordinary_baseline' else assign(values,centers)
    elapsed=time.perf_counter()-start;peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    expected=oracle(values[:16],centers)
    print(json.dumps({'mode':mode,'rows':len(values),'centers':12,'features':30,'seconds':elapsed,'precall_peak_rss_kib':baseline,'peak_rss_kib':peak,'peak_delta_kib':peak-baseline,'reference_checked_rows':16,'mismatches':int(np.count_nonzero(labels[:16]!=expected))}))
else:
    cases=[]
    for mode in ['ordinary_baseline','ordinary_helper','risky_unique','risky_repeated']:
        cases.append(json.loads(subprocess.check_output([sys.executable,__file__,mode],text=True)))
    result={'cases':cases,'qualifications':'One synthetic bounded8192-row batch per freshprocess, inputgeneration/imports excludedfromtime but includedinbaselineRSS; peakdelta ishighwater notallocation; no100M/SLA/speedupclaim; exactfullsquaredDecimal4096 oracle outsidecosttime','workspace':'8MiB difference+square Float64 chunk budget plus bounded masks/distance arrays; 2048-entry per-call differing-center-coordinate LRU; no rawsourceN collection'}
    Path(__file__).with_name('compute-nearest-center-cost.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
