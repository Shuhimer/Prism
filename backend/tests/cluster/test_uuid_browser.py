"""Missing native browser UUID regression. HTTP API omission is emulated explicitly."""
import os
import sys
import subprocess
import time
from pathlib import Path
from uuid import uuid4
import pytest


def test_uuid_fallback_browser(cluster):
    if os.environ.get('PRISM_BROWSER_TESTS') != '1':
        pytest.skip('Optional Chromium UUID fallback checks')
    workspace = 'uuid-browser-' + uuid4().hex
    with cluster['client'](workspace) as client:
        response = client.post('/api/demo')
        assert response.status_code == 202, response.text
        job = response.json(); deadline = time.monotonic() + 60
        while job['status'] not in {'succeeded', 'failed', 'cancelled'}:
            assert time.monotonic() < deadline
            time.sleep(.15); job = client.get('/api/jobs/' + job['id']).json()
        assert job['status'] == 'succeeded', job
    result = subprocess.run([sys.executable, str(Path(__file__).with_name('browser_uuid.py'))], env={**os.environ,
        'PRISM_TEST_TOKEN': cluster['token'](workspace)}, capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)
