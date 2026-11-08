"""CLI dispatch; each cycle supplies its own meaningful UI assertions."""
import argparse
from importlib import import_module
from pathlib import Path

from .runtime import ROOT, Review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cycle', type=int, required=True)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--baseline-dist', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--manifest', type=Path, help='Build-time source/bundle manifest, when supplied by the build')
    parser.add_argument('--part', choices=['full', 'charts', 'analysis', 'curves', 'compact', 'preflight', 'large', 'viewport', 'noise'], default='full')
    parser.add_argument('--theme', choices=['light', 'dark'], default='light')
    args = parser.parse_args()
    for build in (args.dist, args.baseline_dist):
        if build is not None and not (build / 'index.html').is_file():
            parser.error(f'Build index.html missing: {build}. Build frontend first or supply --dist.')
    output = args.output or ROOT / f'docs/validation/evidence/chart-analysis-expansion/c{args.cycle:02d}/ui'
    review = Review(args.cycle, args.dist.resolve(), output.resolve(),
                    args.baseline_dist.resolve() if args.baseline_dist else None)
    review.part = args.part
    review.theme = args.theme
    review.report['part'] = args.part
    review.report['theme'] = args.theme
    if args.manifest:
        import json
        manifest = json.loads(args.manifest.read_text())
        if manifest.get('bundle_sha256') != review.report['bundle_sha256']:
            parser.error('The supplied build manifest does not match the selected build.')
        review.report['build_manifest'] = manifest
    try:
        case = import_module(f'.cycle{args.cycle:02d}', __package__)
        if args.part not in getattr(case, 'SUPPORTED_PARTS', ('full', 'charts', 'analysis')):
            parser.error(f'Cycle {args.cycle} does not implement --part {args.part}')
        case.run(review)
        if review.report['page_errors']:
            raise AssertionError(review.report['page_errors'])
    except BaseException as error:
        review.finish(error)
        raise
    else:
        review.finish()
        print(f'C{args.cycle:02d}: {len(review.report["checks"])} checks passed; artifacts: {output}')
