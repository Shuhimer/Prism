"""Check installation archives without deleting source tests or guide illustrations."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tarfile

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('source_archive',ROOT/'scripts/update_source_archive.py')
archive=importlib.util.module_from_spec(spec);spec.loader.exec_module(archive)


def test_archive_rules_follow_current_public_guides():
    assert (ROOT/'.gitattributes').read_text()==archive.content(archive.tracked())


def test_public_guides_link_their_language_editions():
    pages = [ROOT/'README.md', ROOT/'docs/README.md']
    for folder in (ROOT/'docs/product', ROOT/'docs/install'):
        pages.extend(path for path in folder.rglob('*.md') if not path.name.endswith('.ko.md'))
    for english in pages:
        korean = english.with_suffix('.ko.md')
        assert korean.is_file(), english
        assert f']({korean.name})' in english.read_text(), english
        assert f']({english.name})' in korean.read_text(), korean


def test_public_guide_assets_exclude_generated_metadata(tmp_path,monkeypatch):
    monkeypatch.setattr(archive,'ROOT',tmp_path)
    (tmp_path/'README.md').write_text('![Guide](docs/images/screen.png) [Receipt](docs/images/capture.json)')
    paths={'README.md','docs/images/screen.png','docs/images/capture.json'}
    assert archive.guide_assets(paths)=={'docs/images/screen.png'}


def test_tracked_capture_files_are_used_guide_illustrations():
    paths=archive.tracked();assets=archive.guide_assets(paths)
    assert not any(path.startswith(('docs/validation/evidence/','docs/validation/benchmarks/','docs/validation/reviews/')) for path in paths)
    assert not any(path.startswith('docs/validation/') and Path(path).suffix in {'.json','.txt','.log','.csv','.html','.png','.zip'} for path in paths)
    assert {path for path in paths if path.startswith('docs/images/')}<=assets
    for document in archive.public_markdown(paths):
        for raw in archive.LINK.findall((ROOT/document).read_text()):
            path=archive.local_target(document,raw)
            if path and path.startswith('docs/images/'):
                assert path in assets and (ROOT/path).is_file(), (document,path)


def test_installation_archive_keeps_runtime_and_guide_assets():
    process=subprocess.Popen(['git','archive','--worktree-attributes','--format=tar',os.environ.get('PRISM_ARCHIVE_TREE','HEAD')],cwd=ROOT,stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=process.stdout,mode='r|') as tar:
            files={entry.name for entry in tar if entry.isfile()}
        assert process.wait(timeout=30)==0
    finally:
        process.stdout.close()
        if process.poll() is None:process.kill();process.wait()
    assert {'Dockerfile','frontend/package-lock.json','frontend/src/main.tsx','frontend/src/WorkspaceApp.tsx','backend/requirements-runtime.lock','backend/app/main.py','deploy/python-preparation/Dockerfile','docs/install/README.md','docs/product/user-guide.md'}<=files
    assert {
        'README.ko.md', 'docs/install/README.ko.md', 'docs/product/user-guide.ko.md',
        'docs/product/examples/sales-demo-en.csv', 'docs/product/examples/sales-demo.csv', 'scripts/install.sh', 'scripts/run-local.sh',
        'scripts/cluster_install_config.py', 'tools/backup_restore.py',
        'tools/production_preflight.py', 'tools/python_isolation_smoke.py',
    } <= files
    assert {path for path in files if path.startswith('tools/')} == {
        'tools/backup_restore.py', 'tools/production_preflight.py', 'tools/python_isolation_smoke.py', 'tools/scheduled_recovery.py',
    }
    assert not any(path.endswith('-qa.py') for path in files)
    assert not any(path.startswith(('.github/','backend/tests/','frontend/tests/','backend/benchmarks/','docs/research/')) for path in files)
    assert not any(path.startswith('docs/validation/') and Path(path).suffix.lower() not in {'.png','.jpg','.jpeg','.svg','.webp'} for path in files)
    assets=archive.guide_assets(archive.tracked())
    assert assets<=files
    assert {path for path in files if path.startswith(('docs/images/','docs/validation/'))}<=assets
    for document in archive.public_markdown(archive.tracked()):
        for raw in archive.LINK.findall((ROOT/document).read_text()):
            path=archive.local_target(document,raw)
            if path and path.startswith(archive.EXCLUDED) and (ROOT/path).is_file():
                assert path in files, (document,path)
