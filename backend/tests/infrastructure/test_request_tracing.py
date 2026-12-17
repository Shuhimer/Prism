import json
from threading import Event
from uuid import UUID

from fastapi.testclient import TestClient

from app import jobs, storage
from app.bootstrap.application import create_app
from app.infrastructure import tracing


def test_request_ids_are_generated_and_record_only_route_templates(monkeypatch):
    events = []
    monkeypatch.delenv('PRISM_LOG_FORMAT', raising=False)
    monkeypatch.setattr(tracing._log, 'info', lambda _, line: events.append(json.loads(line)))
    app = create_app()

    @app.get('/trace-probe/{identifier}')
    def show_trace(identifier: str):
        trace = tracing.current_trace()
        return {'request_id': trace.request_id, 'route': trace.route}

    @app.get('/trace-failure')
    def fail():
        raise RuntimeError('private error')

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get('/trace-probe/private-path?secret=private-query',
                          headers={'X-Request-ID': 'untrusted-id'})
    rejected = client.get('/missing-private-path')
    failure = client.get('/trace-failure')
    request_ids = [item.headers['X-Request-ID'] for item in (response, rejected, failure)]
    assert len(set(request_ids)) == 3
    assert all(UUID(identifier).version == 4 for identifier in request_ids)
    assert response.json() == {'request_id': request_ids[0], 'route': '/trace-probe/{identifier}'}
    assert [(event['request_id'], event['route'], event['status'], event['outcome']) for event in events] == [
        (request_ids[0], '/trace-probe/{identifier}', 200, 'succeeded'),
        (request_ids[1], None, 404, 'rejected'),
        (request_ids[2], '/trace-failure', 500, 'error'),
    ]
    assert 'private' not in json.dumps(events)
    assert tracing.current_trace() == tracing.RequestTrace()

    monkeypatch.setenv('PRISM_LOG_FORMAT', 'legacy')
    assert client.get('/trace-probe/legacy').headers['X-Request-ID']
    assert len(events) == 3


def test_local_job_runs_with_the_request_trace(tmp_path, monkeypatch):
    events = []
    completed = Event()
    monkeypatch.delenv('DATA_VIZ_MODE', raising=False)
    monkeypatch.delenv('PRISM_LOG_FORMAT', raising=False)
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'workspace.sqlite3')

    def record(_, line):
        event = json.loads(line)
        events.append(event)
        if event['event'] == 'job.attempt':
            completed.set()

    monkeypatch.setattr(tracing._log, 'info', record)
    app = create_app()

    @app.post('/trace-job/{identifier}')
    def submit(identifier: str):
        def work():
            return {'request_id': tracing.current_trace().request_id}

        return jobs.submit('connection_test', work)

    response = TestClient(app).post('/trace-job/private')
    assert response.status_code == 200
    assert completed.wait(5)
    job_id = response.json()['id']
    request_id = response.headers['X-Request-ID']
    assert jobs.get(job_id)['result']['value'] == {'request_id': request_id}
    job_events = {event['event']: event for event in events if event['job_id'] == job_id}
    for event in job_events.values():
        assert event['request_id'] == request_id
        assert event['route'] == '/trace-job/{identifier}'
        assert event['duration_ms'] >= 0
    assert job_events['job.submit']['outcome'] == 'queued'
    assert job_events['job.attempt']['outcome'] == 'succeeded'
    assert job_events['job.attempt']['attempt'] == 1
    assert jobs.PREVIEW_EXECUTOR.submit(tracing.current_trace).result(5) == tracing.RequestTrace()
