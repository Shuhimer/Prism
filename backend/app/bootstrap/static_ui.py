"""Serve built UI bundles without recompressing them on each request."""
import re

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

_HASHED_ASSET = re.compile(r'assets/[\w.-]+-[\w-]{8}\.(js|css)')


def _prefers_gzip(header: str) -> bool:
    weights = {}
    for entry in header.lower().split(','):
        coding, _, parameters = entry.strip().partition(';')
        try:
            quality = float(parameters.strip().removeprefix('q=')) if parameters else 1
        except ValueError:
            continue
        if 0 <= quality <= 1:
            weights[coding.strip()] = quality
    gzip = weights.get('gzip', weights.get('*', 0))
    return gzip > 0 and gzip >= weights.get('identity', 0)


class StaticUI(StaticFiles):
    async def get_response(self, path, scope):
        match = _HASHED_ASSET.fullmatch(path)
        if not match:
            response = await super().get_response(path, scope)
            if path in ('.', '', 'index.html'):
                response.headers['Cache-Control'] = 'no-cache'
            return response

        headers = Headers(scope=scope)
        response = None
        if _prefers_gzip(headers.get('accept-encoding', '')) and 'range' not in headers:
            try:
                compressed = await super().get_response(path + '.gz', scope)
            except HTTPException as error:
                if error.status_code != 404:
                    raise
            else:
                if compressed.status_code in (200, 304):
                    response = compressed
                    response.headers['Content-Encoding'] = 'gzip'
                    if response.status_code == 200:
                        response.headers['Content-Type'] = ('text/javascript' if match[1] == 'js' else 'text/css') + '; charset=utf-8'
        if response is None:
            response = await super().get_response(path, scope)
        if response.status_code in (200, 304):
            response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
            response.headers.add_vary_header('Accept-Encoding')
        return response
