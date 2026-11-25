"""Exercise v2 prompt authorization through both API replicas and live workers."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

from ..support.sharing_scenarios import wait


def test_chart_prompt_result_and_provider_are_blocked_by_board_revocation(cluster):
    requests = []
    block_provider = threading.Event()
    provider_entered = threading.Event()
    provider_release = threading.Event()

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            message = request['messages'][-1]['content']
            if isinstance(message, list):
                if any(part['type'] == 'image_url' for part in message):
                    self.send_error(400, 'Image input unsupported')
                    return
                message = ''.join(part['text'] for part in message if part['type'] == 'text')
            evidence = json.loads(message)
            requests.append(evidence)
            candidate = next(item for item in evidence['candidates'] if item['action_id'] == 'explain_chart_filters')
            text = f"Explain the active filters for {evidence['target_label']}."
            if block_provider.is_set():
                provider_entered.set()
                provider_release.wait(20)
            content = json.dumps({'items': [{'id': candidate['id'], 'text': text}]})
            response = json.dumps({'choices': [{'message': {'content': content}}]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    workspace = cluster['prompt_workspace']
    board_id, widget_id = uuid4().hex, uuid4().hex
    board_path = f'/api/dashboards/{board_id}'
    with ThreadingHTTPServer(('127.0.0.1', 0), Provider) as provider:
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        try:
            with (cluster['client'](workspace) as owner, cluster['client'](workspace) as viewer,
                  cluster['client'](workspace, 18081) as viewer_replica):
                auth = {'Authorization': 'Bearer ' + cluster['token'](workspace, 'viewer')}
                viewer.headers.update(auth)
                viewer_replica.headers.update(auth)
                assert viewer.get('/api/me').status_code == 200
                model = viewer.post('/api/ai-models', json={
                    'name': 'Prompt test provider', 'model': 'fixture', 'text_only': True,
                    'base_url': f'http://127.0.0.1:{provider.server_port}/v1',
                })
                assert model.status_code == 201, model.text
                assert viewer.get('/api/agent/status').json()['prompt_contract_version'] == 2

                uploaded = wait(owner, owner.post('/api/datasets', files={
                    'file': ('orders.csv', b'category,value\na,10\nb,20\nprivate-filter-value,30\n'),
                }))
                dataset = uploaded['result']['dataset_id']
                chart = {'kind': 'bar', 'x': 'category', 'y': 'value', 'title': 'Restricted widget'}
                board = owner.put(board_path, json={'name': 'Restricted board', 'widgets': [
                    {'id': widget_id, 'datasetId': dataset, 'config': chart},
                ]})
                assert board.status_code == 200, board.text
                access_path = board_path + '/members'
                assert owner.put(access_path, json={'subject': 'viewer', 'role': 'viewer'}).status_code == 200
                filters = [{'column': 'category', 'operator': 'in', 'values': ['private-filter-value']}]
                chart_response = viewer.post(f'/api/datasets/{dataset}/chart', json={
                    **chart, 'cross_filters': filters, 'prompt_evidence': True,
                })
                saved_chart = wait(viewer_replica, chart_response)['result']['value']
                prompt = {
                    'contract_version': 2, 'ui_language': 'en', 'stage': 'dashboard_chart', 'selection': 'explicit',
                    'model_id': model.json()['id'], 'board_revision': board.json()['revision'],
                    'chart_state': 'ready', 'chart_receipt': saved_chart['prompt_evidence'],
                    'context': {
                        'page': 'dashboard', 'dataset_id': dataset, 'dataset_version': dataset,
                        'board_id': board_id, 'widget_id': widget_id, 'chart_display_scope': {
                            'board_id': board_id, 'widget_id': widget_id, 'dataset_id': dataset,
                            'cross_filters': filters, 'related_filters': [],
                        },
                    },
                }
                completed = wait(viewer_replica, viewer.post('/api/agent/prompts', json=prompt))
                value = completed['result']['value']
                assert value['status'] == 'ready'
                assert value['prompts'] == ['Explain the active filters for Restricted widget.']
                assert len(requests) == 1 and requests[0]['facts']['source_rows'] == 1
                assert 'private-filter-value' not in json.dumps(requests[0])
                poll_path = '/api/jobs/' + completed['id']
                assert owner.get(poll_path).status_code == 404

                # Hold the sole batch executor in one provider call. The next job
                # is accepted while access is intact and cannot reach the provider.
                block_provider.set()
                running = viewer.post('/api/agent/prompts', json=prompt)
                assert running.status_code == 202, running.text
                assert provider_entered.wait(15)
                queued = viewer.post('/api/agent/prompts', json=prompt)
                assert queued.status_code == 202, queued.text
                assert queued.json()['status'] == 'queued'
                revoked = owner.request('DELETE', access_path, json={'subject': 'viewer'})
                assert revoked.status_code == 200, revoked.text
                rejected = viewer_replica.get(poll_path)
                assert rejected.status_code == 404
                assert value['prompts'][0] not in rejected.text
                assert viewer_replica.get(f'/api/datasets/{dataset}').status_code == 200
                provider_release.set()

                for response in (running, queued):
                    path = '/api/jobs/' + response.json()['id']
                    deadline = time.monotonic() + 15
                    while True:
                        current = viewer_replica.get(path)
                        assert current.status_code == 200, current.text
                        job = current.json()
                        if job['status'] in {'failed', 'succeeded', 'cancelled'}:
                            break
                        assert time.monotonic() < deadline, job
                        time.sleep(.1)
                    assert job['status'] == 'failed' and job['result'] is None, job
                assert len(requests) == 2
        finally:
            provider_release.set()
            provider.shutdown()
            thread.join(timeout=2)
