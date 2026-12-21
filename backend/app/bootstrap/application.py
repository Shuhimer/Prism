"""Composition root for HTTP routes, middleware and optional static UI."""

import os
from time import monotonic
from uuid import uuid4
from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from .static_ui import StaticUI
from .visual_responses import VisualResponseCompression
from ..cluster.auth import WorkspaceMiddleware
from .. import (
    accounts,
    activity,
    assets,
    report_delivery,
    localization,
    workspaces,
    dataset_context,
    job_context,
    agent,
    agent_runs,
    ai_models,
    analysis_runs,
    models,
    connectors,
    managed_sources,
    preparation,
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
from ..infrastructure.tracing import RequestTrace, event, trace_scope
from .lifecycle import lifespan


class RequestTracing:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid4().hex
        started = monotonic()
        status = None
        outcome = "error"

        async def send_traced(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        with trace_scope(RequestTrace(request_id), scope):
            try:
                await self.app(scope, receive, send_traced)
                if status is not None:
                    outcome = (
                        "error"
                        if status >= 500
                        else "rejected"
                        if status >= 400
                        else "succeeded"
                    )
            finally:
                event("http.request", started, outcome, status=status)


class PrismApplication(FastAPI):
    def build_middleware_stack(self):
        # Include early middleware responses and Starlette's generic 500 handler.
        return RequestTracing(super().build_middleware_stack())


def create_app():
    app = PrismApplication(
        title="Prism · Data Workspace API", version="0.4.0", lifespan=lifespan
    )
    app.add_middleware(VisualResponseCompression)
    app.add_middleware(WorkspaceMiddleware)
    for module in (
        dataset_context,
        job_context,
        accounts,
        activity,
        assets,
        report_delivery,
        workspaces,
        localization,
        agent,
        prompt_rollout,
        agent_runs,
        ai_models,
        analysis_runs,
        sharing,
        control,
        shared_boards,
        uploads,
        metrics,
        models,
        connectors,
        managed_sources,
        preparation,
        datasets,
        dashboards,
        relationships,
        business_metrics,
        connections,
        directory,
        system,
        mcp,
    ):
        app.include_router(module.router)
    if os.environ.get("PRISM_STATIC_DIR"):
        app.mount(
            "/",
            StaticUI(directory=os.environ["PRISM_STATIC_DIR"], html=True),
            name="frontend",
        )
    return app
