"""Dataset HTTP routes; local/queued response policy belongs to this boundary."""
import numpy as np
from fastapi import APIRouter, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from ... import imports, jobs, storage
from ...analysis import AnalysisConfig
from ...charts import ChartRequest
from ...query_models import JoinSpec, PivotSpec, TableQuery, ImportSpec
from ...cluster.context import enabled
from ...api.jobs import enqueue
from . import service
from ..tables.wire import dataset_response,table_response
from .distributions import DistributionRequest, distribution, distribution_job
from ..visualization.chart_previews import PreviewBatch, run as run_previews
from ..analytics.availability import AvailabilityRequest, availability
from ..analytics.feature_screening import FeatureScreeningRequest, screen

router = APIRouter(tags=['datasets'])


@router.get('/api/chart-catalog')
def chart_catalog():
    from ..visualization.contracts import catalog
    return catalog()


@router.get('/api/datasets')
def datasets():
    return service.list_datasets()


@router.post('/api/datasets')
async def upload_dataset(file: UploadFile, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        from ...cluster import blobs
        try:
            filename, descriptor = await run_in_threadpool(blobs.stage_upload, file.filename, file.file)
            return await run_in_threadpool(enqueue, 'upload', {'filename': filename, 'input_object': descriptor}, idempotency_key)
        finally:
            await file.close()
    filename, path = await imports.spool(file)
    if background:
        try:
            job = jobs.submit('upload', service.ingest, filename, path, True)
            return JSONResponse(job, status_code=202)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
    return dataset_response(await run_in_threadpool(service.ingest, filename, path, True))


@router.post('/api/demo')
def demo(idempotency_key: str | None = Header(default=None)):
    if enabled():
        return enqueue('demo', {}, idempotency_key)
    return service.make_demo()


@router.get('/api/datasets/{identifier}')
def dataset(identifier: str):
    return dataset_response(service.get(identifier))


@router.get('/api/datasets/{identifier}/schema')
def dataset_schema(identifier: str):
    profile=service.get(identifier)
    return {key:profile[key] for key in ('id','name','rows','columns')}


@router.post('/api/datasets/{identifier}/chart')
def chart(identifier: str, config: ChartRequest, idempotency_key: str | None = Header(default=None)):
    if config.prompt_evidence:
        from ..agent_support.prompt_rollout import enabled_for_workspace
        if not enabled_for_workspace():
            config = config.model_copy(update={'prompt_evidence': False})
    if enabled():
        service.check_read_access(identifier)
        exclude = set()
        if config.include_selections:
            exclude.add('preview_only')
        if not config.prompt_evidence:
            exclude.add('prompt_evidence')
        return enqueue('chart', {'identifier': identifier, 'spec': config.model_dump(exclude=exclude)}, idempotency_key)
    return service.chart(identifier, config)


@router.post('/api/datasets/{identifier}/chart-previews')
def chart_previews(identifier: str, batch: PreviewBatch, idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.check_read_access(identifier)
        return enqueue('chart_previews', {'identifier': identifier, 'spec': batch.model_dump()}, idempotency_key)
    return run_previews(identifier, batch)


@router.post('/api/datasets/{identifier}/analysis/candidates')
def analysis_candidates(identifier: str, config: AnalysisConfig, idempotency_key: str | None = Header(default=None)):
    from ..analytics.feature_candidates import recommend
    service.get(identifier)
    if enabled():
        return enqueue('analysis_candidates', {'identifier':identifier,'spec':config.model_dump()}, idempotency_key)
    return JSONResponse(jobs.submit('analysis_candidates', recommend, identifier, config), status_code=202)


@router.post('/api/datasets/{identifier}/analysis/availability')
def analysis_availability(identifier: str, request: AvailabilityRequest):
    return availability(identifier, request.config)


@router.post('/api/datasets/{identifier}/feature-screening', status_code=202)
@storage.pinned_entry
def feature_screening(identifier: str, request: FeatureScreeningRequest, idempotency_key: str | None = Header(default=None)):
    storage.authorize_payload({'identifier': identifier})
    if enabled():
        return enqueue('feature_screening', {'identifier': identifier, 'spec': request.model_dump()}, idempotency_key)
    return JSONResponse(jobs.submit('feature_screening', screen, identifier, request), status_code=202)


@router.post('/api/datasets/{identifier}/analysis/validate')
def validate_analysis(identifier: str, config: dict):
    from ..analytics.preflight import check
    from pydantic import ValidationError
    service.get(identifier)
    try:parsed=AnalysisConfig.model_validate(config)
    except ValidationError as exc:
        return {'valid':False,'errors':['.'.join(map(str,item['loc']))+': '+item['msg'] for item in exc.errors(include_input=False)],'warnings':[],'valid_rows':None}
    if enabled():
        # HTTP preflight reads the same versioned Parquet objects as the workers.
        from ...cluster import blobs
        with blobs.cache_scope():
            return check(identifier, parsed)
    return check(identifier, parsed)


@router.post('/api/datasets/{identifier}/analysis')
def analysis(identifier: str, config: AnalysisConfig, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.get(identifier)
        spec = config.model_dump(exclude={'features'} if 'features' not in config.model_fields_set else None)
        return enqueue('analysis', {'identifier': identifier, 'spec': spec}, idempotency_key)
    if background:
        return JSONResponse(jobs.submit('analysis', service.analyze, identifier, config), status_code=202)
    try:
        return service.analyze(identifier, config)
    except (ValueError, np.linalg.LinAlgError) as exc:
        raise HTTPException(422, '선택한 변수와 유효 행 수로 분석을 계산할 수 없습니다.') from exc


@router.get('/api/datasets/{identifier}/export')
def export_data(identifier: str, format: str = 'csv', idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.get(identifier)
        if format not in {'csv', 'json', 'parquet', 'xlsx'}:
            raise HTTPException(422, '지원하지 않는 내보내기 형식입니다.')
        return enqueue('export', {'identifier': identifier, 'format': format}, idempotency_key)
    path, name = service.export(identifier, format)
    mime = {
        'csv': 'text/csv; charset=utf-8',
        'json': 'application/json',
        'parquet': 'application/vnd.apache.parquet',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    }[format]
    return FileResponse(path, media_type=mime, filename=name, background=BackgroundTask(path.unlink, missing_ok=True))


@router.post('/api/datasets/join')
def join_datasets(spec: JoinSpec, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.get(spec.left_id)
        service.get(spec.right_id)
        return enqueue('join', {'spec': spec.model_dump()}, idempotency_key)
    if background:
        return JSONResponse(jobs.submit('join', service.join, spec), status_code=202)
    return dataset_response(service.join(spec))


@router.post('/api/datasets/{identifier}/pivot')
def pivot_dataset(identifier: str, spec: PivotSpec, background: bool = False, idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.get(identifier)
        return enqueue('pivot', {'identifier': identifier, 'spec': spec.model_dump()}, idempotency_key)
    if background:
        return JSONResponse(jobs.submit('pivot', service.pivot, identifier, spec), status_code=202)
    return dataset_response(service.pivot(identifier, spec))


@router.post('/api/datasets/{identifier}/query')
def query_dataset(identifier: str, spec: TableQuery, idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.check_read_access(identifier)
        return enqueue('query', {'identifier': identifier, 'spec': spec.model_dump()}, idempotency_key)
    return table_response(service.query(identifier, spec))


@router.get('/api/datasets/{identifier}/definition')
def dataset_definition(identifier: str):
    return service.public_definition(identifier)


@router.post('/api/imports')
def import_server_file(spec: ImportSpec, idempotency_key: str | None = Header(default=None)):
    if enabled():
        from ...cluster.blobs import inbox
        descriptor = inbox(spec.path)
        return enqueue('upload', {'filename': spec.name or spec.path.split('/')[-1], 'input_object': descriptor}, idempotency_key)
    path = imports.resolve_import(spec.path)
    return JSONResponse(jobs.submit('import', service.ingest, spec.name or path.name, path), status_code=202)


@router.post('/api/datasets/{identifier}/distribution')
def dataset_distribution(identifier: str, spec: DistributionRequest, idempotency_key: str | None = Header(default=None)):
    if enabled():
        service.check_read_access(identifier)
        return enqueue('distribution', {'identifier': identifier, 'spec': spec.model_dump()}, idempotency_key)
    from ... import storage, assets
    assets.visible('dataset', identifier)
    definition = storage.definition(identifier)
    if definition['kind'] != 'file' or 'path' not in definition or spec.mode != 'first':
        storage.authorize_payload({'identifier': identifier})
        return JSONResponse(jobs.submit('distribution', distribution_job, identifier, spec), status_code=202)
    return distribution(identifier, spec)
