from fastapi import APIRouter
from . import service
from .schemas import Graph, RecommendationRequest, DiscoveryRequest, EvidenceRequest, AnalysisPlanRequest
router=APIRouter(prefix='/api/relationships',tags=['dataset-relationships'])
@router.get('')
def read(): return service.read()
@router.put('')
def save(body:Graph): return service.save(body)
@router.post('/recommendations')
def recommendations(body:RecommendationRequest): return {'recommendations':service.recommend(body.dataset_ids)}

@router.post('/discovery')
def discovery(body:DiscoveryRequest):
    from .discovery import discover
    return discover(body)

@router.post('/evidence')
def evidence(body:EvidenceRequest):
    from .evidence import inspect
    return inspect(body)

@router.post('/analysis-plan')
def analysis_plan(body:AnalysisPlanRequest):
    from .planning import plan
    return plan(body)
