"""Authenticated job controls, separate from worker transport."""
from fastapi import APIRouter, HTTPException
from .context import enabled
from . import repository

router = APIRouter()

@router.post('/api/jobs/{identifier}/cancel')
def cancel_job(identifier: str):
    if not enabled():
        from .. import jobs
        return jobs.cancel_agent(identifier)
    return repository.cancel(identifier)
