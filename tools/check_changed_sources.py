"""Check changed sources without reformatting legacy code or generated catalogs."""

import argparse
import os
import subprocess
from pathlib import Path


def paths(base, status):
    raw = subprocess.check_output(
        [
            "git",
            "diff",
            "--no-renames",
            f"--diff-filter={status}",
            "--name-only",
            "-z",
            base,
        ]
    )
    return sorted(
        name
        for entry in raw.split(b"\0")
        if entry
        and (name := os.fsdecode(entry))
        and name.startswith(("backend/", "tools/", "scripts/", "frontend/"))
        and "generated" not in Path(name).parts
        and ".generated." not in name
        and Path(name).is_file()
        and not Path(name).is_symlink()
    )


def check(command, files):
    for start in range(0, len(files), 50):
        subprocess.run([*command, *files[start : start + 50]], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    base = parser.parse_args().base
    # Extend the baseline one reviewed directory at a time.
    backend = ["backend/app/features/jobs", "backend/app/bootstrap"]
    frontend = ["frontend/src/lib", "frontend/src/features/modeling"]
    check(["ruff", "format", "--check"], backend)
    check(["ruff", "check", "--select", "F,E9"], backend)
    check(["prettier", "--check"], frontend)
    check(["biome", "lint", "--only=correctness", "--only=suspicious"], frontend)
    added = paths(base, "A")
    changed = paths(base, "M")
    ui = (".ts", ".tsx", ".mjs", ".jsx", ".js")
    check(
        ["ruff", "check", "--select", "F821,F822,F823,E9"],
        [path for path in added + changed if path.endswith(".py")],
    )
    check(
        [
            "biome",
            "lint",
            "--only=correctness/noUnreachable",
            "--only=correctness/noInvalidUseBeforeDeclaration",
            "--only=suspicious/noDuplicateJsxProps",
        ],
        [path for path in added + changed if path.endswith(ui)],
    )
    check(["prettier", "--check"], [path for path in added if path.endswith(ui)])
    check(
        ["prettier", "--debug-check"], [path for path in changed if path.endswith(ui)]
    )


if __name__ == "__main__":
    main()
