from app.cluster import dispatcher_health as health


def test_progress_probe_expires_recovers_and_clears(monkeypatch, tmp_path):
    monkeypatch.setenv('DATA_VIZ_DATA_DIR', str(tmp_path / 'dispatcher'))
    now = [100.0]
    monkeypatch.setattr(health.time, 'monotonic', lambda: now[0])
    assert not health.healthy()
    health.beat()
    assert health.healthy()
    now[0] = 221
    assert not health.healthy(120)
    health.beat()
    assert health.healthy(120)
    health.clear()
    assert not health.healthy()


def test_invalid_or_future_heartbeat_does_not_pass(monkeypatch, tmp_path):
    monkeypatch.setenv('DATA_VIZ_DATA_DIR', str(tmp_path))
    monkeypatch.setattr(health.time, 'monotonic', lambda: 100)
    for value in ('invalid', 'nan', '200'):
        health.heartbeat_path().write_text(value)
        assert not health.healthy()
