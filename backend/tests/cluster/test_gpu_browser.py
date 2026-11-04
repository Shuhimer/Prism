"""Optional real cluster plus Chromium software-WebGL rendering contract."""
import os
import sys
import subprocess
import time
from pathlib import Path
from uuid import uuid4
import pytest


def test_gpu_scatter_browser(cluster):
    if os.environ.get('PRISM_BROWSER_TESTS') != '1': pytest.skip('Optional Chromium GPU checks')
    workspace = 'gpu-browser-' + uuid4().hex
    csv = 'x,y,size\n' + ''.join(f'{i},{(i*73)%1009},{i%50+1}\n' for i in range(5000))
    with cluster['client'](workspace) as client:
        response = client.post('/api/datasets', files={'file': ('scatter.csv', csv.encode())})
        assert response.status_code == 202, response.text
        job = response.json(); deadline = time.monotonic() + 120
        while job['status'] not in {'succeeded', 'failed', 'cancelled'}:
            assert time.monotonic() < deadline
            time.sleep(.2); job = client.get('/api/jobs/' + job['id']).json()
        assert job['status'] == 'succeeded', job
        response = client.post('/api/datasets', files={'file': ('small.csv', ('x,y,size\n' + ''.join(f'{i},{i%23},10\n' for i in range(100))).encode())})
        assert response.status_code == 202, response.text
        job = response.json()
        while job['status'] not in {'succeeded', 'failed', 'cancelled'}:
            assert time.monotonic() < deadline
            time.sleep(.2); job = client.get('/api/jobs/' + job['id']).json()
        assert job['status'] == 'succeeded', job
    artifacts = Path(os.environ.get('PRISM_TEST_ARTIFACTS',str(cluster['directory']))); artifacts.mkdir(parents=True,exist_ok=True)
    result = subprocess.run([sys.executable, str(Path(__file__).with_name('browser_gpu.py'))], env={**os.environ, 'PRISM_TEST_TOKEN': cluster['token'](workspace), 'PRISM_TEST_ARTIFACTS': str(artifacts)}, text=True, capture_output=True, timeout=180)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)
