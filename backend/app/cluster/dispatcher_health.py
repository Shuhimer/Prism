"""Local dispatcher progress probe; dependency availability is deliberately separate."""
import argparse
import os
import time
from pathlib import Path


def heartbeat_path():
    return Path(os.environ.get('DATA_VIZ_DATA_DIR', './data')) / '.dispatcher-heartbeat'


def beat():
    path = heartbeat_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(str(time.monotonic()))
    temporary.replace(path)


def clear():
    heartbeat_path().unlink(missing_ok=True)


def healthy(max_age=120):
    try:
        age = time.monotonic() - float(heartbeat_path().read_text())
        return 0 <= age <= max_age
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-age', type=float, default=120)
    args = parser.parse_args()
    return 0 if args.max_age > 0 and healthy(args.max_age) else 1


if __name__ == '__main__':
    raise SystemExit(main())
