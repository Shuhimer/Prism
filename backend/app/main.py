"""Visual analysis API with local development and shared cluster execution modes."""
from contextlib import asynccontextmanager
import json

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile, Header
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from . import storage, imports, jobs, relational, sql_analysis, exports, execution
from .query_models import JoinSpec, PivotSpec, TableQuery, ImportSpec
from .analysis import AnalysisConfig
from .charts import ChartConfig
from .ingestion import profile, read_upload
from .cluster.context import enabled
from .cluster.auth import WorkspaceMiddleware
from .cluster import repository as cluster_jobs
from pydantic import BaseModel, Field
from typing import Any

@asynccontextmanager
async def lifespan(app):
    import os
    if os.environ.get("DATA_VIZ_MODE","local") not in {"local","cluster"}: raise RuntimeError("Invalid DATA_VIZ_MODE")
    if enabled(): models.signing_key()
    jobs.recover_interrupted()
    from . import managed_sources
    stop=None;thread=None
    if not enabled():
        import threading
        managed_sources.recover_local()
        stop=threading.Event()
        thread=threading.Thread(target=managed_sources.local_scheduler,args=(stop,storage.catalog_path()),daemon=True)
        thread.start()
    try: yield
    finally:
        if stop: stop.set();thread.join(timeout=2)


app = FastAPI(title='Prism · Data Workspace API', version='0.4.0',lifespan=lifespan)
app.add_middleware(WorkspaceMiddleware)
from . import agent, ai_models
from . import accounts,activity,assets,report_delivery,localization
from . import dataset_context,job_context
app.include_router(dataset_context.router)
app.include_router(job_context.router)
app.include_router(accounts.router)
app.include_router(activity.router)
app.include_router(assets.router)
app.include_router(report_delivery.router)
app.include_router(localization.router)
@app.get('/api/language')
def workspace_language():
    return accounts.language_policy()
app.include_router(agent.router)
app.include_router(ai_models.router)
from . import analysis_runs
app.include_router(analysis_runs.router)
from .cluster import sharing, control, shared_boards, uploads, metrics
from . import models, connectors
app.include_router(sharing.router)
app.include_router(control.router)
app.include_router(shared_boards.router)
app.include_router(uploads.router)
app.include_router(metrics.router)
app.include_router(models.router)
app.include_router(connectors.router)
from . import managed_sources
app.include_router(managed_sources.router)
from . import preparation
app.include_router(preparation.router)


def enqueue(kind,payload,key=None):
    return JSONResponse(cluster_jobs.submit(kind,payload,key),status_code=202)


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
async def upload_dataset(file: UploadFile, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        from .cluster import blobs
        try:
            filename,descriptor=await run_in_threadpool(blobs.stage_upload,file.filename,file.file)
            return await run_in_threadpool(enqueue,'upload',{'filename':filename,'input_object':descriptor},idempotency_key)
        finally: await file.close()
    filename, path = await imports.spool(file)
    if background:
        try: return JSONResponse(jobs.submit('upload', imports.ingest, filename, path, True),status_code=202)
        except BaseException:
            path.unlink(missing_ok=True);raise
    return await run_in_threadpool(imports.ingest, filename, path, True)


@app.post('/api/demo')
def demo(idempotency_key: str | None = Header(default=None)):
    if enabled(): return enqueue('demo',{},idempotency_key)
    return make_demo()


def make_demo():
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
def chart(identifier: str, config: ChartConfig, idempotency_key: str | None = Header(default=None)):
    if enabled():
        storage.get(identifier)
        return enqueue('chart',{'identifier':identifier,'spec':config.model_dump()},idempotency_key)
    return execution.chart(identifier, config)


@app.post('/api/datasets/{identifier}/analysis')
def analysis(identifier: str, config: AnalysisConfig, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        storage.get(identifier)
        return enqueue('analysis',{'identifier':identifier,'spec':config.model_dump()},idempotency_key)
    if background: return JSONResponse(jobs.submit('analysis',sql_analysis.run,identifier,config),status_code=202)
    try:
        return sql_analysis.run(identifier,config)
    except (ValueError,np.linalg.LinAlgError) as exc:
        raise HTTPException(422,'선택한 변수와 유효 행 수로 분석을 계산할 수 없습니다.') from exc


@app.get('/api/datasets/{identifier}/export')
def export_data(identifier: str, format: str = 'csv', idempotency_key: str | None = Header(default=None)):
    if enabled():
        storage.get(identifier)
        if format not in {'csv','json','parquet','xlsx'}: raise HTTPException(422,'지원하지 않는 내보내기 형식입니다.')
        return enqueue('export',{'identifier':identifier,'format':format},idempotency_key)
    path,name=exports.export(identifier,format)
    mime={'csv':'text/csv; charset=utf-8','json':'application/json','parquet':'application/vnd.apache.parquet','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}[format]
    return FileResponse(path,media_type=mime,filename=name,background=BackgroundTask(path.unlink,missing_ok=True))


@app.post('/api/datasets/join')
def join_datasets(spec: JoinSpec, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        storage.get(spec.left_id);storage.get(spec.right_id)
        return enqueue('join',{'spec':spec.model_dump()},idempotency_key)
    if background: return JSONResponse(jobs.submit('join',relational.create_join,spec),status_code=202)
    return relational.create_join(spec)


@app.post('/api/datasets/{identifier}/pivot')
def pivot_dataset(identifier: str, spec: PivotSpec, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        storage.get(identifier)
        return enqueue('pivot',{'identifier':identifier,'spec':spec.model_dump()},idempotency_key)
    if background: return JSONResponse(jobs.submit('pivot',relational.create_pivot,identifier,spec),status_code=202)
    return relational.create_pivot(identifier,spec)


@app.post('/api/datasets/{identifier}/query')
def query_dataset(identifier: str, spec: TableQuery, idempotency_key: str | None = Header(default=None)):
    if enabled():
        storage.get(identifier)
        return enqueue('query',{'identifier':identifier,'spec':spec.model_dump()},idempotency_key)
    return execution.query(identifier,spec)


@app.get('/api/datasets/{identifier}/definition')
def dataset_definition(identifier: str):
    definition=storage.definition(identifier)
    # File locations are server-owned implementation details.
    return {key:value for key,value in definition.items() if key not in {'path','external_files','object','objects'}}


@app.post('/api/imports')
def import_server_file(spec: ImportSpec, idempotency_key: str | None = Header(default=None)):
    if enabled():
        from .cluster.blobs import inbox
        descriptor=inbox(spec.path)
        return enqueue('upload',{'filename':spec.name or spec.path.split('/')[-1],'input_object':descriptor},idempotency_key)
    path=imports.resolve_import(spec.path)
    return JSONResponse(jobs.submit('import',imports.ingest,spec.name or path.name,path),status_code=202)


@app.get('/api/jobs/{identifier}')
def get_job(identifier: str):
    return jobs.get(identifier)


@app.get('/api/jobs')
def list_jobs():
    return jobs.list_jobs()


@app.get('/api/capabilities')
def capabilities():
    return {'mode':'cluster' if enabled() else 'local','async_queries':enabled(),'shared_dashboards':enabled(),'direct_upload':uploads.available()}


@app.get('/api/session')
def session():
    from .cluster.context import identity
    return {'subject':identity().subject,'workspace':identity().workspace}


@app.get('/api/ready')
def ready():
    if enabled():
        from .cluster import db,blobs
        try:
            if not db.ready() or not blobs.ready(): raise RuntimeError('dependencies unavailable')
        except Exception as exc: raise HTTPException(503,'공용 저장소가 준비되지 않았습니다.') from exc
    return {'status':'ready'}


@app.get('/api/jobs/{identifier}/download')
def download_job(identifier: str):
    if not enabled(): raise HTTPException(404,'파일이 없습니다.')
    from .cluster import blobs
    from fastapi.responses import RedirectResponse
    row=cluster_jobs.get(identifier,raw=True)
    if row['status']!='succeeded' or not row['result'] or 'export' not in row['result']: raise HTTPException(404,'내보내기 파일이 없습니다.')
    data=row['result']['export']
    return RedirectResponse(blobs.signed(data['object'],data['filename']),status_code=303,headers={'Cache-Control':'no-store'})


class BoardBody(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    widgets: list[dict[str,Any]] = Field(default_factory=list,max_length=100)
    revision: int | None = Field(default=None,ge=1)


def validate_canvas_widget(widget):
    import math
    import re
    kind = widget.get('kind', 'chart')
    if kind not in {'text', 'markdown', 'image', 'background'}:
        return False
    content = widget.get('content')
    if not isinstance(content, str):
        raise HTTPException(422, '캔버스 콘텐츠를 확인해 주세요.')
    if kind in {'image', 'background'}:
        if len(content) > 700000 or not (content.startswith('https://') or re.fullmatch(r'data:image/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+', content)):
            raise HTTPException(422, 'PNG·JPEG·WebP·GIF 이미지 또는 HTTPS 주소를 사용해 주세요.')
    elif len(content) > 20000:
        raise HTTPException(422, '텍스트는 2만 자까지 사용할 수 있습니다.')
    return True


def validate_canvas_layout(widget):
    import math
    layout = widget.get('layout')
    if layout is None: return
    if not isinstance(layout, dict) or any(type(layout.get(key)) not in (int, float) or not math.isfinite(layout[key]) for key in ('x', 'y', 'w', 'h', 'z')):
        raise HTTPException(422, '캔버스 위치와 크기를 확인해 주세요.')
    if abs(layout['x']) > 1000000 or abs(layout['y']) > 1000000 or not 180 <= layout['w'] <= 20000 or not 100 <= layout['h'] <= 20000 or abs(layout['z']) > 10000:
        raise HTTPException(422, '캔버스 위치와 크기 범위를 확인해 주세요.')


@app.get('/api/dashboards')
def get_dashboards():
    if not enabled():return assets.local_boards()
    return cluster_jobs.default_dashboard()


@app.put('/api/dashboards/{identifier}')
def put_dashboard(identifier: str, body: BoardBody):
    identifiers = [widget.get('id') for widget in body.widgets]
    if any(not isinstance(value, str) or not value for value in identifiers) or len(set(identifiers)) != len(identifiers):
        raise HTTPException(422, '위젯 ID는 비어 있거나 중복될 수 없습니다.')
    if len(json.dumps(body.widgets, ensure_ascii=False)) > 4*1024*1024:
        raise HTTPException(413, '대시보드 저장 크기 4 MiB를 초과했습니다.')
    for widget in body.widgets:
        if 'placed' in widget and type(widget['placed']) is not bool: raise HTTPException(422, '객체 배치 상태를 확인해 주세요.')
        validate_canvas_layout(widget)
        if validate_canvas_widget(widget): continue
        if not isinstance(widget.get('datasetId'),str) or not isinstance(widget.get('id'),str): raise HTTPException(422,'차트의 데이터셋과 ID를 확인해 주세요.')
        if widget.get('kind') == 'agent':
            try: agent.InsightRequest(columns=widget.get('agentColumns', []), prompt=widget.get('agentPrompt', 'Explain the selected statistics and current filters.'))
            except ValueError as exc: raise HTTPException(422, 'AI 위젯 열과 프롬프트를 확인해 주세요.') from exc
            agent.validate_columns(widget['datasetId'], widget.get('agentColumns', []))
            if widget.get('insightRunId'):
                saved = agent.saved_insight(widget['insightRunId'])
                if saved.get('scope',{}).get('dataset_id') != widget['datasetId']: raise HTTPException(422,'Explanation dataset mismatch.')
            title = widget.get('config', {}).get('title') if isinstance(widget.get('config'), dict) else None
            if not isinstance(title, str) or not 1 <= len(title) <= 120: raise HTTPException(422, 'AI 위젯 제목을 확인해 주세요.')
            continue
        if widget.get('kind') == 'table':
            columns = widget.get('tableColumns')
            if not isinstance(columns, list) or not 1 <= len(columns) <= 12 or any(not isinstance(name, str) or not name for name in columns) or len(set(columns)) != len(columns):
                raise HTTPException(422, '표에 표시할 열을 1~12개 선택해 주세요.')
            available = {column['name'] for column in storage.get(widget['datasetId'])['columns']}
            if any(name not in available for name in columns): raise HTTPException(422, '표시할 열이 데이터셋에 없습니다.')
            title = widget.get('config', {}).get('title') if isinstance(widget.get('config'), dict) else None
            if not isinstance(title, str) or not 1 <= len(title) <= 120: raise HTTPException(422, '표 제목을 확인해 주세요.')
            continue
        if widget.get('kind') == 'analysis':
            if not isinstance(widget.get('runId'), str) or not widget['runId']:
                raise HTTPException(422, '저장된 분석 실행을 선택해 주세요.')
            run = analysis_runs.get(widget.get('runId', ''))
            if run['result'].get('dataset_id') != widget['datasetId']:
                raise HTTPException(422, '분석 실행의 데이터셋이 일치하지 않습니다.')
            if widget.get('view', 'summary') not in {'summary', 'plot', 'table'}:
                raise HTTPException(422, '분석 위젯 종류를 확인해 주세요.')
            if widget.get('view') == 'plot' and not run['result'].get('plot'):
                raise HTTPException(422, '이 분석에는 그림이 없습니다.')
            index = widget.get('tableIndex', 0)
            if widget.get('view') == 'table' and (type(index) is not int or not 0 <= index < len(run['result']['tables'])):
                raise HTTPException(422, '분석 테이블을 확인해 주세요.')
        elif widget.get('kind', 'chart') != 'chart':
            raise HTTPException(422, '지원하지 않는 위젯입니다.')
        try: ChartConfig(**widget.get('config',{}))
        except ValueError as exc: raise HTTPException(422,'차트 설정을 확인해 주세요.') from exc
    return cluster_jobs.save_dashboard(identifier,body.name,body.widgets,body.revision) if enabled() else assets.save_local(identifier,body.name,body.widgets,body.revision)


import os
if os.environ.get('PRISM_STATIC_DIR'):
    from fastapi.staticfiles import StaticFiles
    app.mount('/',StaticFiles(directory=os.environ['PRISM_STATIC_DIR'],html=True),name='frontend')
