"""Composition root for HTTP routes, middleware and optional static UI."""
import os
from fastapi import FastAPI
from .static_ui import StaticUI
from .visual_responses import VisualResponseCompression
from ..cluster.auth import WorkspaceMiddleware
from .. import (
    accounts, activity, assets, report_delivery, localization, workspaces,
    dataset_context, job_context, agent, agent_runs, ai_models, analysis_runs,
    models, connectors, managed_sources, preparation,
)
from ..cluster import sharing, control, shared_boards, uploads, metrics
from ..features.datasets import api as datasets
from ..features.dashboards import api as dashboards
from ..api import directory, system
from ..features.agent_support import prompt_rollout
from ..features.relationships import api as relationships
from ..features.metrics import api as business_metrics
from ..features.connections import api as connections
from ..features.mcp import transport as mcp
from .lifecycle import lifespan


def create_app():
    app = FastAPI(title='Prism · Data Workspace API', version='0.4.0', lifespan=lifespan)
    app.add_middleware(VisualResponseCompression)
    app.add_middleware(WorkspaceMiddleware)
    for module in (
        dataset_context, job_context, accounts, activity, assets, report_delivery, workspaces,
        localization, agent, prompt_rollout, agent_runs, ai_models, analysis_runs, sharing, control,
        shared_boards, uploads, metrics, models, connectors, managed_sources,
        preparation, datasets, dashboards, relationships, business_metrics, connections, directory, system, mcp,
    ):
        app.include_router(module.router)
    if os.environ.get('PRISM_STATIC_DIR'):
        app.mount('/', StaticUI(directory=os.environ['PRISM_STATIC_DIR'], html=True), name='frontend')
    return app
