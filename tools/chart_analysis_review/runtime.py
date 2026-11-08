"""Isolated app lifecycle, artifacts and actual image-download assertions."""
from contextlib import contextmanager
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

import httpx
from playwright.sync_api import expect
ROOT = Path(__file__).resolve().parents[2]


def fingerprint(folder):
    return {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob('*')) if path.is_file()}


class Review:
    def __init__(self, cycle, dist, output, baseline=None):
        self.cycle, self.dist, self.output, self.baseline = cycle, dist, output, baseline
        self.work = Path(tempfile.mkdtemp(prefix=f'prism-expansion-c{cycle:02d}-'))
        self.output.mkdir(parents=True, exist_ok=True)
        self.report = {'cycle': cycle, 'real_api': True, 'mocked_routes': False,
                       'build': str(dist), 'bundle_sha256': fingerprint(dist),
                       'viewport': {'width': 1440, 'height': 1050},
                       'checks': [], 'page_errors': [], 'screenshots_sha256': {}}

    @contextmanager
    def server(self, static=None):
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        log = (self.work / f'api-{listener.getsockname()[1]}.log').open('w')
        process = None
        try:
            environment = {**os.environ, 'DATA_VIZ_MODE': 'local',
                           'DATA_VIZ_DATA_DIR': str(self.work / 'data'),
                           'PRISM_STATIC_DIR': str(static or self.dist),
                           'POLARS_MAX_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1'}
            process = subprocess.Popen(
                [sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(ROOT / 'backend'),
                 '--fd', str(listener.fileno())], env=environment,
                pass_fds=(listener.fileno(),), stdout=log, stderr=log)
            listener.close()
            ready = False
            with httpx.Client(base_url=url, trust_env=False, timeout=2) as client:
                for _ in range(200):
                    if process.poll() is not None:
                        raise RuntimeError(f'Disposable API exited; log: {log.name}')
                    try:
                        if client.get('/api/ready').is_success:
                            ready = True
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(.1)
            if not ready:
                raise RuntimeError(f'Disposable API readiness failed; log: {log.name}')
            yield url
        finally:
            listener.close()
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
            log.close()

    def client(self, url):
        return httpx.Client(base_url=url, trust_env=False, timeout=60)

    def profile(self, client):
        profile = client.get('/api/me').json()
        profile['preferences'].update(language='en', theme=getattr(self, 'theme', 'light'), auto_recommend=False)
        client.patch('/api/me', json={key: profile[key] for key in
                                     ('display_name', 'preferences', 'revision')}).raise_for_status()

    def upload(self, client, name, content):
        response = client.post('/api/datasets', files={'file': (name, content)})
        response.raise_for_status()
        return response.json()['id']

    def capture(self, page, name):
        page.evaluate('document.activeElement?.blur()')
        page.evaluate('window.scrollTo(0,0)')
        path = self.output / name
        page.screenshot(path=str(path), full_page=True)
        self.report['actual_surface'] = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--surface').trim()")
        self.report['screenshots_sha256'][name] = hashlib.sha256(path.read_bytes()).hexdigest()

    def check(self, description):
        self.report['checks'].append(description)

    def exports(self, page):
        for label, suffix, signature in [('PNG image', '.png', b'\x89PNG\r\n\x1a\n'),
                                         ('SVG vector image', '.svg', b'<svg')]:
            page.get_by_role('button', name=re.compile(r'^(Export chart image|Send the map image\.)$')).click()
            with page.expect_download() as downloaded:
                page.get_by_role('menuitem', name=re.compile(r'^SVG (vector )?image$') if suffix == '.svg' else label).click()
            download = downloaded.value
            assert download.suggested_filename.endswith(suffix), download.suggested_filename
            assert download.failure() is None
            path = self.work / ('chart' + suffix)
            download.save_as(path)
            data = path.read_bytes()
            assert len(data) > 100 and signature in data[:1000], (suffix, len(data))
        self.check('Real PNG and SVG downloads have valid image signatures')

    def finish(self, error=None):
        self.report['passed'] = error is None and not self.report['page_errors']
        if error is not None:
            self.report['failure'] = str(error)
        (self.output / 'browser-report.json').write_text(json.dumps(self.report, indent=2))


def chromium(playwright, review):
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium'), args=['--no-sandbox'])
    page = browser.new_page(viewport=review.report['viewport'], accept_downloads=True)
    page.on('pageerror', lambda error: review.report['page_errors'].append(str(error)))
    return browser, page


def execute_analysis(page, client, receipt_selector=None):
    """Submit through the UI, wait for the actual worker and its rendered result."""
    button = page.get_by_role('button', name='Run analysis', exact=True)
    expect(button).to_be_enabled(timeout=30000)
    with page.expect_response(lambda response: '/analysis?background=true' in response.url) as submitted:
        button.click()
    response = submitted.value
    assert response.ok, response.text()
    identifier = response.json()['id']
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        assert job['status'] not in {'failed', 'cancelled'}, job
        if job['status'] == 'succeeded':
            expect(page.locator('.analysis-meta')).to_be_visible(timeout=30000)
            if receipt_selector:
                expect(page.locator(receipt_selector)).to_be_visible(timeout=30000)
            return identifier, job['result']['analysis']
        time.sleep(.1)
    raise AssertionError('Analysis job did not complete within the browser acceptance budget')
