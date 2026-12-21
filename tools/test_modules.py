"""Run a discoverable module suite without relying on the caller's directory."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def positive_seconds(value):
    seconds = int(value)
    if seconds <= 0:
        raise argparse.ArgumentTypeError('expected a positive number of seconds')
    return seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', choices=['backend', 'frontend'])
    parser.add_argument('module', nargs='?', default='all')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--ci-evidence-dir', type=Path, help='enable backend CI timeouts and write diagnostics')
    parser.add_argument('--test-timeout', type=positive_seconds, help='backend CI per-test deadline in seconds')
    parser.add_argument('--suite-timeout', type=positive_seconds, help='backend CI suite deadline in seconds')
    args, extra = parser.parse_known_args()
    if args.ci_evidence_dir and args.suite != 'backend':
        parser.error('--ci-evidence-dir is only available for backend tests')
    if (args.test_timeout or args.suite_timeout) and not args.ci_evidence_dir:
        parser.error('CI timeouts require --ci-evidence-dir')
    folder = ROOT / args.suite / 'tests'
    pattern = 'test_*.py' if args.suite == 'backend' else '*.test.mjs'
    modules = {p.name: p for p in folder.iterdir() if p.is_dir() and any(p.rglob(pattern))}
    if args.list:
        print('all ' + ' '.join(sorted(modules)))
        return 0
    if args.module != 'all' and args.module not in modules:
        parser.error('Unknown module. Available: all ' + ' '.join(sorted(modules)))
    if args.suite == 'backend':
        target = folder if args.module == 'all' else modules[args.module]
        command = [sys.executable, '-m', 'pytest', str(target)]
        if args.ci_evidence_dir:
            from backend_ci import run_backend_ci

            return run_backend_ci(
                command, extra, args.ci_evidence_dir, args.test_timeout or 120, args.suite_timeout or 1500
            )
        command.extend(extra)
    else:
        targets = modules.values() if args.module == 'all' else [modules[args.module]]
        files = sorted(str(p) for target in targets for p in target.rglob(pattern))
        command = ['node', '--test', *extra, *files]
    return subprocess.call(command, cwd=ROOT)


if __name__ == '__main__':
    raise SystemExit(main())
