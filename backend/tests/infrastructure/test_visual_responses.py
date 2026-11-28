from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.bootstrap.visual_responses import VisualResponseCompression


def test_large_visual_payloads_negotiate_without_altering_data():
    data = [{'product': 'example', 'value': n} for n in range(2000)]

    async def endpoint(request):
        return JSONResponse(data if 'small' not in request.query_params else data[:1])

    app = Starlette(routes=[Route('/{path:path}', endpoint, methods=['GET', 'POST'])])
    app.add_middleware(VisualResponseCompression)
    with TestClient(app) as client:
        for path, method in [
            ('/api/datasets/example', 'GET'), ('/api/datasets/example/schema', 'GET'),
            ('/api/datasets/example/chart', 'POST'), ('/api/datasets/example/query', 'POST'),
            ('/api/jobs/example', 'GET'), ('/api/shared-dashboards/board/jobs/job', 'GET'),
            ('/api/shared-dashboards/board/widgets/widget/chart', 'POST'),
        ]:
            compressed = client.request(method, path, headers={'Accept-Encoding':'gzip'})
            raw = client.request(method, path, headers={'Accept-Encoding':'gzip;q=0'})
            assert compressed.content == raw.content and compressed.json() == data
            assert compressed.headers['content-encoding'] == 'gzip'
            assert int(compressed.headers['content-length']) < len(raw.content) // 2
            assert 'content-encoding' not in raw.headers
            assert 'Accept-Encoding' in raw.headers['vary']
        for path in ['/api/datasets/example?small=1', '/api/datasets/example/export', '/api/jobs/example/download', '/api/agent/chat']:
            assert 'content-encoding' not in client.get(path, headers={'Accept-Encoding':'gzip'}).headers
