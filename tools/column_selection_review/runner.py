import argparse
from contextlib import nullcontext
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from chart_analysis_review.runtime import ROOT,Review
from .fixtures import seed
from .cases import checks,taxonomy_checks,additional_checks


def main():
    parser=argparse.ArgumentParser(description='Real column selection and diagnostic/dashboard acceptance, without API mocks.')
    parser.add_argument('--additional-only',action='store_true',help='Run expansion navigation and vertical-flow checks on the real API.')
    parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist')
    parser.add_argument('--url',help='Optional disposable local API/UI URL; otherwise starts an isolated API.')
    parser.add_argument('--output',type=Path,default=Path('/tmp/prism-column-selection-review'))
    args=parser.parse_args();expect.set_options(timeout=30000)
    review=Review(0,args.dist.resolve(),args.output.resolve())
    review.report['viewport']={'width':1600,'height':1100}
    try:
        with (nullcontext(args.url) if args.url else review.server()) as url,review.client(url) as client:
            review.profile(client);identifier,columns=seed(review,client)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
                page=browser.new_page(viewport=review.report['viewport'])
                page.on('pageerror',lambda error:review.report['page_errors'].append(str(error)))
                try:
                    if args.additional_only:
                        page.goto(url+'/?view=work')
                        expect(page.locator('.hierarchical-navigation')).to_be_visible()
                    else:checks(review,page,url,client,identifier,columns)
                    taxonomy_checks(review,page,client)
                    additional_checks(review,page,client)
                except BaseException:
                    review.capture(page,'failure.png');raise
                finally:browser.close()
        assert not review.report['page_errors'],review.report['page_errors']
    except BaseException as error:
        review.finish(error);raise
    review.finish();print(f'Column selection acceptance: {len(review.report["checks"])} checks passed; {review.output}')
