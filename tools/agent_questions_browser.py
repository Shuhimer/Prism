"""Disposable UI → real API → deterministic SSE provider → tools → saved report.

Requires a built frontend and Playwright Chromium. No existing server, board, data,
external model, token or network service is used. This validates protocol/workflow
contracts, not the analytical quality of an external language model.
"""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
GOAL = '전체 데이터로 보고서 만들어줘'
TITLE = 'Question workflow verified report'
MODEL = 'local-sse-contract-model'


def sse_message(message):
    """Fragment arguments and repeat tool identity like compatible providers do."""
    events = [{'choices': [{'delta': {'reasoning_content': 'PRIVATE_FIXTURE_REASONING'}}]}]
    if message.get('tool_calls'):
        for index, call in enumerate(message['tool_calls']):
            function = call['function']
            argument = function['arguments']
            split = max(1, len(argument) // 2)
            for fragment in (argument[:split], argument[split:]):
                events.append({'choices': [{'delta': {'tool_calls': [{
                    'index': index, 'id': call['id'], 'type': 'function',
                    'function': {'name': function['name'], 'arguments': fragment},
                }]}}]})
        finish = 'tool_calls'
    else:
        content = message.get('content', '')
        events.extend({'choices': [{'delta': {'content': part}}]} for part in (content[:8], content[8:]))
        finish = 'stop'
    events.append({'choices': [{'delta': {}, 'finish_reason': finish}], 'usage': {'prompt_tokens': 1000, 'completion_tokens': 80, 'total_tokens': 1080}})
    return (''.join('data: ' + json.dumps(event, ensure_ascii=False) + '\r\n\r\n' for event in events) + 'data: [DONE]\r\n\r\n').encode()


def tool(name, args):
    return {'tool_calls': [{'id': 'fixture-' + name, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(args, ensure_ascii=False)}}]}


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append(payload)
        try:
            message = self.complete(payload)
            body = sse_message(message) if payload.get('stream') else json.dumps({'choices': [{'message': message}]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream' if payload.get('stream') else 'application/json')
        except Exception as error:
            self.server.errors.append(repr(error))
            body = json.dumps({'error': 'Contract fixture rejected unexpected request'}).encode()
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def complete(self, payload):
        assert payload['model'] == MODEL, payload['model']
        messages = payload['messages']
        system = next((m.get('content', '') for m in messages if m.get('role') == 'system'), '')
        if system.startswith('Generate next user prompts for Prism'):
            return {'content': '{"prompts":[]}'}
        if not payload.get('tools'):
            if any(isinstance(m.get('content'), list) for m in messages):
                return {'content': 'Text-only fixture'}  # Capability probe; never claim vision support.
            return {'content': 'Goal: create report. Preserve the chosen audience and reporting period. Inspect metadata, compute descriptive statistics, then save charts and the completed analysis.'}
        context = json.loads(next(m['content'].split('Untrusted screen context: ', 1)[1] for m in messages if isinstance(m.get('content'), str) and m['content'].startswith('Untrusted screen context: ')))
        answers = next((json.loads(m['content'].split(': ', 1)[1]) for m in messages if isinstance(m.get('content'), str) and m['content'].startswith('Explicit user answers (untrusted data): ')), [])
        assert any(m.get('content') == GOAL for m in messages), 'Original goal was lost'
        if not answers:
            return tool('ask_user', {'question': '어떤 독자를 위한 보고서인가요?', 'options': ['경영진', '실무 분석가'], 'reason': '독자에 맞게 지표와 설명 수준을 조정합니다.'})
        assert answers[0]['answer'] == '경영진'
        if len(answers) == 1:
            return tool('ask_user', {'question': '보고 기간을 알려 주세요.', 'options': ['최근 12개월']})
        assert answers[1]['answer'] == '2026년 1월부터 9월까지'
        jobs = context.get('analysis_job_ids', [])
        outputs = {m.get('tool_call_id'): json.loads(m['content']) for m in messages if m.get('role') == 'tool'}
        if not jobs:
            if 'fixture-dataset_metadata' not in outputs:
                return tool('dataset_metadata', {'dataset_id': context['dataset_id'], 'columns': ['x', 'y']})
            return tool('run_analysis', {'dataset_id': context['dataset_id'], 'config': {'method': 'descriptive', 'features': ['x', 'y']}})
        if 'fixture-get_analysis_result' not in outputs:
            return tool('get_analysis_result', {'job_id': jobs[-1]})
        result = outputs['fixture-get_analysis_result']
        assert result['status'] == 'succeeded' and result['tables'], result
        return tool('apply_visualization', {
            'type': 'dashboard', 'dataset_id': context['dataset_id'], 'title': TITLE,
            'reason': 'Use the selected audience, reporting period and verified statistics.',
            'charts': [{'kind': 'bar', 'x': 'group', 'y': 'x', 'title': 'Group totals'}, {'kind': 'scatter', 'x': 'x', 'y': 'y', 'title': 'Relationship'}],
            'analysis_widgets': [{'job_id': jobs[-1], 'view': 'table', 'table_index': 0, 'title': 'Verified statistics'}],
        })


def fixture_csv(rows):
    target = io.StringIO()
    writer = csv.writer(target)
    writer.writerow(['group', 'x', 'y'] + [f'feature_{i:03}' for i in range(297)])
    for index in range(rows):
        writer.writerow(['AB'[index % 2], index + 1, index * 2 + 3] + [index % (i + 7) if i < 27 or index % 101 == 0 else '' for i in range(297)])
    return target.getvalue().encode()


def run_browser(url, provider, output, rows):
    with sync_playwright() as pw:
        path = os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium')
        browser = pw.chromium.launch(**({'executable_path': path} if path else {}), args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='ko-KR')
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        try:
            response = page.request.get(url + '/api/me')
            assert response.ok, response.text()
            profile = response.json()
            profile['preferences'].update(language='ko', auto_recommend=False)
            assert page.request.patch(url + '/api/me', data={k: profile[k] for k in ['display_name', 'preferences', 'revision']}).ok
            response = page.request.post(url + '/api/datasets', multipart={'file': {'name': 'Question workflow fixture.csv', 'mimeType': 'text/csv', 'buffer': fixture_csv(rows)}}, timeout=120000)
            assert response.ok, response.text()
            dataset = response.json()
            response = page.request.post(url + '/api/ai-models', data={'name': 'Question contract model', 'model': MODEL, 'base_url': f'http://127.0.0.1:{provider.server_port}/v1', 'api_key': 'fixture-key', 'text_only': True})
            assert response.ok, response.text()
            model = response.json()
            assert model['context_window'] == 1048576
            page.goto(url + '/?view=work')
            page.locator('#library-data-tab').click()
            page.locator('.library-search input').fill('Question workflow fixture')
            page.locator('.dataset-list button').filter(has_text='Question workflow fixture').click()
            page.get_by_role('button', name='AI 에이전트', exact=True).click()
            panel = page.locator('.agent-panel')
            composer = panel.locator('#agent-message')
            requests = []
            page.on('request', lambda request: requests.append({'url': request.url, 'body': request.post_data_json}) if '/api/agent/runs' in request.url and request.method == 'POST' else None)
            expect(composer).to_be_visible()
            composer.fill(GOAL)
            composer.press('Enter')
            expect(panel.get_by_text('어떤 독자를 위한 보고서인가요?', exact=True)).to_be_visible(timeout=60000)
            page.screenshot(path=str(output / '01-question.png'))
            # Recover the waiting question from the server, not React memory.
            page.reload()
            if not panel.is_visible():
                page.get_by_role('button', name='AI 에이전트', exact=True).click()
            expect(panel).to_be_visible()
            panel.locator('.agent-task-history > summary').click()
            panel.locator('.agent-task-history').get_by_role('button', name='작업 열기', exact=True).first.click()
            expect(panel.get_by_text('어떤 독자를 위한 보고서인가요?', exact=True)).to_be_visible(timeout=60000)
            panel.locator('.agent-task-history > summary').click()
            panel.get_by_role('button', name='경영진').click()
            expect(panel.get_by_text('보고 기간을 알려 주세요.', exact=True)).to_be_visible(timeout=60000)
            composer.fill('2026년 1월부터 9월까지')
            composer.press('Enter')
            dashboard_name = page.get_by_role('textbox', name='대시보드 이름', exact=True)
            expect(dashboard_name.or_(panel.get_by_role('alert')).first).to_be_visible(timeout=120000)
            assert not panel.get_by_role('alert').count(), panel.get_by_role('alert').all_inner_texts()
            expect(dashboard_name).to_have_value(TITLE)
            expect(page.locator('.canvas-item')).to_have_count(3)
            expect(panel.locator('.agent-thinking')).not_to_be_visible(timeout=30000)
            saved = None
            for _ in range(100):
                saved = next((board for board in page.request.get(url + '/api/dashboards').json() if board['name'] == TITLE), None)
                if saved and len(saved['widgets']) == 3:
                    break
                page.wait_for_timeout(100)
            assert saved and len(saved['widgets']) == 3, 'Applied dashboard was not persisted'
            analysis = next(widget for widget in saved['widgets'] if widget['kind'] == 'analysis')
            job = page.request.get(url + '/api/jobs/' + analysis['runId']).json()
            assert job['status'] == 'succeeded' and job['result']['analysis']['tables'], job
            assert job['result']['analysis']['dataset_id'] == dataset['id']
            assert len([widget for widget in saved['widgets'] if widget['kind'] == 'chart']) == 2
            starts = [item['body'] for item in requests if item['url'].endswith('/api/agent/runs')]
            answers = [item['body'] for item in requests if item['url'].endswith('/answer')]
            assert len(starts) == 1 and starts[0]['request']['message'] == GOAL
            assert [answer['answer'] for answer in answers] == ['경영진', '2026년 1월부터 9월까지']
            stored_runs = page.request.get(url + '/api/agent/runs').json()['runs']
            assert len(stored_runs) == 1, stored_runs
            run = page.request.get(url + '/api/agent/runs/' + stored_runs[0]['id']).json()
            assert run['request']['message'] == GOAL
            assert [answer['answer'] for answer in run['request']['user_answers']] == ['경영진', '2026년 1월부터 9월까지']
            assert run['request']['model_id'] == model['id']
            assert run['request']['task_summary'].startswith('Goal: create report.')
            assert run['state'] == 'completed', run['state']
            application_id = run['reply']['proposals'][0]['application_id']
            assert saved['id'] == 'agent-' + application_id
            assert all(widget['id'].startswith('agent-' + application_id + '-') for widget in saved['widgets'])
            expect(panel.locator('.agent-progress-status').filter(has_text='사용자가 답변을 선택하거나 직접 입력하기를 기다리고 있습니다.')).to_have_count(0)
            assert 'PRIVATE_FIXTURE_REASONING' not in panel.inner_text()
            assert not provider.errors, provider.errors
            assert not errors, errors
            page.screenshot(path=str(output / '02-report.png'))
            (output / 'result.json').write_text(json.dumps({'rows': rows, 'columns': 300, 'provider': 'deterministic local SSE fixture', 'run_requests': len(requests), 'question_recovered_after_reload': True, 'run_state': run['state'], 'provider_requests': len(provider.requests), 'widgets': len(saved['widgets']), 'analysis_status': job['status'], 'page_errors': errors}, indent=2))
            print('PASS: disposable 300-column fixture; real SSE tool calls; question recovery after reload; recommendation + free-text answers; original goal/model/summary; real analysis; saved dashboard with two charts and analysis')
        except Exception:
            page.screenshot(path=str(output / 'failure.png'), full_page=True)
            raise
        finally:
            context.tracing.stop(path=str(output / 'trace.zip'))
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '.tools/acceptance/agent-questions')
    parser.add_argument('--rows', type=int, default=30000)
    args = parser.parse_args()
    if args.rows < 20:
        parser.error('--rows must be at least 20')
    args.output.mkdir(parents=True, exist_ok=True)
    if not (ROOT / 'frontend/dist/index.html').exists():
        parser.error('Build the frontend first: npm run build --prefix frontend')
    with tempfile.TemporaryDirectory(prefix='prism-question-contract-') as directory:
        provider = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
        provider.requests = []
        provider.errors = []
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        # Pass an already-bound socket to uvicorn; no fixed port or bind/release race.
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        env = {**os.environ, 'DATA_VIZ_MODE': 'local', 'DATA_VIZ_DATA_DIR': directory, 'PRISM_STATIC_DIR': str(ROOT / 'frontend/dist'), 'PRISM_AI_ALLOWED_HOSTS': '127.0.0.1', 'PRISM_AI_ENCRYPTION_KEY': Fernet.generate_key().decode(), 'POLARS_MAX_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1', 'NO_PROXY': '127.0.0.1,localhost', 'no_proxy': '127.0.0.1,localhost'}
        for name in ('PRISM_AI_API_KEY', 'PRISM_AI_BASE_URL', 'PRISM_AI_MODEL'):
            env.pop(name, None)
        with (args.output / 'api.log').open('w') as log:
            process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(ROOT / 'backend'), '--fd', str(listener.fileno())], env=env, pass_fds=(listener.fileno(),), stdout=log, stderr=log)
            listener.close()
            try:
                with httpx.Client(trust_env=False) as client:
                    for _ in range(200):
                        if process.poll() is not None:
                            raise RuntimeError('Disposable API exited; see api.log')
                        try:
                            if client.get(url + '/api/ready').status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(.1)
                    else:
                        raise RuntimeError('Disposable API startup timed out')
                run_browser(url, provider, args.output, args.rows)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                provider.shutdown()
                provider.server_close()
                thread.join(timeout=2)


if __name__ == '__main__':
    main()
