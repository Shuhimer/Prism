"""Synthetic, bounded join/pivot distribution measurement; never an SLA."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import resource
import tempfile
import time


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    os.environ.update(DATA_VIZ_MODE='local',DATA_VIZ_EXECUTION_ENGINE='polars',DATA_VIZ_QUERY_MEMORY='256MB',DATA_VIZ_QUERY_THREADS='2')
    import polars as pl
    from app import storage
    from app.features.datasets.distributions import distribution,DistributionRequest
    with tempfile.TemporaryDirectory(prefix='prism-distribution-bench-') as directory:
        storage.DB_PATH=Path(directory)/'catalog.db'
        def register(identifier,frame,definition=None,rows=None,columns=None):
            if definition is None:
                frame.write_parquet(Path(directory)/(identifier+'.parquet'))
                definition={'kind':'file','path':identifier+'.parquet'}
                rows=len(frame);columns=[{'name':name,'dtype':'BIGINT','unique':frame[name].n_unique(),'missing':0} for name in frame.columns]
            profile={'rows':rows,'columns':columns,'preview':[],'summary':[]}
            with storage.connect() as conn:
                conn.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)',(identifier,identifier,'2026-11-06',rows,len(columns),b'',json.dumps(definition),json.dumps(profile)))
        n=1_000_001
        register('left',pl.DataFrame({'id':range(n),'value':[i%97 for i in range(n)]}))
        register('right',pl.DataFrame({'key':range(n)}))
        register('joined',None,{'kind':'join','left_id':'left','right_id':'right','how':'inner','keys':[{'left':'id','right':'key'}],'left_columns':['id','value'],'right_columns':{'key':'key'}},n,[{'name':'id','dtype':'BIGINT','unique':n,'missing':0},{'name':'value','dtype':'BIGINT','unique':97,'missing':0}])
        groups=250001
        register('long',pl.DataFrame({'group':list(range(groups))*2,'category':[0]*groups+[1]*groups,'value':[1]*(groups*2)}))
        register('pivoted',None,{'kind':'pivot','source_id':'long','rows':['group'],'column':'category','value':'value','aggregation':'sum','values':['0','1'],'filters':[],'source_columns':{'group':'BIGINT','category':'BIGINT','value':'BIGINT'}},groups,[{'name':k,'dtype':'BIGINT','unique':groups if k=='group' else 1,'missing':0} for k in ['group','0','1']])
        measurements=[]
        for dataset,column,expected in [('joined','value',n),('pivoted','0',groups)]:
            for concurrency in [1,3]:
                before=resource.getrusage(resource.RUSAGE_SELF);started=time.monotonic()
                with ThreadPoolExecutor(max_workers=concurrency) as pool:
                    values=list(pool.map(lambda _:distribution(dataset,DistributionRequest(column=column,mode='all')),range(concurrency)))
                assert all(v['analyzed_rows']==expected and sum(b['count'] for b in v['bins'])==expected and v['engine']=='duckdb' for v in values)
                after=resource.getrusage(resource.RUSAGE_SELF)
                measurements.append({'dataset':dataset,'requests':concurrency,'wall_seconds':round(time.monotonic()-started,3),'process_peak_rss_kib':after.ru_maxrss,'physical_read_blocks':after.ru_inblock-before.ru_inblock,'analyzed_rows_per_request':expected,'engine':'duckdb','fallback_reason':values[0]['fallback_reason']})
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps({'scope':'Synthetic local engine calls; warm shared cache; process cumulative peak RSS, not per-query memory; no HTTP/cluster/network S3 measurement; no speedup claim.','query_memory_per_active_query':'256MB','query_threads':2,'measurements':measurements},ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':main()
