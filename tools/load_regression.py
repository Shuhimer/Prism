"""Compare two PRISM_MIXED_LOAD_REPORT files from the same workload and environment."""

import argparse
import json
import math
from pathlib import Path


USERS = (1, 4, 16)
OPERATIONS = ('grid', 'charts', 'dashboard_filter', 'statistics')


def positive_int(value):
    return type(value) is int and value > 0


def nonnegative_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def read_report(path):
    return parse_report(json.loads(path.read_text(encoding='utf-8')))


def parse_report(report):
    version = report.get('schema_version') if isinstance(report, dict) else None
    if not positive_int(version) or version != 1:
        raise ValueError('expected a version 1 mixed load report')

    workload = {key: report.get(key) for key in ('rounds', 'workspaces', 'rows_per_dataset')}
    if not all(positive_int(value) for value in workload.values()):
        raise ValueError('expected positive round, workspace and row counts')
    rounds = workload['rounds']
    completed = report.get('rounds_completed')
    health_checks = ('queue_drained', 'cancelled_lease_released', 'worker_supervisors_running')
    if not positive_int(completed) or completed != rounds:
        raise ValueError('load run did not complete every round')
    if any(report.get(check) is not True for check in health_checks):
        raise ValueError('load run did not verify every health check')

    waves = report.get('waves')
    if not isinstance(waves, list):
        raise ValueError('missing concurrency waves')
    metrics = {}
    for wave in waves:
        users = wave.get('concurrent_users') if isinstance(wave, dict) else None
        if not positive_int(users) or users not in USERS or users in metrics:
            raise ValueError(f'expected one wave for each of {USERS} concurrent users')
        expected_samples = users * rounds
        flows = wave.get('user_flows')
        if not isinstance(flows, dict) or any(
            not positive_int(flows.get(key)) or flows[key] != expected_samples
            for key in ('requests', 'successes')
        ):
            raise ValueError(f'{users} users: expected {expected_samples} successful user flows')

        counts = wave.get('operation_sample_counts')
        p95 = wave.get('operation_p95_seconds')
        for operations in (counts, p95):
            if not isinstance(operations, dict) or operations.keys() != set(OPERATIONS):
                raise ValueError(f'{users} users: missing or unrecognized operations')
        if any(not positive_int(count) or count != expected_samples for count in counts.values()):
            raise ValueError(f'{users} users: expected {expected_samples} samples per operation')

        timings = {'user_flow': flows.get('p95_seconds'), **p95}
        if not all(nonnegative_number(value) for value in timings.values()):
            raise ValueError(f'{users} users: p95 timings must be finite nonnegative seconds')
        metrics[users] = timings

    if metrics.keys() != set(USERS):
        raise ValueError(f'expected one wave for each of {USERS} concurrent users')
    return workload, metrics


def threshold(value):
    try:
        value = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError('expected a finite nonnegative number') from None
    if not nonnegative_number(value):
        raise argparse.ArgumentTypeError('expected a finite nonnegative number')
    return value


def compare_reports(baseline_report, candidate_report, *, max_regression_percent,
                    max_flow_p95_seconds, max_operation_p95_seconds):
    (baseline_workload, baseline), (candidate_workload, candidate) = baseline_report, candidate_report
    if baseline_workload != candidate_workload:
        raise ValueError('baseline and candidate must use the same number of rounds, workspaces and rows')

    limits = {
        'max_regression_percent': max_regression_percent,
        'max_flow_p95_seconds': max_flow_p95_seconds,
        'max_operation_p95_seconds': max_operation_p95_seconds,
    }
    if not nonnegative_number(max_regression_percent) or any(
        limit is not None and not nonnegative_number(limit) for limit in limits.values()
    ):
        raise ValueError('invalid regression thresholds')

    measurements = []
    relative_factor = 1 + max_regression_percent / 100
    for users in USERS:
        for name in ('user_flow', *OPERATIONS):
            before = baseline[users][name]
            after = candidate[users][name]
            limit_name = 'max_flow_p95_seconds' if name == 'user_flow' else 'max_operation_p95_seconds'
            absolute_limit = limits[limit_name]
            exceeded = []
            if after > before * relative_factor:
                exceeded.append('max_regression_percent')
            if absolute_limit is not None and after > absolute_limit:
                exceeded.append(limit_name)
            measurements.append({
                'concurrent_users': users,
                'metric': name,
                'samples_per_report': users * baseline_workload['rounds'],
                'baseline_p95_seconds': before,
                'candidate_p95_seconds': after,
                'exceeded_thresholds': exceeded,
            })

    return {
        'passed': all(not item['exceeded_thresholds'] for item in measurements),
        'workload': baseline_workload,
        'thresholds': limits,
        'measurements': measurements,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--max-regression-percent', type=threshold, default=20,
                        help='Maximum increase in each p95 relative to the baseline (default: %(default)s)')
    parser.add_argument('--max-flow-p95-seconds', type=threshold,
                        help='Optional absolute p95 ceiling for end-to-end user flows at every concurrency')
    parser.add_argument('--max-operation-p95-seconds', type=threshold,
                        help='Optional absolute p95 ceiling for every operation at every concurrency')
    args = parser.parse_args(argv)

    reports = []
    for role, path in (('baseline', args.baseline), ('candidate', args.candidate)):
        try:
            reports.append(read_report(path))
        except (OSError, ValueError, RecursionError) as exc:
            parser.error(f'{role} report: {exc}')
    try:
        decision = compare_reports(
            *reports,
            max_regression_percent=args.max_regression_percent,
            max_flow_p95_seconds=args.max_flow_p95_seconds,
            max_operation_p95_seconds=args.max_operation_p95_seconds,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(decision, indent=2, allow_nan=False))
    return int(not decision['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
