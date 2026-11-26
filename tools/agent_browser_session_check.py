"""Verify browser close, reload and panel hide against a real local API and its scheduler.

Run after building the frontend. This check waits through the production lease interval.
"""
import json
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler

import httpx
from playwright.sync_api import expect, sync_playwright

import agent_questions_browser as harness


class StreamingModel(BaseHTTPRequestHandler):
    entered = threading.Event()
    disconnected = threading.Event()

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if not body.get('tools'):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"choices":[{"message":{"content":"OK"}}]}')
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        self.entered.set()
        try:
            while True:
                self.wfile.write(b'data: {"choices":[{"delta":{"content":"."}}]}\n\n')
                self.wfile.flush()
                time.sleep(.25)
        except (BrokenPipeError, ConnectionResetError):
            self.disconnected.set()


def check_session(url, provider, output, rows):
    with sync_playwright() as pw, httpx.Client(base_url=url, trust_env=False) as api:
        model = api.post('/api/ai-models', json={'name': 'Session test', 'model': 'stream',
            'base_url': f'http://127.0.0.1:{provider.server_port}/v1', 'text_only': True})
        model.raise_for_status()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--no-sandbox'])
        page = browser.new_page(locale='ko-KR')
        page.goto(url + '/?view=work')
        page.get_by_role('button', name='AI 에이전트', exact=True).click()
        composer = page.locator('.agent-panel #agent-message')
        composer.fill('워크스페이스 데이터를 검토해 줘')
        with page.expect_response(lambda r: r.url.endswith('/api/agent/runs') and r.request.method == 'POST') as start:
            composer.press('Enter')
        assert start.value.ok, start.value.text()
        session = start.value.request.post_data_json['browser_session']
        run_path = '/api/agent/runs/' + start.value.json()['id']
        assert StreamingModel.entered.wait(10)

        page.locator('.agent-panel').get_by_role('button', name='에이전트 닫기', exact=True).click()
        expect(page.locator('.agent-panel')).to_have_count(0)
        with page.expect_response(lambda r: r.url.partition('?')[0].endswith('/browser-heartbeat') and r.ok, timeout=65000) as renewed:
            page.reload()
        assert renewed.value.request.post_data_json['browser_session'] == session
        assert renewed.value.headers['x-prism-browser-runs'] == '1'
        assert api.get(run_path).json()['state'] == 'running'
        browser.close()

        # Opening a fresh browser with the same local account and observing history must
        # not renew the original tab. The server also stops the still-streaming HTTP call.
        reopened = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--no-sandbox'])
        other = reopened.new_page(locale='ko-KR')
        other.goto(url + '/?view=work')
        assert StreamingModel.disconnected.wait(135), 'Server kept consuming a model stream after the tab closed'
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            run = api.get(run_path).json()
            if run['state'] == 'cancelled':
                break
            time.sleep(.25)
        assert run['state'] == 'cancelled' and run['calls'] == 1, run['state']
        reopened.close()
        print('PASS reload and panel hide preserve work; fresh browser does not prevent owner-tab expiry')


if __name__ == '__main__':
    harness.Provider = StreamingModel
    harness.run_browser = check_session
    harness.main()
