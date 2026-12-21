"""Compress large interactive JSON reads, including their cluster job responses."""

import re

from starlette.datastructures import Headers
from starlette.middleware.gzip import GZipResponder, IdentityResponder

from .encoding import prefers_gzip

_READ_PATH = re.compile(
    r"/api/(?:datasets(?:/[^/]+(?:/schema)?)?|jobs/[^/]+|shared-dashboards/[^/]+/jobs/[^/]+)"
)
_QUERY_PATH = re.compile(
    r"/api/(?:datasets/[^/]+/(?:chart|chart-previews|query|distribution)"
    r"|shared-dashboards/[^/]+/widgets/[^/]+/(?:chart|table|distribution))"
)


class VisualResponseCompression:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            route = (
                _READ_PATH
                if scope["method"] == "GET"
                else _QUERY_PATH
                if scope["method"] == "POST"
                else None
            )
            if route and route.fullmatch(scope["path"]):
                if prefers_gzip(Headers(scope=scope).get("accept-encoding", "")):
                    # Starlette moves large-body compression off the event loop.
                    responder = GZipResponder(
                        self.app, minimum_size=8192, compresslevel=1
                    )
                else:
                    responder = IdentityResponder(self.app, minimum_size=8192)
                return await responder(scope, receive, send)
        return await self.app(scope, receive, send)
