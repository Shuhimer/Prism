"""Directory boundary tests with a deployment-selected plugin and a real HTTP service."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread

from fastapi import HTTPException
import pytest

from app.features import directory_provider as directory


def lookup(operation="people", **params):
    return directory.external_query(operation, workspace="team", actor="user-12", purpose="share",
                                    board_id="dashboard-7", params=params)


@pytest.fixture
def http_provider(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state = self.server
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state.requests.append((self.path, self.headers.get("Authorization"), body))
            self.send_response(state.status)
            if state.status == 302:
                self.send_header("Location", "/redirect-target")
            self.send_header("Content-Length", str(len(state.body)))
            self.end_headers()
            self.wfile.write(state.body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.requests = []
    server.status = 200
    server.body = b'{"items":[]}'
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("PRISM_DIRECTORY_PROVIDER", "http")
    monkeypatch.setenv("PRISM_DIRECTORY_URL", f"http://127.0.0.1:{server.server_port}/internal/")
    monkeypatch.setenv("PRISM_DIRECTORY_TOKEN", "fixture-key")
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_http_forwards_server_scope_and_returns_only_public_fields(http_provider):
    http_provider.body = json.dumps({"items": [
        {"subject": "stable-sub", "display_name": "Kim", "unit_name": "Sales", "private_field": "omitted"}
    ], "next_cursor": "another-page", "total_headcount": 1000}).encode()
    page = lookup(q="Kim", unit_id="sales", cursor=None, limit=12)
    assert page == {"items": [{"subject": "stable-sub", "display_name": "Kim", "unit_name": "Sales"}],
                    "next_cursor": "another-page"}
    assert http_provider.requests == [("/internal/v1/people", "Bearer fixture-key", {
        "workspace": "team", "actor": "user-12", "purpose": "share", "board_id": "dashboard-7",
        "params": {"q": "Kim", "unit_id": "sales", "cursor": None, "limit": 12}})]


def test_http_units_and_resolve(http_provider):
    http_provider.body = b'{"items":[{"id":"sales","name":"Sales","parent":"root"}]}'
    assert lookup("units", parent_id=None)["items"] == [{"id": "sales", "name": "Sales"}]
    http_provider.body = b'{"items":[{"subject":"u","display_name":"U"}]}'
    assert lookup("resolve", subjects=["u", "missing"]) == {
        "items": [{"subject": "u", "display_name": "U"}], "next_cursor": None}
    assert [item[0] for item in http_provider.requests] == ["/internal/v1/units", "/internal/v1/resolve"]


@pytest.mark.parametrize("status,body", [
    (302, b""),
    (500, b"private-internal-error"),
    (200, b"x" * (directory.MAX_RESPONSE_BYTES + 1)),
    (200, b'{"items":[{"subject":"unrequested","display_name":"Private"}]}'),
    (200, b'{"items":[],"next_cursor":"not-valid-for-resolve"}'),
    (200, b'{"items":[{"subject":2,"display_name":"Invalid"}]}'),
    (200, b'{"items":[{"subject":"u","display_name":"U"},{"subject":"u","display_name":"U"}]}'),
])
def test_malformed_and_failed_responses_are_bounded_and_sanitized(http_provider, status, body):
    http_provider.status, http_provider.body = status, body
    with pytest.raises(HTTPException) as error:
        lookup("resolve", subjects=["u"])
    assert error.value.status_code == 503
    assert error.value.detail == "Organization directory unavailable."
    assert len(http_provider.requests) == 1


def test_installed_named_entry_point(monkeypatch, tmp_path):
    (tmp_path / "example_directory.py").write_text(
        "def query(operation, request):\n"
        "    assert operation == 'people' and request['workspace'] == 'team'\n"
        "    return {'items':[{'subject':request['actor'], 'display_name':'Caller'}]}\n")
    dist_info = tmp_path / "example_directory-1.0.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text("Name: example-directory\nVersion: 1.0\n")
    (dist_info / "entry_points.txt").write_text(
        "[prism.directory.v1]\nexample-corp = example_directory:query\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("PRISM_DIRECTORY_PROVIDER", "example-corp")
    directory._load_plugin.cache_clear()
    try:
        assert lookup()["items"] == [{"subject": "user-12", "display_name": "Caller"}]
    finally:
        directory._load_plugin.cache_clear()


def test_default_uses_local_only_and_unavailable_selection_fails_closed(monkeypatch):
    monkeypatch.delenv("PRISM_DIRECTORY_PROVIDER", raising=False)
    assert lookup() is None
    monkeypatch.setenv("PRISM_DIRECTORY_PROVIDER", "not-installed-for-prism-tests")
    with pytest.raises(HTTPException) as error:
        lookup()
    assert error.value.status_code == 503


@pytest.mark.parametrize("timeout", ["nan", "0", "-1", "301"])
def test_invalid_timeout(monkeypatch, timeout):
    monkeypatch.setenv("PRISM_DIRECTORY_PROVIDER", "http")
    monkeypatch.setenv("PRISM_DIRECTORY_URL", "https://example.invalid")
    monkeypatch.setenv("PRISM_DIRECTORY_TIMEOUT_SECONDS", timeout)
    with pytest.raises(HTTPException) as error:
        lookup()
    assert error.value.status_code == 503
