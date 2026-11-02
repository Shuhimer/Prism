"""Local-first visual analysis workspace API."""
from contextlib import asynccontextmanager

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from . import storage, imports, jobs, relational, sql_analysis, exports, execution
from .query_models import JoinSpec, PivotSpec, TableQuery, ImportSpec
from .analysis import AnalysisConfig
from .charts import ChartConfig
from .ingestion import profile, read_upload

@asynccontextmanager
async def lifespan(app):
    jobs.recover_interrupted()
    yield


app = FastAPI(title='Prism · Data Workspace API', version='0.3.0',lifespan=lifespan)
# Keep the starter endpoint's original upload limit and response contract.
MAX_BYTES = 5 * 1024 * 1024


@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.post('/api/analyze')
async def analyze(file: UploadFile):
    _, frame = await read_upload(file, max_bytes=MAX_BYTES)
    return profile(frame)


@app.get('/api/datasets')
def datasets():
    return storage.list_datasets()


@app.post('/api/datasets')
async def upload_dataset(file: UploadFile, background: bool = False):
    filename, path = await imports.spool(file)
    if background:
        try: return JSONResponse(jobs.submit('upload', imports.ingest, filename, path, True),status_code=202)
        except BaseException:
            path.unlink(missing_ok=True);raise
    return await run_in_threadpool(imports.ingest, filename, path, True)


@app.post('/api/demo')
def demo():
    rng = np.random.default_rng(42)
    n = 240
    categories = np.array(['Analytics', 'Platform', 'Consulting', 'Support'])
    regions = np.array(['Seoul', 'Busan', 'Tokyo', 'Singapore'])
    cost = rng.normal(150, 35, n).clip(30)
    revenue = cost * rng.uniform(1.3, 2.5, n)
    frame = pd.DataFrame({'date': pd.date_range('2026-01-01', periods=n).strftime('%Y-%m-%d'), 'category': categories[np.arange(n) % 4], 'region': regions[rng.integers(0, 4, n)], 'revenue': revenue.round(2), 'cost': cost.round(2), 'orders': rng.integers(8, 65, n), 'satisfaction': rng.normal(4.1, .45, n).clip(1, 5).round(2)})
    return storage.save('비즈니스 샘플 · 2026', frame)


@app.get('/api/datasets/{identifier}')
def dataset(identifier: str):
    return storage.get(identifier)


@app.post('/api/datasets/{identifier}/chart')
def chart(identifier: str, config: ChartConfig):
    return execution.chart(identifier, config)


@app.post('/api/datasets/{identifier}/analysis')
def analysis(identifier: str, config: AnalysisConfig, background: bool = False):
    if background: return JSONResponse(jobs.submit('analysis',sql_analysis.run,identifier,config),status_code=202)
    try:
        return sql_analysis.run(identifier,config)
    except (ValueError,np.linalg.LinAlgError) as exc:
        raise HTTPException(422,'선택한 변수와 유효 행 수로 분석을 계산할 수 없습니다.') from exc


@app.get('/api/datasets/{identifier}/export')
def export_data(identifier: str, format: str = 'csv'):
    path,name=exports.export(identifier,format)
    mime={'csv':'text/csv; charset=utf-8','json':'application/json','parquet':'application/vnd.apache.parquet','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}[format]
    return FileResponse(path,media_type=mime,filename=name,background=BackgroundTask(path.unlink,missing_ok=True))


@app.post('/api/datasets/join')
def join_datasets(spec: JoinSpec, background: bool = False):
    if background: return JSONResponse(jobs.submit('join',relational.create_join,spec),status_code=202)
    return relational.create_join(spec)


@app.post('/api/datasets/{identifier}/pivot')
def pivot_dataset(identifier: str, spec: PivotSpec, background: bool = False):
    if background: return JSONResponse(jobs.submit('pivot',relational.create_pivot,identifier,spec),status_code=202)
    return relational.create_pivot(identifier,spec)


@app.post('/api/datasets/{identifier}/query')
def query_dataset(identifier: str, spec: TableQuery):
    return execution.query(identifier,spec)


@app.get('/api/datasets/{identifier}/definition')
def dataset_definition(identifier: str):
    definition=storage.definition(identifier)
    # File locations are server-owned implementation details.
    return {key:value for key,value in definition.items() if key not in {'path','external_files'}}


@app.post('/api/imports')
def import_server_file(spec: ImportSpec):
    path=imports.resolve_import(spec.path)
    return JSONResponse(jobs.submit('import',imports.ingest,spec.name or path.name,path),status_code=202)


@app.get('/api/jobs/{identifier}')
def get_job(identifier: str):
    return jobs.get(identifier)


@app.get('/api/jobs')
def list_jobs():
    return jobs.list_jobs()
