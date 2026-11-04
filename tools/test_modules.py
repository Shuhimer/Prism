"""Run a discoverable module suite without relying on the caller's directory."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', choices=['backend', 'frontend'])
    parser.add_argument('module', nargs='?', default='all')
    parser.add_argument('--list', action='store_true')
    args, extra = parser.parse_known_args()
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
        command = [sys.executable, '-m', 'pytest', str(target), *extra]
    else:
        targets = modules.values() if args.module == 'all' else [modules[args.module]]
        files = sorted(str(p) for target in targets for p in target.rglob(pattern))
        command = ['node', '--test', *extra, *files]
    return subprocess.call(command, cwd=ROOT)


if __name__ == '__main__':
    raise SystemExit(main())
