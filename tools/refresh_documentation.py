"""Rebuild shipped UI screenshots using disposable synthetic datasets; no external mail/model calls."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def run(*command):
    subprocess.run(command, cwd=ROOT, check=True)


def main():
    run('npm', '--prefix', 'frontend', 'run', 'build')
    run(sys.executable, 'tools/capture_user_guide.py')
    run(sys.executable, 'tools/improvement_acceptance.py', '--home-only')
    for src, dst in [('prism-home-light.png','31-home.png'),('prism-home-dark.png','31-home-dark.png'),('prism-home-report-light.png','32-home-report.png'),('prism-home-report-dark.png','32-home-report-dark.png')]:
        shutil.copyfile('/tmp/'+src, ROOT/'docs/images/guide'/dst)
    run(sys.executable, 'tools/charts_acceptance.py', '--output', 'docs/images/charts')
    run(sys.executable, 'tools/analytics_acceptance.py', '--output', 'docs/images/analytics')
    run(sys.executable, 'tools/analytics_acceptance.py', '--surface', '--navigation', '--output', 'docs/images/analytics')
    run(sys.executable, 'tools/improvement_acceptance.py', '--dataset-delete-only')
    shutil.copyfile('/tmp/dataset-disconnect.png', ROOT/'docs/images/guide/18-dataset-disconnect.png')
    shutil.copyfile('/tmp/dashboard-delete.png', ROOT/'docs/images/guide/20-dashboard-delete.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--agent-only')
    shutil.copyfile('/tmp/agent-composer.png', ROOT/'docs/images/guide/19-agent-workspace.png')
    shutil.copyfile('/tmp/agent-execution-progress.png', ROOT/'docs/images/guide/26-agent-execution.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--workbench-only')
    shutil.copyfile('/tmp/workbench-builder-light.png', ROOT/'docs/images/guide/29-builder-compact.png')
    shutil.copyfile('/tmp/workbench-builder-dark.png', ROOT/'docs/images/guide/29-builder-compact-dark.png')
    shutil.copyfile('/tmp/workbench-analysis-light.png', ROOT/'docs/images/guide/30-analysis-compact.png')
    shutil.copyfile('/tmp/workbench-analysis-dark.png', ROOT/'docs/images/guide/30-analysis-compact-dark.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--models-only')
    shutil.copyfile('/tmp/model-reasoning-effort.png', ROOT/'docs/images/guide/27-model-reasoning-effort.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--dashboard-ux-only')
    shutil.copyfile('/tmp/dashboard-toolbar-light.png', ROOT/'docs/images/guide/28-dashboard-toolbar.png')
    shutil.copyfile('/tmp/dashboard-toolbar-dark.png', ROOT/'docs/images/guide/28-dashboard-toolbar-dark.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--panels-only')
    shutil.copyfile('/tmp/agent-docked-mobile.png', ROOT/'docs/images/guide/21-agent-mobile-panels.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--context-only')
    shutil.copyfile('/tmp/context-menu-review.png', ROOT/'docs/images/guide/22-context-menu.png')
    shutil.copyfile('/tmp/dashboard-brush-review.png', ROOT/'docs/images/guide/23-dashboard-brush.png')
    run(sys.executable, 'tools/improvement_acceptance.py', '--preparation-ux-only')
    shutil.copyfile('/tmp/explorer-types.png', ROOT/'docs/images/guide/24-explorer-types.png')
    shutil.copyfile('/tmp/preparation-convenience.png', ROOT/'docs/images/guide/25-preparation-convenience.png')
    # A commit alone cannot identify a capture made before its changes are committed.
    sources = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', 'frontend/src', 'backend/app'], cwd=ROOT, text=True).splitlines()
    digest = hashlib.sha256()
    for name in sorted(sources):
        digest.update(name.encode() + b'\0' + (ROOT / name).read_bytes())
    images = []
    for path in sorted((ROOT / 'docs/images').rglob('*.png')):
        with Image.open(path) as picture:
            images.append({'path': str(path.relative_to(ROOT)), 'size': list(picture.size),
                           'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {'captured_at': datetime.now(timezone.utc).isoformat(),
                'base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'runtime_source_sha256': digest.hexdigest(),
                'source_paths': sources, 'images': images,
                'scope': 'Actual local API and browser; synthetic data; no external AI, DB or email verification.'}
    (ROOT / 'docs/images/capture.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    run(sys.executable, 'tools/check_docs.py')


if __name__ == '__main__':
    main()
