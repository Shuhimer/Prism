"""Actual UI runner; no sixth perspective, round claims or implied additions quota."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from chart_analysis_review.runtime import ROOT,chromium
from .runtime import ReassessmentReview
from .cases import SELECTED_CASES


GROUPS=('charts','analyses','discovery','compact')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist')
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'docs/validation/evidence/chart-analysis-reassessment/ui')
    parser.add_argument('--part',choices=('full',*SELECTED_CASES),default='full')
    parser.add_argument('--theme',choices=('light','dark'),default='light')
    args=parser.parse_args()
    groups=GROUPS if args.part=='full' else (args.part,)
    pending=[group for group in groups if group not in SELECTED_CASES]
    if pending:parser.error('Root-selected behavior contracts are pending; no UI tests have run. Pending: '+', '.join(pending))
    if not (args.dist/'index.html').is_file():parser.error('Build frontend first or supply --dist containing index.html.')
    review=ReassessmentReview(args.dist.resolve(),args.output.resolve());review.theme=args.theme
    review.report.update(part=args.part,theme=args.theme)
    if args.manifest:
        manifest=json.loads(args.manifest.read_text())
        bundles=manifest.get('bundle_sha256',manifest.get('bundle_files_sha256'))
        if bundles!=review.report['bundle_sha256']:parser.error('Build manifest does not match selected immutable bundle.')
        if manifest.get('index_sha256') and manifest['index_sha256']!=review.report['bundle_sha256'].get('index.html'):
            parser.error('Build manifest index hash does not match selected build.')
        review.report['build_manifest']=manifest
    try:
        with review.server() as url,review.client(url) as client:
            review.profile(client)
            with sync_playwright() as playwright:
                browser,page=chromium(playwright,review)
                try:
                    for group in groups:SELECTED_CASES[group](review,page,url,client)
                except BaseException:
                    try:review.capture(page,'failure-state.png')
                    except Exception:pass
                    raise
                finally:browser.close()
        if not review.report['checks']:raise AssertionError('Selected part executed no checks.')
        if review.report['page_errors']:raise AssertionError(review.report['page_errors'])
    except BaseException as error:
        try:
            if 'page' in locals() and not page.is_closed():review.capture(page,'failure-state.png')
        except Exception:pass
        review.finish(error);raise
    review.finish()
    print(f'Reassessment UI: {len(review.report["checks"])} checks passed; artifacts: {review.output}')
