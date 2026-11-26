"""Real browser regression for on-demand suggested questions with a local mock model.

Build the frontend first; PRISM_REVIEW_STATIC_DIR selects an isolated build.
The disposable API and provider use temporary data and random local ports.
Set PRISM_PROMPT_CAPTURE_DIR to save guide screenshots to that directory.
"""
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
from playwright.sync_api import expect, sync_playwright
from browser_navigation import navigation_item

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'prompt-regression-model'


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        system = payload['messages'][0]['content']
        assert payload['model'] == MODEL
        if isinstance(system, str) and system.startswith('Write zero to three concise next user questions'):
            self.server.requests.append(payload)
            index = len(self.server.requests)
            if index == 2:
                self.server.blocked.set()
                self.server.release.wait(20)
            spec = json.loads(payload['messages'][1]['content'])
            candidate = spec['candidates'][0]
            topic = candidate['topic_options'][4 if spec['stage'] == 'dashboard_chart' else 0]
            if spec['target_label'] is not None:
                topic = candidate['target_forms'][0].replace('{topic}', topic).replace('{target}', spec['target_label'])
            form = candidate['request_forms'][1 if index == 2 else 0]
            if spec['language'] == 'ko' and ((spec['stage'] == 'analysis_result' and topic.endswith('결과')) or spec['stage'] == 'dashboard_chart'):
                form = candidate['request_forms'][1]
            text = form.replace('{topic}', topic)
            label = {'dataset_exploration': '주문금액', 'analysis_result': '주문건수', 'dashboard_chart': '서울 매출'}[spec['stage']]
            self.server.texts.append(text.replace('[TARGET]', label))
            message = {'content': json.dumps({'items': [{'id': candidate['id'], 'text': text}]})}
        else:
            message = {'content': 'Fixture response'}
        body = json.dumps({'choices': [{'message': message}]}).encode()
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


def capture(page, name):
    directory = os.environ.get('PRISM_PROMPT_CAPTURE_DIR')
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(directory) / name))


def browser_test(url, provider):
    with sync_playwright() as pw:
        path = os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium')
        browser = pw.chromium.launch(**({'executable_path': path} if path else {}), args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1440, 'height': 1000}, locale='en-US')
        errors = []
        prompt_responses = []
        def record_prompt(response):
            if '/api/agent/prompts' in response.url or '/api/jobs/' in response.url:
                try:
                    prompt_responses.append((response.status, response.text()))
                except Exception:
                    pass  # A deliberately aborted old request may have no body.
        page.on('response', record_prompt)
        page.on('pageerror', lambda error: errors.append(str(error)))
        profile = page.request.get(url + '/api/me').json()
        profile['preferences'].update(language='ko', auto_recommend=False)
        response = page.request.patch(url + '/api/me', data={k: profile[k] for k in ['display_name', 'preferences', 'revision']})
        assert response.ok, response.text()
        datasets = {}
        for name in ['주문 내역', '매출 내역']:
            response = page.request.post(url + '/api/datasets', multipart={'file': {'name': name + '.csv', 'mimeType': 'text/csv', 'buffer': ('주문금액,주문건수,지역\n' + ''.join(f'{12000+i*100},NaN,{"서울" if i%2 else "부산"}\n' for i in range(60))).encode()}})
            assert response.ok, response.text()
            datasets[name] = response.json()['id']
        dataset = datasets['주문 내역']
        response = page.request.post(url + f'/api/datasets/{dataset}/analysis?background=true', data={'method': 'qq', 'features': ['주문금액', '주문건수']})
        assert response.ok, response.text()
        job = response.json()
        for _ in range(300):
            job = page.request.get(url + '/api/jobs/' + job['id']).json()
            if job['status'] in ('succeeded', 'failed'):
                break
            time.sleep(.1)
        assert job['status'] == 'succeeded', job
        entries = job['result']['analysis']['column_results']
        assert [entry['status'] for entry in entries] == ['succeeded', 'failed'], entries
        widget = {'id':'filtered-chart','kind':'chart','datasetId':dataset,'config':{'kind':'bar','x':'지역','y':'주문금액','title':'서울 매출','aggregation':'sum','filter_column':'지역','filter_op':'eq','filter_value':'서울'},'placed':True,'layout':{'x':0,'y':0,'w':700,'h':500,'z':1}}
        response = page.request.put(url + '/api/dashboards/prompts-pilot', data={'name':'매출 대시보드','widgets':[widget]})
        assert response.ok, response.text()
        response = page.request.post(url + '/api/ai-models', data={'name': 'Prompt test model', 'model': MODEL, 'base_url': f'http://127.0.0.1:{provider.server_port}/v1', 'api_key': 'fixture-key', 'text_only': True})
        assert response.ok, response.text()
        page.goto(url + '/?view=work')
        page.locator('#library-data-tab').click()
        page.locator('.dataset-list button').filter(has_text='주문 내역').click()
        navigation_item(page, '데이터 탐색').click()
        page.get_by_role('tab', name='분포', exact=True).click()
        page.locator('.distribution-column-card').filter(has_text='주문금액').click()
        page.get_by_role('button', name='AI 에이전트', exact=True).click()
        panel = page.locator('.agent-panel')
        composer = panel.locator('#agent-message')
        expect(composer).to_be_visible()
        runs = []
        page.on('request', lambda req: runs.append(req.url) if req.method == 'POST' and '/api/agent/runs' in req.url else None)
        # Nothing is requested before the user explicitly opens suggestions.
        show = panel.get_by_role('button', name='다음 질문', exact=True)
        expect(show).to_be_visible(timeout=30000)
        page.wait_for_timeout(2000)
        assert not provider.requests, 'Suggestions were requested before explicit reveal'
        scope = panel.locator('.agent-scope')
        display = panel.locator('.agent-display-options')
        scope.locator('button').click()
        scope.locator('div').click()
        expect(scope.locator('button')).to_have_attribute('aria-expanded', 'true')
        display.locator('button').click()
        expect(scope.locator('button')).to_have_attribute('aria-expanded', 'false')
        expect(display.locator('button')).to_have_attribute('aria-expanded', 'true')
        composer.click()
        expect(display.locator('button')).to_have_attribute('aria-expanded', 'false')
        expect(composer).to_be_focused()
        composer.fill('매출 현황을 살펴보고 싶어요')
        composer.evaluate('(node) => { node.focus(); node.setSelectionRange(3, 3); }')
        show.click()
        expect(show).to_have_attribute('aria-expanded', 'true')
        for _ in range(300):
            if provider.texts:
                break
            page.wait_for_timeout(100)
        assert provider.texts, (panel.inner_text(), prompt_responses)
        prompt = provider.texts[0]
        assert '주문금액' not in json.dumps(provider.requests[0], ensure_ascii=False), provider.requests[0]
        assert '[TARGET]' in json.dumps(provider.requests[0], ensure_ascii=False)
        expect(panel.get_by_role('button', name=prompt, exact=True)).to_be_visible()
        capture(page, 'prism-next-question-guide.png')
        panel.get_by_role('button', name=prompt, exact=True).focus()
        page.keyboard.press('Escape')
        expect(show).to_have_attribute('aria-expanded', 'false')
        expect(show).to_be_focused()
        show.click()
        panel.get_by_role('button', name=prompt, exact=True).click()
        value = composer.input_value()
        assert '매출 ' in value and '현황을 살펴보고 싶어요' in value and prompt in value, value
        assert value.index('매출 ') < value.index(prompt) < value.index('현황을 살펴보고 싶어요'), value
        expect(composer).to_be_focused()
        expect(show).to_have_attribute('aria-expanded', 'false')
        assert not runs, runs
        # Hold a request for the second scope, then change back before it completes.
        page.locator('#library-data-tab').click()
        page.locator('.dataset-list button').filter(has_text='매출 내역').click()
        show.click()
        assert provider.blocked.wait(30), 'Expected a second suggestion request'
        page.locator('.dataset-list button').filter(has_text='주문 내역').click()
        provider.release.set()
        page.wait_for_timeout(2000)
        expect(panel.get_by_text(provider.texts[1], exact=True)).to_have_count(0)
        expect(composer).to_have_value(value)
        assert not runs, runs
        panel.get_by_role('button', name='에이전트 닫기', exact=True).click()
        navigation_item(page, '기술통계·분포').click()
        page.locator('summary[title="저장된 분석 실행"]').click()
        page.locator('select[aria-label="저장된 분석 실행"]').select_option(job['id'])
        expect(page.locator('.column-analysis-results')).to_be_visible(timeout=30000)
        result_column = page.get_by_role('tab', name='결과 컬럼', exact=True)
        if result_column.count():
            result_column.click()
        page.locator('.column-result-options').get_by_role('option', name='주문건수').click()
        page.get_by_role('button', name='AI 에이전트', exact=True).click()
        panel = page.locator('.agent-panel')
        show = panel.get_by_role('button', name='다음 질문', exact=True)
        show.click()
        for _ in range(300):
            if len(provider.requests) >= 3 and len(provider.texts) >= 3:
                break
            page.wait_for_timeout(100)
        assert len(provider.texts) >= 3, (panel.inner_text(), prompt_responses)
        expect(panel.get_by_role('button', name=provider.texts[2], exact=True)).to_be_visible(timeout=30000)
        analysis_spec = json.loads(provider.requests[2]['messages'][1]['content'])
        assert analysis_spec['stage'] == 'analysis_result' and analysis_spec['state'] == 'failed', analysis_spec
        assert '주문건수' not in json.dumps(provider.requests[2], ensure_ascii=False)
        results = [((json.loads(body).get('result') or {}).get('value') or {}) for status, body in prompt_responses if status == 200]
        analysis_responses = [item for item in results if isinstance(item, dict) and any(row.get('target', {}).get('job_id') == job['id'] for row in item.get('items', []))]
        assert analysis_responses, prompt_responses
        analysis_response = analysis_responses[-1]
        target = analysis_response['items'][0]['target']
        assert target['job_id'] == job['id'] and target['column_index'] == 1 and target['column'] == '주문건수', target
        capture(page, 'prism-next-question-analysis.png')
        panel.get_by_role('button', name='에이전트 닫기', exact=True).click()
        page.goto(url + '/?view=work&board=prompts-pilot')
        chart = page.locator('[data-widget-id="filtered-chart"]')
        expect(chart.locator('.chart-canvas')).to_be_visible(timeout=30000)
        chart.get_by_role('button', name='서울 매출 AI에게 질문', exact=True).click()
        panel = page.locator('.agent-panel')
        show = panel.get_by_role('button', name='다음 질문', exact=True)
        show.click()
        for _ in range(300):
            if len(provider.requests) >= 4 and len(provider.texts) >= 4:
                break
            page.wait_for_timeout(100)
        assert len(provider.texts) >= 4, (panel.inner_text(), prompt_responses)
        expect(panel.get_by_role('button', name=provider.texts[3], exact=True)).to_be_visible(timeout=30000)
        chart_spec = json.loads(provider.requests[3]['messages'][1]['content'])
        assert chart_spec['stage'] == 'dashboard_chart' and chart_spec['facts']['filtered'], chart_spec
        assert '서울 매출' not in json.dumps(provider.requests[3], ensure_ascii=False)
        results = [((json.loads(body).get('result') or {}).get('value') or {}) for status, body in prompt_responses if status == 200]
        chart_response = next(item for item in results if isinstance(item, dict) and any(row.get('action_id') == 'interpret_chart' for row in item.get('items', [])))
        target = chart_response['items'][0]['target']
        assert target['board_id'] == 'prompts-pilot' and target['widget_id'] == 'filtered-chart' and target.get('scope_key'), target
        capture(page, 'prism-next-question-chart.png')
        assert not runs, runs
        assert not errors, errors
        browser.close()
        print('PASS: explicit reveal, insertion/focus, no autosend, draft preservation, stale response suppression, analysis child and filtered saved chart scopes')


def main():
    static_dir = Path(os.environ.get('PRISM_REVIEW_STATIC_DIR', str(ROOT / 'frontend/dist'))).resolve()
    assert (static_dir / 'index.html').exists(), 'Build frontend first'
    with tempfile.TemporaryDirectory(prefix='prism-prompts-browser-') as directory:
        provider = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
        provider.requests = []
        provider.texts = []
        provider.blocked = threading.Event()
        provider.release = threading.Event()
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        env = {**os.environ, 'DATA_VIZ_MODE': 'local', 'DATA_VIZ_DATA_DIR': directory, 'PRISM_STATIC_DIR': str(static_dir), 'PRISM_AI_ALLOWED_HOSTS': '127.0.0.1', 'PRISM_AI_ENCRYPTION_KEY': Fernet.generate_key().decode(), 'POLARS_MAX_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1', 'NO_PROXY': '127.0.0.1,localhost', 'no_proxy': '127.0.0.1,localhost'}
        for name in ('PRISM_AI_API_KEY', 'PRISM_AI_BASE_URL', 'PRISM_AI_MODEL'):
            env.pop(name, None)
        with open(Path(directory) / 'api.log', 'w') as log:
            process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(ROOT / 'backend'), '--fd', str(listener.fileno())], env=env, pass_fds=(listener.fileno(),), stdout=log, stderr=log)
            listener.close()
            try:
                with httpx.Client(trust_env=False) as client:
                    for _ in range(200):
                        if process.poll() is not None:
                            raise RuntimeError('Disposable API exited')
                        try:
                            if client.get(url + '/api/ready').status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(.1)
                    else:
                        raise RuntimeError('Disposable API startup timed out')
                browser_test(url, provider)
            finally:
                provider.release.set()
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
