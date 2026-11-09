"""Reproduce selected-capability checks without implying additional cycles/rounds."""
import argparse
import json
import hashlib
import tempfile
from pathlib import Path
from chart_analysis_review.runtime import ROOT,Review,chromium,fingerprint
from playwright.sync_api import sync_playwright,TimeoutError as PlaywrightTimeout


class FollowupReview(Review):
    def __init__(self,dist,output):
        self.dist,self.output,self.baseline=dist,output,None
        self.work=Path(tempfile.mkdtemp(prefix='prism-followup-review-'))
        self.output.mkdir(parents=True,exist_ok=True)
        self.report={'review':'chart-analysis-followup','canonical_perspective':False,
            'real_api':True,'mocked_routes':False,'build':str(dist),'bundle_sha256':fingerprint(dist),
            'viewport':{'width':1440,'height':1050},'checks':[],'page_errors':[],'screenshots_sha256':{},
            'public_scope':'Local UI gates do not replace actual guest/cluster artifact-isolation tests; see independent owner/root receipts.'}


    def capture(self,page,name):
        toast=page.locator('.toast')
        if toast.is_visible():
            try:toast.locator('button').click(timeout=2000)
            except PlaywrightTimeout:
                if toast.is_visible():raise
        super().capture(page,name)

    def exports(self,page):
        super().exports(page)
        artifacts={}
        for suffix in ('png','svg'):
            data=(self.work/f'chart.{suffix}').read_bytes()
            artifacts[suffix]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        self.report.setdefault('actual_exports',[]).append({'after_capture':next(reversed(self.report['screenshots_sha256']),None),'artifacts':artifacts})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist')
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'docs/validation/evidence/chart-analysis-followup/ui')
    parser.add_argument('--part',choices=['full','charts','inference','classification','regression','compact','native','legacy'],default='full')
    parser.add_argument('--theme',choices=['light','dark'],default='light')
    args=parser.parse_args()
    if not (args.dist/'index.html').is_file():parser.error('Build frontend first or supply --dist with index.html.')
    review=FollowupReview(args.dist.resolve(),args.output.resolve());review.theme=args.theme
    review.report.update(part=args.part,theme=args.theme)
    if args.manifest:
        manifest=json.loads(args.manifest.read_text())
        bundles=manifest.get('bundle_sha256',manifest.get('bundle_files_sha256'))
        if bundles!=review.report['bundle_sha256']:parser.error('Manifest does not match selected immutable build.')
        if manifest.get('index_sha256') and manifest['index_sha256']!=review.report['bundle_sha256'].get('index.html'):parser.error('Manifest index hash does not match selected build.')
        review.report['build_manifest']=manifest
    try:
        from .charts import chart_checks
        from .inference import inference_checks
        from .diagnostics import diagnostic_checks,compact_checks,native_checks
        from .legacy import legacy_checks
        with review.server() as url,review.client(url) as client:
            review.profile(client)
            with sync_playwright() as playwright:
                browser,page=chromium(playwright,review)
                try:
                    if args.part in ('full','charts'):chart_checks(review,page,url,client)
                    if args.part in ('full','inference'):inference_checks(review,page,url,client)
                    if args.part in ('full','classification','regression'):
                        diagnostic_checks(review,page,url,client,args.part)
                    if args.part in ('full','compact'):compact_checks(review,page,url,client)
                    if args.part=='native':native_checks(review,page,url,client)
                    if args.part in ('full','legacy'):legacy_checks(review,page,url,client)
                finally:browser.close()
        if not review.report['checks']:raise AssertionError('Selected part executed no checks.')
        if review.report['page_errors']:raise AssertionError(review.report['page_errors'])
    except BaseException as error:
        review.finish(error);raise
    review.finish()
    print(f'Follow-up: {len(review.report["checks"])} checks passed; artifacts: {review.output}')
