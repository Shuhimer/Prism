"""Dashboard HTTP contract delegates to the same use case as asset restoration."""
from fastapi import APIRouter
from . import service
from .schemas import BoardBody

router = APIRouter(tags=['dashboards'])


@router.get('/api/dashboards')
def get_dashboards():
    return service.get_dashboards()


@router.put('/api/dashboards/{identifier}')
def put_dashboard(identifier: str, body: BoardBody):
    return service.put_dashboard(identifier, body)
