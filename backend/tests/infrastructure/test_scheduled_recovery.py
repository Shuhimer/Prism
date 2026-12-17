from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import signal
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools import scheduled_recovery as scheduled


def permit(path, action='backup', identifier='a' * 32, **changes):
    now = datetime.now(timezone.utc)
    value = {'id': identifier, 'action': action, 'starts_at': (now - timedelta(seconds=30)).isoformat(),
             'expires_at': (now + timedelta(minutes=30)).isoformat(),
             'writers_paused': True, 'jobs_drained': True, 'uploads_paused': True, 'gc_paused': True,
             'fresh_isolated_target': True, 'traffic_blocked': True}
    path.write_text(json.dumps({**value, **changes}))


@pytest.mark.parametrize('changes', [
    {'gc_paused': False}, {'uploads_paused': 1}, {'jobs_drained': False}, {'writers_paused': False},
    {'expires_at': '2020-01-01T00:01:00+00:00'}, {'expires_at': '2999-01-01T00:01:00+00:00'},
    {'starts_at': '2999-01-01T00:01:00+00:00'},
])
def test_absent_or_invalid_window_cannot_start_backup(tmp_path, monkeypatch, changes):
    monkeypatch.setattr(scheduled.backup_restore, 'run_operation', lambda *args, **kwargs: pytest.fail('Backup ran'))
    window = tmp_path / 'window.json'
    assert scheduled.run(tmp_path, window, 'backup') == 'waiting_for_authorization'
    permit(window, **changes)
    assert scheduled.run(tmp_path, window, 'backup') == 'waiting_for_authorization'


def test_verified_archive_survives_failure_and_next_run_stays_blocked(tmp_path, monkeypatch):
    calls, suspensions = [], []
    monkeypatch.setattr(scheduled, 'suspend', lambda: suspensions.append(True))
    monkeypatch.setattr(scheduled.backup_restore, 'run_operation', lambda *args, **kwargs: calls.append((args, kwargs)) or {'status': 'passed'})
    monkeypatch.setattr(scheduled, 'verify_and_sync_archive', lambda directory: None)
    window = tmp_path / 'window.json'
    permit(window)
    assert scheduled.run(tmp_path, window, 'backup') == 'passed'
    assert calls[0][1]['quiesced'] is True
    assert scheduled.run(tmp_path, window, 'backup') == 'waiting_for_authorization'
    permit(window, identifier='b' * 32)

    def broken(directory):
        raise ValueError('Tampered copy')

    monkeypatch.setattr(scheduled, 'verify_and_sync_archive', broken)
    with pytest.raises(ValueError):
        scheduled.run(tmp_path, window, 'backup')
    assert (tmp_path / 'state' / 'last-verified').read_text().strip() == 'a' * 32
    assert scheduled.run(tmp_path, window, 'backup') == 'blocked_by_interlock'
    assert len(calls) == 2
    assert len(suspensions) == 2


def test_failed_rehearsal_leaves_target_quarantined(tmp_path, monkeypatch):
    state = tmp_path / 'state'
    state.mkdir()
    (state / 'last-verified').write_text('a' * 32)
    window = tmp_path / 'window.json'
    permit(window, 'rehearse', 'b' * 32)
    monkeypatch.setattr(scheduled, 'suspend', lambda: None)
    monkeypatch.setattr(scheduled.backup_restore, 'verify', lambda directory: {'source_bucket': 'source'})
    monkeypatch.setenv('PRISM_S3_BUCKET', 'isolated')

    def failed(action, directory, **kwargs):
        assert action == 'rehearse' and directory.name == 'a' * 32 and kwargs['confirm_empty_target']
        return {'status': 'failed'}

    monkeypatch.setattr(scheduled.backup_restore, 'run_operation', failed)
    assert scheduled.run(tmp_path, window, 'rehearse') == 'rehearsal_failed'
    assert json.loads((state / 'recovery-interlock').read_text())['target_must_remain_isolated']


def test_window_expiry_interrupts_operation():
    with pytest.raises(scheduled.WindowExpired), scheduled.stop_at_expiry(5):
        signal.raise_signal(signal.SIGALRM)
