"""Health, session, job transport and legacy bounded analysis endpoints."""
from typing import Any
from fastapi import APIRouter, HTTPException, UploadFile
from .. import accounts, jobs
from ..ingestion import profile, read_upload
from ..cluster.context import enabled
from ..cluster import repository as cluster_jobs, uploads

router = APIRouter()
MAX_BYTES = 5 * 1024 * 1024


@router.get('/api/language')
def workspace_language():
    return accounts.language_policy()


@router.get('/api/health')
def health():
    return {'status': 'ok'}


@router.post('/api/analyze')
async def analyze(file: UploadFile):
    _, frame = await read_upload(file, max_bytes=MAX_BYTES)
    return profile(frame)


@router.get('/api/jobs/{identifier}')
def get_job(identifier: str) -> dict[str, Any]:
    job=jobs.get(identifier)
    if job['kind']=='agent_chat':
        value=(job['result'] or {}).get('value') or {}
        if '_continue_now' in value or '_retry_after' in value:
            job['result']={**job['result'],'value':{key:item for key,item in value.items()
                                                    if key not in {'_continue_now','_retry_after'}}}
    return job


@router.get('/api/jobs')
def list_jobs():
    return jobs.list_jobs()


@router.get('/api/capabilities')
def capabilities():
    return {'mode':'cluster' if enabled() else 'local','async_queries':enabled(),'shared_dashboards':enabled(),'direct_upload':uploads.available()}


@router.get('/api/session')
def session():
    from ..cluster.context import identity
    return {'subject':identity().subject,'workspace':identity().workspace}


@router.get('/api/ready')
def ready():
    if enabled():
        from ..cluster import db,blobs
        try:
            if not db.ready() or not blobs.ready(): raise RuntimeError('dependencies unavailable')
        except Exception as exc: raise HTTPException(503,'공용 저장소가 준비되지 않았습니다.') from exc
    return {'status':'ready'}


@router.get('/api/jobs/{identifier}/download')
def download_job(identifier: str):
    if not enabled(): raise HTTPException(404,'파일이 없습니다.')
    from ..cluster import blobs
    from fastapi.responses import RedirectResponse
    row=cluster_jobs.get(identifier,raw=True)
    if row['status']!='succeeded' or not row['result'] or 'export' not in row['result']: raise HTTPException(404,'내보내기 파일이 없습니다.')
    data=row['result']['export']
    return RedirectResponse(blobs.signed(data['object'],data['filename']),status_code=303,headers={'Cache-Control':'no-store'})
