import os
import importlib.util
import json
from pathlib import Path

import pytest


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ROOT = Path(__file__).resolve().parents[3]
load_regression = load_module('load_regression', ROOT / 'tools/load_regression.py')
release_load = load_module('release_load', ROOT / 'backend/tests/cluster/test_release_load.py')


def sample(seconds, job_id='sample-job'):
    return {
        'seconds': seconds,
        'success': True,
        'job_id': job_id,
        'error': None,
        'durations': {'grid': seconds / 2, 'charts': seconds / 4,
                      'dashboard_filter': seconds / 8, 'statistics': seconds / 16},
    }


def round_samples(seconds):
    return {users: [sample(seconds) for _ in range(users)] for users in (1, 4, 16)}


def test_summary_pools_samples_before_calculating_p95():
    first = round_samples(1)
    first[16][-1] = sample(200, job_id='outlier-job')
    report = release_load.summarize_mixed_load([first, round_samples(2)], 2)

    assert report['rounds_completed'] == report['rounds'] == 2
    assert report['queue_drained'] is True
    assert [wave['user_flows']['requests'] for wave in report['waves']] == [2, 8, 32]
    wave = report['waves'][-1]
    assert wave['user_flows']['p95_seconds'] == 2
    assert wave['user_flows']['max_seconds'] == 200
    assert wave['user_flows']['unique_jobs'] == 2
    assert wave['operation_sample_counts'] == dict.fromkeys(sample(1)['durations'], 32)
    assert wave['operation_p95_seconds'] == sample(2)['durations']
    assert 'outlier-job' not in json.dumps(report)


def test_mixed_load_entry_point_records_completed_rounds(monkeypatch, tmp_path):
    destination = tmp_path / 'output' / 'mixed.json'
    monkeypatch.setenv('PRISM_MIXED_LOAD_ROUNDS', '2')
    monkeypatch.setenv('PRISM_MIXED_LOAD_REPORT', str(destination))
    calls = []

    def run_round(cluster):
        calls.append(cluster)
        return round_samples(1)

    monkeypatch.setattr(release_load, 'run_mixed_load_round', run_round)
    harness = object()
    release_load.test_release_mixed_user_concurrency(harness)

    assert calls == [harness, harness]
    workload, metrics = load_regression.read_report(destination)
    assert workload == {'rounds': 2, 'workspaces': 3, 'rows_per_dataset': 120}
    assert metrics[16]['user_flow'] == 1


def test_mixed_load_entry_point_replaces_report_on_round_failure(monkeypatch, tmp_path):
    destination = tmp_path / 'mixed.json'
    destination.write_text('stale report', encoding='utf-8')
    monkeypatch.setenv('PRISM_MIXED_LOAD_ROUNDS', '2')
    monkeypatch.setenv('PRISM_MIXED_LOAD_REPORT', str(destination))
    completed = [round_samples(1)]

    def run_round(_):
        assert completed, 'private error details'
        return completed.pop()

    monkeypatch.setattr(release_load, 'run_mixed_load_round', run_round)
    with pytest.raises(AssertionError, match='private error details'):
        release_load.test_release_mixed_user_concurrency(object())

    contents = destination.read_text(encoding='utf-8')
    assert 'private error details' not in contents
    assert json.loads(contents)['rounds_completed'] == 1
    with pytest.raises(ValueError, match='did not complete every round'):
        load_regression.read_report(destination)


@pytest.fixture
def reports(tmp_path):
    baseline = tmp_path / 'baseline.json'
    candidate = tmp_path / 'candidate.json'
    report = release_load.summarize_mixed_load([round_samples(2)] * 3, 3)
    baseline.write_text(json.dumps(report), encoding='utf-8')
    return baseline, candidate, report


def test_passes_at_the_relative_and_absolute_limits(reports, capsys):
    baseline, candidate, _ = reports
    report = release_load.summarize_mixed_load([round_samples(2.4)] * 3, 3)
    candidate.write_text(json.dumps(report), encoding='utf-8')

    result = load_regression.main([str(baseline), str(candidate), '--max-regression-percent', '20',
                                   '--max-flow-p95-seconds', '2.4', '--max-operation-p95-seconds', '1.2'])

    assert result == 0
    comparison = json.loads(capsys.readouterr().out)
    assert comparison['passed'] is True
    assert len(comparison['measurements']) == 15
    assert comparison['measurements'][-1]['samples_per_report'] == 48


def test_reports_relative_and_absolute_regressions_by_wave(reports, capsys):
    baseline, candidate, report = reports
    wave = report['waves'][-1]
    wave['user_flows']['p95_seconds'] = 2.6
    wave['operation_p95_seconds']['statistics'] = 0.3
    wave['operation_p95_seconds']['grid'] = 1.1
    candidate.write_text(json.dumps(report), encoding='utf-8')

    result = load_regression.main([str(baseline), str(candidate), '--max-flow-p95-seconds', '2.5',
                                   '--max-operation-p95-seconds', '1.05'])

    assert result == 1
    comparison = json.loads(capsys.readouterr().out)
    assert comparison['passed'] is False
    failures = {(item['concurrent_users'], item['metric']): item['exceeded_thresholds']
                for item in comparison['measurements'] if item['exceeded_thresholds']}
    assert failures == {
        (16, 'user_flow'): ['max_regression_percent', 'max_flow_p95_seconds'],
        (16, 'statistics'): ['max_regression_percent'],
        (16, 'grid'): ['max_operation_p95_seconds'],
    }


@pytest.mark.parametrize('fault', ['incomplete', 'missing_wave', 'missing_operations', 'missing_samples',
                                  'failed_flow', 'nonfinite', 'different_rounds'])
def test_rejects_incomplete_or_incomparable_reports(reports, capsys, fault):
    baseline, candidate, report = reports
    wave = report['waves'][-1]
    if fault == 'incomplete':
        report = release_load.summarize_mixed_load([round_samples(2)] * 2, 3)
    elif fault == 'missing_wave':
        report['waves'].pop()
    elif fault == 'missing_operations':
        del wave['operation_p95_seconds']['grid']
    elif fault == 'missing_samples':
        wave['operation_sample_counts']['grid'] -= 1
    elif fault == 'failed_flow':
        wave['user_flows']['successes'] -= 1
    elif fault == 'nonfinite':
        wave['user_flows']['p95_seconds'] = float('nan')
    else:
        report = release_load.summarize_mixed_load([round_samples(2)] * 2, 2)
    candidate.write_text(json.dumps(report), encoding='utf-8')

    with pytest.raises(SystemExit) as exc:
        load_regression.main([str(baseline), str(candidate)])

    assert exc.value.code == 2
    assert 'error:' in capsys.readouterr().err


def test_budget_configuration(monkeypatch, capsys, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    policy = load_module("performance_policy", ROOT / "tools/performance_policy.py")
    for key in list(os.environ):
        if key.startswith("PRISM_"):
            monkeypatch.delenv(key)
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert policy.main() == 0
    assert "::warning::" in capsys.readouterr().out
    monkeypatch.setenv("PRISM_REQUIRE_PERFORMANCE_BUDGETS", "true")
    assert policy.main() == 1
    report = release_load.summarize_mixed_load([round_samples(1)], 1)
    report["private"] = "hidden detail"
    monkeypatch.setenv("PRISM_LOAD_BASELINE_JSON", json.dumps(report))
    assert policy.main() == 1
    monkeypatch.setenv("PRISM_RENDER_P95_MS", "3200")
    assert policy.main() == 0
    assert "hidden detail" not in capsys.readouterr().out + summary.read_text()
    for key, value in [
        ("PRISM_RENDER_P95_MS", "0"),
        ("PRISM_LOAD_REGRESSION_PERCENT", "nan"),
        ("PRISM_LOAD_OPERATION_P95_SECONDS", "-3"),
        ("PRISM_REQUIRE_PERFORMANCE_BUDGETS", "typo"),
        ("PRISM_LOAD_BASELINE_JSON", "{}"),
    ]:
        with pytest.raises(ValueError, match=key):
            policy.inspect({key: value})
