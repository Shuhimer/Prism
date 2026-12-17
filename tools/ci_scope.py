"""Select PR checks from a NUL-delimited diff. Unknown paths require all checks."""

import sys
from pathlib import PurePosixPath


def scope(paths):
    code = full = not paths
    for name in paths:
        path = PurePosixPath(name)
        if path.suffix == ".md" or (
            name.startswith("docs/") and path.suffix in {".webp", ".png", ".jpg"}
        ):
            continue
        code = True
        if not name.startswith(("frontend/tests/", "backend/tests/unit/")):
            full = True
    return code, full


if __name__ == "__main__":
    files = sys.stdin.buffer.read().decode("utf-8", "surrogateescape").rstrip("\0")
    code, full = scope(files.split("\0") if files else [])
    print(f"code={str(code).lower()}")
    print(f"full={str(full).lower()}")
