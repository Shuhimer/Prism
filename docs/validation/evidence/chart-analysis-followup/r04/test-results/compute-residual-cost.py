"""Reproduce: PYTHONPATH=backend .venv/bin/python <this-file>. Adapter only."""
import json
import resource
import tempfile
import threading
import time
from pathlib import Path
import duckdb
from app.features.analytics.streamed_residual_diagnostics import build

rows=1000000
baseline=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
with tempfile.TemporaryDirectory(prefix='followup-residual-spill-') as directory:
    peak_temp=[0];finished=threading.Event()
    def observe():
        while not finished.wait(.01):
            try:peak_temp[0]=max(peak_temp[0],sum(p.stat().st_size for p in Path(directory).rglob('*') if p.is_file()))
            except FileNotFoundError:pass
    monitor=threading.Thread(target=observe,daemon=True);monitor.start()
    try:
        with duckdb.connect() as connection:
            connection.execute("SET threads=1")
            connection.execute("SET memory_limit='256MB'")
            connection.execute("SET temp_directory=?",[directory])
            source=f'SELECT i::DOUBLE AS actual,(i+sin(i))::DOUBLE AS predicted FROM range({rows})t(i)'
            start=time.perf_counter()
            result=build(connection,source,'actual','predicted',evaluation={'test_rows':rows,'evaluation_id':'cost-only'},max_points=5000)
            elapsed=time.perf_counter()-start
    finally:
        finished.set();monitor.join()
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    evidence={'rows':rows,'source':'portable DuckDB range; actual=i, prediction=i+sin(i)','entrypoint':'streamed_residual_diagnostics.build; no fitting, upload, HTTP or source profile included','threads':1,'duckdb_memory_limit_bytes':256*1024*1024,'elapsed_seconds':elapsed,'baseline_process_highwater_kib':baseline,'peak_process_highwater_kib':peak,'highwater_increment_kib':max(0,peak-baseline),'rss_meaning':'Linux process maximum resident highwater includes Python/SciPy/engine imports; increment is highwater change, not isolated allocation','observed_peak_spill_file_bytes':peak_temp[0],'spill_observation':'Temporary directory sampled every10ms; zero would not prove no transient spill','output_bytes':len(json.dumps(result,ensure_ascii=False).encode()),'components':{key:{'status':value['status'],'full_valid_rows':value['receipt']['valid_rows'],'displayed_rows':value['receipt'].get('displayed_rows'),'plot_points':len(value['plot']['data'])} for key,value in result.items()},'qualification':'One-million-row adapter measurement, not100-million validation, end-to-end service timing or SLA. Full SQL scans, exponent reductions and external ranks may spill.'}
    path=Path(__file__).with_name('compute-residual-cost.json')
    path.write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(evidence,indent=2))
