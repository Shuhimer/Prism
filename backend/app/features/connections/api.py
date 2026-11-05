"""Admin-only connection management; queue payloads contain references, never secrets."""
from fastapi import APIRouter, HTTPException, UploadFile, Form
from fastapi.responses import JSONResponse
from ... import accounts, jobs
from ...cluster.context import enabled
from . import repository as registry
from .schemas import ConnectionSpec, Revision, catalog

router=APIRouter(prefix='/api/admin/connections',tags=['connection administration'])

@router.get('')
def listing():
    accounts.require_admin()
    return {'connections':[registry.public(row) for row in registry.rows()],'encryption_ready':registry.encryption_ready(),'types':catalog()}

@router.post('/files')
def upload_file(file:UploadFile,alias:str=Form(...),kind:str=Form(...),timeout_seconds:int=Form(60,ge=1,le=3600),enabled:bool=Form(True),resource_id:str=Form('',max_length=64),revision:int=Form(0,ge=0)):
    from .files import upload
    return upload(file,alias,kind,timeout_seconds,enabled,resource_id,revision)

@router.post('')
def save(spec:ConnectionSpec):
    return registry.save(spec)

@router.delete('/{alias}')
def remove(alias:str,spec:Revision):
    return registry.remove(alias,spec.revision)

@router.post('/{alias}/test')
def test(alias:str,spec:Revision):
    accounts.require_admin()
    row=registry.get(alias)
    if row['revision']!=spec.revision:raise HTTPException(409,'Connection changed. Reload before testing.')
    if not row['enabled']:raise HTTPException(409,'Enable the connection before testing.')
    payload={'alias':alias,'revision':spec.revision}
    if enabled():
        from ...api.jobs import enqueue
        return enqueue('connection_test',payload,None)
    from .probes import run
    return JSONResponse(jobs.submit('connection_test',run,payload),status_code=202)
