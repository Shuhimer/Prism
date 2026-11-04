"""Admin-only connection management; queue payloads contain references, never secrets."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from ... import accounts, jobs
from ...cluster.context import enabled, identity
from . import repository as registry
from .schemas import ConnectionSpec, Revision, catalog

router=APIRouter(prefix='/api/admin/connections',tags=['connection administration'])

@router.get('')
def listing():
    accounts.require_admin()
    from ...connectors import environment_config
    deployed=[{'alias':alias,'kind':entry['kind'],'origin':'deployment','enabled':True,'revision':0,'settings':{},'credential_fields':[],'timeout_seconds':entry.get('timeout_seconds',60)} for alias,entry in environment_config().items() if not enabled() or identity().workspace in entry.get('workspaces',[])]
    return {'connections':[registry.public(row) for row in registry.rows()]+deployed,'encryption_ready':registry.encryption_ready(),'types':catalog()}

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
