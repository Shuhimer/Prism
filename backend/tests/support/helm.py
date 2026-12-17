"""Render the cluster chart for contract tests."""
import os
from pathlib import Path
import shutil
import subprocess
import pytest


ROOT = Path(__file__).resolve().parents[3]


def render(*args):
    helm = os.environ.get('PRISM_HELM_BIN') or shutil.which('helm')
    if not helm:
        pytest.skip('Helm is required for chart render acceptance')
    yaml = pytest.importorskip('yaml')
    output = subprocess.check_output([helm, 'template', 'availability-test',
                                      str(ROOT / 'deploy/helm/prism'), *args],
                                     text=True, stderr=subprocess.STDOUT)
    return [item for item in yaml.safe_load_all(output) if item]
