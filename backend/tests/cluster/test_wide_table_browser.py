"""Browser viewport projection over a real wide table; opt-in with existing suite."""
import os
import sys
import subprocess
import time
from pathlib import Path
from uuid import uuid4
import pytest


def test_wide_dataset_virtual_grid_browser(cluster):
    if os.environ.get('PRISM_BROWSER_TESTS') != '1':
        pytest.skip('Optional Chromium wide grid checks')
    workspace = 'wide-browser-' + uuid4().hex
    names = [f'col_{index:04}' for index in range(1000)]
    csv = '\n'.join([','.join(names), *[','.join(str(row * 1000 + col) for col in range(1000)) for row in range(200)]]) + '\n'
    with cluster['client'](workspace) as client:
        submitted = client.post('/api/datasets', files={'file': ('wide-grid.csv', csv.encode())})
        assert submitted.status_code == 202, submitted.text
        job = submitted.json(); deadline = time.monotonic() + 180
        while job['status'] not in {'succeeded', 'failed', 'cancelled'}:
            assert time.monotonic() < deadline, 'Wide fixture import timed out'
            time.sleep(.2); job = client.get('/api/jobs/' + job['id']).json()
        assert job['status'] == 'succeeded', job
        dataset_id = job['result']['dataset_id']
        profile = client.get('/api/datasets/' + dataset_id).json()
        assert profile['rows'] == 200 and len(profile['columns']) == 1000
    result = subprocess.run([sys.executable, str(Path(__file__).with_name('browser_wide.py'))], env={**os.environ,
        'PRISM_TEST_TOKEN': cluster['token'](workspace), 'PRISM_TEST_WIDE_DATASET': dataset_id,
        'PRISM_TEST_ARTIFACTS': os.environ.get('PRISM_TEST_ARTIFACTS',str(cluster['directory']))}, capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)
