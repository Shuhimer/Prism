import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import pytest
from app import python_preparation, python_transfer

@pytest.fixture
def runner():
    path=Path(__file__).resolve().parents[3]/'deploy/python-preparation/runner.py'
    spec=importlib.util.spec_from_file_location('isolated_runner',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_exporter_rejects_symlink_fifo_and_oversized_file(runner,tmp_path):
    regular=tmp_path/'real';regular.write_bytes(b'x'*32)
    link=tmp_path/'link';link.symlink_to(regular)
    fifo=tmp_path/'fifo';os.mkfifo(fifo)
    destination=tmp_path/'published'
    for source in [regular,link,fifo]:
        with pytest.raises((OSError,ValueError)):
            runner.export_file(source,destination,16)
        assert not destination.exists() and not (tmp_path/'published.partial').exists()
    runner.export_file(regular,destination,32)
    assert destination.read_bytes()==b'x'*32


def test_copy_rechecks_bytes_even_if_source_grows(runner):
    output=io.BytesIO()
    with pytest.raises(ValueError):runner.copy_bounded(io.BytesIO(b'x'*65537),output,65536)
    assert len(output.getvalue())==65536


@pytest.mark.parametrize('payload,maximum,succeeds',[(b'valid',16,True),(b'x'*33,16,False)])
def test_docker_transfer_caps_bytes_before_host_write(tmp_path,monkeypatch,payload,maximum,succeeds):
    popen=subprocess.Popen
    monkeypatch.setattr(python_transfer.subprocess,'Popen',lambda command,**kwargs:popen([sys.executable,'-c',f'import sys;sys.stdout.buffer.write({payload!r})'],**kwargs))
    destination=tmp_path/'result.parquet'
    if succeeds:
        python_transfer.read_docker_file(['docker'],'container','result.parquet',destination,maximum)
        assert destination.read_bytes()==payload
    else:
        with pytest.raises(ValueError):python_transfer.read_docker_file(['docker'],'container','result.parquet',destination,maximum)
        assert not destination.exists()
    assert not (tmp_path/'result.parquet.partial').exists()


def test_docker_transfer_deadline_kills_silent_source(tmp_path,monkeypatch):
    popen=subprocess.Popen
    monkeypatch.setattr(python_transfer.subprocess,'Popen',lambda command,**kwargs:popen([sys.executable,'-c','import time;time.sleep(10)'],**kwargs))
    destination=tmp_path/'result.parquet'
    with pytest.raises(TimeoutError):python_transfer.read_docker_file(['docker'],'container','result.parquet',destination,16,timeout=.05)
    assert not destination.exists() and not (tmp_path/'result.parquet.partial').exists()


@pytest.mark.parametrize('status,expected',[(b'{"ok":true}',True),(b'[]',False),(b'null',False)])
def test_docker_user_container_has_no_writable_host_mount(tmp_path,monkeypatch,status,expected):
    monkeypatch.setenv('PRISM_PYTHON_PREP_BACKEND','docker')
    monkeypatch.setenv('PRISM_PYTHON_PREP_IMAGE','trusted/image')
    (tmp_path/'input').mkdir();(tmp_path/'output').mkdir()
    (tmp_path/'input/spec.json').write_text(json.dumps({'max_output_bytes':1048576}))
    commands=[]
    def invoke(command,**kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0,stdout='container')
    monkeypatch.setattr(python_preparation.subprocess,'run',invoke)
    def read(command,name,filename,destination,maximum):
        destination.write_bytes(status if filename=='status.json' else b'bounded-result')
    monkeypatch.setattr(python_transfer,'read_docker_file',read)
    assert python_preparation.docker_run(tmp_path,1) is expected
    launch=commands[0]
    mounts=[launch[i+1] for i,value in enumerate(launch) if value=='--mount']
    assert mounts==[f'type=bind,src={tmp_path}/input,dst=/input,readonly']
    assert '/output:rw,noexec,nosuid,nodev,size=2097152,nr_inodes=4096,uid=10001,gid=10001,mode=0700' in launch
    assert launch[-1]=='--hold'
    assert commands[-1][-3:-1]==['rm','--force']


def test_invalid_failure_status_shape_returns_validation_error(tmp_path,monkeypatch):
    import polars as pl
    from fastapi import HTTPException
    monkeypatch.setenv('PRISM_PYTHON_PREP_BACKEND','docker')
    monkeypatch.setenv('PRISM_PYTHON_PREP_IMAGE','trusted/image')
    monkeypatch.setenv('PRISM_PYTHON_PREP_ROOT',str(tmp_path))
    def failed(folder,seconds):
        (folder/'output/status.json').write_text('[]')
        return False
    monkeypatch.setattr(python_preparation,'docker_run',failed)
    with pytest.raises(HTTPException) as error:
        with python_preparation.python_frame(pl.DataFrame({'x':[1]}).lazy(),SimpleNamespace(code='result=df',timeout_seconds=1),True):
            pytest.fail('Invalid failure status must not publish')
    assert error.value.status_code==422
