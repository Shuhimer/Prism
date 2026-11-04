from fastapi import APIRouter
from . import service
from .schemas import Graph, RecommendationRequest
router=APIRouter(prefix='/api/relationships',tags=['dataset-relationships'])
@router.get('')
def read(): return service.read()
@router.put('')
def save(body:Graph): return service.save(body)
@router.post('/recommendations')
def recommendations(body:RecommendationRequest): return {'recommendations':service.recommend(body.dataset_ids)}
