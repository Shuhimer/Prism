"""Authenticated job controls, separate from worker transport."""
from fastapi import APIRouter, HTTPException
from .context import enabled
from . import repository

router = APIRouter()

@router.post('/api/jobs/{identifier}/cancel')
def cancel_job(identifier: str):
    if not enabled():
        raise HTTPException(409, '작업 취소는 cluster 모드에서 사용할 수 있습니다.')
    return repository.cancel(identifier)
