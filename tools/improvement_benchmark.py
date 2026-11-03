"""Reproducible bounded workload; these measurements are not a production SLA."""
import argparse,json,tempfile,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
from app import storage,execution,sql_analysis
from app.charts import ChartConfig
from app.analysis import AnalysisConfig
parser=argparse.ArgumentParser();parser.add_argument('--rows',type=int,default=100000);parser.add_argument('--output',required=True);args=parser.parse_args()
assert 100<=args.rows<=100000
with tempfile.TemporaryDirectory(prefix='prism-benchmark-') as folder:
 catalog=Path(folder)/'catalog.sqlite'
 with storage.use_catalog(catalog):
  rng=np.random.default_rng(42)
  frame=pd.DataFrame({f'f{i}':rng.normal(size=args.rows) for i in range(64)})
  frame['group']=[f'category-{i%5000:04}' for i in range(args.rows)]
  source=storage.save('synthetic-wide',frame)
  def run(kind):
   with storage.use_catalog(catalog):
    if kind=='regression_compare':value=sql_analysis.run(source['id'],AnalysisConfig(method=kind,features=['f0','f1','f2'],target='f3',observation_unit='independent'))
    else:value=execution.chart(source['id'],ChartConfig(kind=kind,x='f0' if kind=='scatter' else 'group',y='f1'))
    return {'case':kind,'measurements':value['measurements'],'returned_rows':len(value.get('data',[])),'source_rows':value['source_rows']}
  start=time.monotonic()
  with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(run,['bar','scatter','regression_compare','box']))
  output={'rows':args.rows,'columns':65,'group_cardinality':5000,'concurrency':2,'elapsed_seconds':time.monotonic()-start,'cases':results,'limitations':'Synthetic bounded workload; RSS is process lifetime high-water, not per-query allocation. No 100M-row or production concurrency guarantee.'}
Path(args.output).write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output,indent=2))
