"""Theme UI checks use the existing disposable authenticated cluster."""
import os
import sys
import subprocess
from pathlib import Path
from uuid import uuid4
import pytest


def test_theme_browser(cluster):
    if os.environ.get('PRISM_BROWSER_TESTS')!='1': pytest.skip('Optional Chromium theme checks')
    artifacts=Path(os.environ.get('PRISM_TEST_ARTIFACTS',str(cluster['directory'])))
    artifacts.mkdir(parents=True,exist_ok=True)
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('browser_theme.py'))],env={**os.environ,
        'PRISM_TEST_TOKEN':cluster['token']('theme-'+uuid4().hex),'PRISM_TEST_ARTIFACTS':str(artifacts)},text=True,capture_output=True,timeout=180)
    assert result.returncode==0,result.stdout+result.stderr
    print(result.stdout)
