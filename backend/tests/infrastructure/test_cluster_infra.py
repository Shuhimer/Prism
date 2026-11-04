"""Disposable infrastructure cleanup preserves recovery state on daemon failures."""
import importlib.util
from pathlib import Path
import pytest

@pytest.fixture
def infra(tmp_path):
    path=Path(__file__).resolve().parents[3]/'tools/cluster_infra.py'
    spec=importlib.util.spec_from_file_location('disposable_infra_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.STATE=tmp_path
    return module


def test_stale_up_is_not_a_false_success(infra):
    (infra.STATE/'env.json').write_text('{}')
    infra.docker=lambda *_:'true\nfalse\ntrue'
    with pytest.raises(RuntimeError,match='stale'):infra.up()
    assert (infra.STATE/'env.json').exists()


def test_failed_cleanup_preserves_retry_configuration(infra):
    (infra.STATE/'env.json').write_text('{}')
    def unavailable(*_):raise RuntimeError('daemon unavailable')
    infra.docker=unavailable
    with pytest.raises(RuntimeError,match='preserved'):infra.down()
    assert (infra.STATE/'env.json').exists()


def test_completed_cleanup_removes_only_owned_temporary_files(infra):
    for name in ['env.json','s3.json','image.env','image-public.pem','operator-notes.txt']:
        (infra.STATE/name).write_text('synthetic fixture')
    def missing(*_):raise RuntimeError('No such container: disposable fixture')
    infra.docker=missing
    infra.down()
    assert sorted(p.name for p in infra.STATE.iterdir())==['operator-notes.txt']
