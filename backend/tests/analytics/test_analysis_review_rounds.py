"""Control-flow unit tests for the separate, resumable model review runner.

These tests patch round execution and use isolated temporary JSONL ledgers. They
verify accounting only; they provide no model-science or review-completion credit.
"""
import sys
from argparse import Namespace
from pathlib import Path

from app import storage

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / 'tools') not in sys.path:
    sys.path.insert(0, str(ROOT / 'tools'))
from analysis_model_review import runner


def _args(path, **changes):
    return Namespace(
        methods=['descriptive'], through_method=None, output=str(path), qualify=False,
        max_rounds=30, clean_rounds=3, **changes,
    )


def _fake_dependencies(monkeypatch, *, fingerprint='source-a', outcome=None):
    monkeypatch.setattr(runner, 'fingerprint', lambda: fingerprint)
    monkeypatch.setattr(runner, 'production_fingerprint', lambda: 'production-a')
    monkeypatch.setattr(runner, 'frame', lambda round_number: [None] * (180 + round_number))
    monkeypatch.setattr(storage, 'save', lambda name, data: {'id': 'temporary-fake-dataset'})
    monkeypatch.setattr(storage, 'DB_PATH', Path('/tmp/unused-review-test.sqlite'))
    calls = []

    def run_round(identifier, method, round_number, n, **kwargs):
        calls.append(round_number)
        if outcome is not None:
            return outcome(round_number)
        return {'method': method, 'round': round_number, 'fit_executed': True}

    monkeypatch.setattr(runner, 'run_round', run_round)
    return calls


def _seed_preparation(path):
    qualification = path.with_name(path.stem + '-qualification.jsonl')
    for profile in (1, 2, 3):
        runner.write(qualification, {
            'method': 'descriptive', 'profile_number': profile,
            'status': 'prep_test_resolution',
        })


def test_clean_streak_requires_three_contiguous_current_source_passes():
    source = 'current'
    rows = [
        {'method': 'descriptive', 'round': 1, 'status': 'passed', 'source_fingerprint': source},
        {'method': 'descriptive', 'round': 2, 'status': 'failed', 'source_fingerprint': source},
        {'method': 'descriptive', 'round': 3, 'status': 'passed', 'source_fingerprint': source},
        {'method': 'descriptive', 'round': 4, 'status': 'passed', 'source_fingerprint': 'old'},
        {'method': 'descriptive', 'round': 5, 'status': 'passed', 'source_fingerprint': source},
    ]

    assert runner.clean_streak(rows[:1], 'descriptive', source, 'production') == 1
    assert runner.clean_streak(rows[:2], 'descriptive', source, 'production') == 0
    assert runner.clean_streak(rows[:4], 'descriptive', source, 'production') == 0
    assert runner.clean_streak(rows, 'descriptive', source, 'production') == 1
    rows.extend([
        {'method': 'descriptive', 'round': 6, 'status': 'passed', 'source_fingerprint': source},
        {'method': 'descriptive', 'round': 7, 'status': 'passed', 'source_fingerprint': source},
    ])
    assert runner.clean_streak(rows, 'descriptive', source, 'production') == 3


def test_failed_round_consumes_id_and_three_new_source_passes_stop_reruns(tmp_path, monkeypatch):
    path = tmp_path / 'rounds.jsonl'
    _seed_preparation(path)
    monkeypatch.setattr(runner, 'fingerprint', lambda: 'source-old')
    monkeypatch.setattr(runner, 'production_fingerprint', lambda: 'production')
    monkeypatch.setattr(runner, 'frame', lambda round_number: [None] * 180)
    monkeypatch.setattr(storage, 'save', lambda name, data: {'id': 'temporary-fake-dataset'})
    monkeypatch.setattr(storage, 'DB_PATH', Path('/tmp/unused-review-test.sqlite'))
    failed_calls = []

    def failed_round(identifier, method, round_number, n, **kwargs):
        failed_calls.append(round_number)
        raise AssertionError('controlled failure')

    monkeypatch.setattr(runner, 'run_round', failed_round)
    assert runner.run(_args(path)) == 1
    first = runner.events(path)
    assert [(row['round'], row['status']) for row in first] == [(1, 'failed')]

    monkeypatch.setattr(runner, 'fingerprint', lambda: 'source-new')
    monkeypatch.setattr(runner, 'production_fingerprint', lambda: 'production')
    passed_calls = []

    def passed_round(identifier, method, round_number, n, **kwargs):
        passed_calls.append(round_number)
        return {'method': method, 'round': round_number, 'fit_executed': True}

    monkeypatch.setattr(runner, 'run_round', passed_round)
    assert runner.run(_args(path)) == 0
    rows = runner.events(path)
    assert [(row['round'], row['status']) for row in rows] == [
        (1, 'failed'), (2, 'passed'), (3, 'passed'), (4, 'passed'),
    ]
    assert rows[0]['source_fingerprint'] == 'source-old'
    assert all(row['source_fingerprint'] == 'source-new' for row in rows[1:])
    assert failed_calls == [1]
    assert passed_calls == [2, 3, 4]

    # A completed streak is stable: another invocation makes no fourth call.
    assert runner.run(_args(path)) == 0
    assert passed_calls == [2, 3, 4]


def test_max_rounds_of_thirty_stops_without_calling_a_thirty_first_round(tmp_path, monkeypatch):
    path = tmp_path / 'max-rounds.jsonl'
    _seed_preparation(path)
    for number in range(1, 31):
        runner.write(path, {
            'method': 'descriptive', 'round': number, 'status': 'passed',
            'source_fingerprint': f'old-{number}',
        })
    calls = _fake_dependencies(monkeypatch, fingerprint='current')

    assert runner.run(_args(path)) == 1
    assert calls == []
    assert max(row['round'] for row in runner.events(path)) == 30


def test_oracle_void_records_neither_create_clean_streak_nor_qualification(tmp_path):
    source = 'current'
    path = tmp_path / 'oracle.jsonl'
    qualification = tmp_path / 'qualification.jsonl'
    row = {
        'method': 'descriptive', 'round': 1, 'profile_number': 1,
        'status': 'harness_oracle_issue', 'source_fingerprint': source,
    }
    runner.write(path, row)
    for profile in (1, 2, 3):
        runner.write(qualification, {
            'method': 'descriptive', 'profile_number': profile,
            'status': 'harness_oracle_issue', 'source_fingerprint': source,
        })

    assert runner.clean_streak(runner.events(path), 'descriptive', source, 'production') == 0
    assert not runner.qualification_ready(qualification, ['descriptive'], source)


def test_midround_source_change_records_aborted_round_without_clean_credit(tmp_path, monkeypatch):
    path = tmp_path / 'aborted.jsonl'
    _seed_preparation(path)
    fingerprints = iter(['before', 'before', 'after'])
    monkeypatch.setattr(runner, 'fingerprint', lambda: next(fingerprints))
    monkeypatch.setattr(runner, 'production_fingerprint', lambda: 'production')
    monkeypatch.setattr(runner, 'frame', lambda round_number: [None] * 180)
    monkeypatch.setattr(storage, 'save', lambda name, data: {'id': 'temporary-fake-dataset'})
    monkeypatch.setattr(storage, 'DB_PATH', Path('/tmp/unused-review-test.sqlite'))
    calls = []

    def passed_round(identifier, method, round_number, n, **kwargs):
        calls.append(round_number)
        return {'method': method, 'round': round_number, 'fit_executed': True}

    monkeypatch.setattr(runner, 'run_round', passed_round)

    assert runner.run(_args(path)) == 1
    rows = runner.events(path)
    assert calls == [1]
    assert len(rows) == 1
    assert rows[0]['round'] == 1
    assert rows[0]['status'] == 'aborted_code_changed'
    assert rows[0]['source_fingerprint'] == 'before'
    assert runner.clean_streak(rows, 'descriptive', 'after', 'production') == 0
