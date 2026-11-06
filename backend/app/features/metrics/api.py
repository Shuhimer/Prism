from fastapi import APIRouter, Query
from . import service
from .schemas import Definition, Revision

router = APIRouter(prefix='/api/metrics', tags=['business-metrics'])

@router.get('')
def catalog(dataset_id: str | None = None, limit: int = Query(200, ge=1, le=500), offset: int = Query(0, ge=0, le=1000000)):
    return service.catalog(dataset_id, limit, offset)

@router.post('')
def create(body: Definition):
    return service.save(body)

@router.get('/{identifier}/versions/{version}')
def get(identifier: str, version: int):
    return service.get(identifier, version, columns=True)

@router.post('/{identifier}/versions')
def revise(identifier: str, body: Revision):
    return service.save(Definition(**body.model_dump(exclude={'expected_version'})), identifier, body.expected_version)

@router.get('/{identifier}/impact')
def impact(identifier: str):
    return service.impact(identifier)
