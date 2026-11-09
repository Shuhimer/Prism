"""Run a selected immutable production build against a disposable real API."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from chart_analysis_review.runtime import ROOT,Review
from .probes import INSTRUMENT
from .fixtures import seed
from .cases import dashboard,gpu,editing


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--optimized',action='store_true')
    parser.add_argument('--part',choices=['dashboard','gpu','editing','all'],default='all')
    args=parser.parse_args();expect.set_options(timeout=60000)
    review=Review(0,args.dist.resolve(),args.output.resolve());review.report.update(review='chart-dashboard-rendering',optimized=args.optimized,cpu_slowdown=4)
    try:
        with review.server() as url,review.client(url) as client:
            review.profile(client);seed(review,client)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
                page=browser.new_page(viewport=review.report['viewport'],accept_downloads=True)
                page.on('pageerror',lambda error:review.report['page_errors'].append(str(error)))
                page.add_init_script('('+INSTRUMENT+')()')
                page.add_init_script("localStorage.setItem('prism.chartRenderer.v1','webgl')")
                cdp=page.context.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
                try:
                    if args.part in ['dashboard','all']:
                        dashboard(review,page,url,client,args.optimized);print('Dashboard checks completed',flush=True)
                    if args.part=='editing':editing(review,page,url,client,args.optimized)
                    if args.part in ['gpu','all']:gpu(review,page,url,args.optimized)
                except BaseException:
                    review.capture(page,'failure.png');raise
                finally:browser.close()
        assert not review.report['page_errors'],review.report['page_errors']
    except BaseException as error:
        review.finish(error);raise
    review.finish();print(f'Rendering checks passed: {len(review.report["checks"])}; {review.output}')
