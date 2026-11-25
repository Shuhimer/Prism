"""Workspace rollout and optional payload-free product events for next questions."""
import os
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ... import accounts, activity
from ...cluster.context import enabled as cluster_enabled, identity

router = APIRouter()


def enabled_for_workspace():
    # Local installations get the new experience. Cluster pilots opt in by workspace ID.
    configured = os.getenv('PRISM_AI_NEXT_QUESTION_WORKSPACES')
    if configured is None:
        return not cluster_enabled()
    workspaces = {part.strip() for part in configured.split(',') if part.strip()}
    return '*' in workspaces or identity().workspace in workspaces


def metrics_enabled():
    return enabled_for_workspace() and os.getenv('PRISM_AI_NEXT_QUESTION_METRICS', '').strip().lower() in {'1', 'true', 'yes'}


class PromptEvent(BaseModel):
    model_config = ConfigDict(extra='forbid')
    event: Literal['opportunity', 'reveal', 'shown', 'chosen', 'completed', 'empty', 'failed']
    stage: Literal['dataset_exploration', 'analysis_result', 'dashboard_chart']
    duration_ms: int = Field(default=0, ge=0, le=86_400_000)


@router.post('/api/agent/next-question-events')
def record_event(event: PromptEvent):
    accounts.ensure_member()
    if not metrics_enabled():
        raise HTTPException(404, 'Next-question metrics are disabled.')
    # Reuse workspace/user isolation and activity retention rather than storing prompt content.
    activity.safe_record('next_question', event.stage, event.event, event.duration_ms)
    return {'accepted': True}
