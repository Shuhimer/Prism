"""Check repository documentation links without making network requests."""
from pathlib import Path
import re
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def main():
    files = [*sorted(ROOT.glob('*.md')), ROOT / 'frontend/AI_AGENT.md', *sorted((ROOT / 'docs').rglob('*.md'))]
    errors = []
    for path in files:
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
            if '://' in target or target.startswith(('#', 'mailto:')):
                continue
            target = unquote(target.split('#', 1)[0])
            if target and not (path.parent / target).exists():
                errors.append(f'{path.relative_to(ROOT)}: missing {target}')
    for error in errors:
        print(error, file=sys.stderr)
    print(f'Checked local links in {len(files)} Markdown documents; {len(errors)} missing targets.')
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
