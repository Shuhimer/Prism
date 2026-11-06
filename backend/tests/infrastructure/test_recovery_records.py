import importlib.util
import json
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('recovery_tool',Path(__file__).resolve().parents[3]/'tools/backup_restore.py')
tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)


def snapshot(tmp_path):
    root=tmp_path/'snapshot';root.mkdir()
    dump=root/'database.dump';dump.write_bytes(b'dump')
    manifest={'version':1,'database':{'file':'database.dump','size':4,'sha256':tool.digest(dump)},'objects':[]}
    (root/'manifest.json').write_text(json.dumps(manifest))
    return root


def test_success_failure_records_preserve_last_success_without_secrets(tmp_path,monkeypatch):
    root=snapshot(tmp_path);records=tmp_path/'records'
    passed=tool.run_operation('verify',root,record_directory=records)
    assert passed['status']=='passed' and passed['phases'][0]['elapsed_seconds']>=0
    def fail(*args,**kwargs):raise RuntimeError('postgresql://user:SECRET@private-db/bucket-private')
    monkeypatch.setattr(tool,'verify',fail)
    failed=tool.run_operation('verify',root,record_directory=records)
    assert failed['status']=='failed'
    assert json.loads((records/'last-success-verify.json').read_text())['id']==passed['id']
    assert json.loads((records/'last-failure-verify.json').read_text())['id']==failed['id']
    assert json.loads((records/'latest-verify.json').read_text())['id']==failed['id']
    serialized=json.dumps(failed)
    assert all(value not in serialized for value in ('SECRET','private-db','bucket-private','postgresql://'))
    assert (records.stat().st_mode&0o777)==0o700
    assert ((records/(passed['id']+'.json')).stat().st_mode&0o777)==0o600


def test_failed_artifact_phase_and_quiescence_gate_are_recorded(tmp_path):
    root=snapshot(tmp_path)
    (root/'database.dump').write_bytes(b'tampered')
    failed=tool.run_operation('verify',root)
    assert failed['status']=='failed' and failed['phases'][0]['status']=='failed'
    backup=tool.run_operation('backup',tmp_path/'new-snapshot')
    assert backup['status']=='failed' and not (tmp_path/'new-snapshot').exists()
    with pytest.raises(ValueError,match='outside'):
        tool.run_operation('verify',root,record_directory=root/'records')


def test_normalization_only_ignores_transport_descriptor_changes():
    before={'key':'workspaces/a/data/item','etag':'old','version':'old-v','size':4,'other':'same'}
    after={**before,'etag':'new','version':'new-v','sha256':'copied'}
    assert tool.normalized(before)==tool.normalized(after)
    assert tool.normalized(json.dumps(before))==tool.normalized(json.dumps(after))
    assert tool.normalized({**after,'other':'changed'})!=tool.normalized(before)
    assert tool.normalized({'revision':1})!=tool.normalized({'revision':2})


def test_key_validation_does_not_return_decrypted_values(monkeypatch):
    from cryptography.fernet import Fernet
    key=Fernet.generate_key();cipher=Fernet(key)
    secret='PRIVATE_TOKEN_NEVER_REPORT'
    class Connection:
        def execute(self,*args):return [{'credential':cipher.encrypt(secret.encode()).decode()}]
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY',key.decode())
    checks=tool.key_checks(Connection(),{'prism_ai_models'})
    assert checks[0]['status']=='passed' and checks[0]['checked']==1
    assert secret not in json.dumps(checks) and key.decode() not in json.dumps(checks)
    monkeypatch.delenv('PRISM_AI_ENCRYPTION_KEY')
    assert tool.key_checks(Connection(),{'prism_ai_models'})[0]['status']=='blocked'
    monkeypatch.setenv('PRISM_AI_ENCRYPTION_KEY',Fernet.generate_key().decode())
    assert tool.key_checks(Connection(),{'prism_ai_models'})[0]['status']=='failed'


def test_record_retention_preserves_summary_and_unrelated_files(tmp_path):
    root=snapshot(tmp_path);records=tmp_path/'records';records.mkdir()
    unrelated=records/('f'*32+'.json');unrelated.write_text('{"owner":"another tool"}')
    first=tool.run_operation('verify',root,record_directory=records,record_limit=1)
    second=tool.run_operation('verify',root,record_directory=records,record_limit=1)
    assert not (records/(first['id']+'.json')).exists()
    assert (records/(second['id']+'.json')).exists() and unrelated.exists()
    assert json.loads((records/'last-success-verify.json').read_text())['id']==second['id']


def test_interruption_is_not_recorded_as_running_or_success(tmp_path,monkeypatch):
    root=snapshot(tmp_path)
    def interrupt(*args):raise KeyboardInterrupt()
    monkeypatch.setattr(tool,'verify',interrupt)
    record=tool.run_operation('verify',root)
    assert record['status']=='cancelled'
    assert json.loads((tmp_path/'.prism-recovery-records/last-failure-verify.json').read_text())['status']=='cancelled'
