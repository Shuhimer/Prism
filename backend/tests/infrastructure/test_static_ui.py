import gzip

from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.testclient import TestClient

from app.bootstrap.static_ui import StaticUI


def test_precompressed_ui_negotiation_and_cache_policy(tmp_path):
    assets = tmp_path / 'assets'
    assets.mkdir()
    script = assets / 'workspace-testHASH.js'
    script.write_bytes(b'const x = 1;\n' * 500)
    compressed = gzip.compress(script.read_bytes())
    script.with_suffix('.js.gz').write_bytes(compressed)
    (tmp_path / 'index.html').write_text('<main>Prism</main>')
    app = Starlette(routes=[Mount('/', app=StaticUI(directory=tmp_path, html=True))])
    with TestClient(app) as client:
        path = '/assets/' + script.name
        gz = client.get(path, headers={'Accept-Encoding': 'gzip'})
        assert gz.content == script.read_bytes()
        assert gz.headers['content-encoding'] == 'gzip'
        assert int(gz.headers['content-length']) == len(compressed)
        assert 'javascript' in gz.headers['content-type']
        assert 'immutable' in gz.headers['cache-control']
        assert 'Accept-Encoding' in gz.headers['vary']
        unchanged = client.get(path, headers={'Accept-Encoding': 'gzip', 'If-None-Match': gz.headers['etag']})
        assert unchanged.status_code == 304
        assert 'Accept-Encoding' in unchanged.headers['vary']
        for encoding in ('identity', 'gzip;q=0, *;q=1', 'gzip;q=0.1, identity'):
            identity = client.get(path, headers={'Accept-Encoding': encoding, 'If-None-Match': gz.headers['etag']})
            assert identity.status_code == 200 and identity.content == script.read_bytes()
            assert 'content-encoding' not in identity.headers
        assert client.get(path, headers={'Range': 'bytes=0-3'}).content == b'cons'
        assert client.get('/').headers['cache-control'] == 'no-cache'
        assert client.head(path).content == b''
        script.with_suffix('.js.gz').unlink()
        assert client.get(path).content == script.read_bytes()
