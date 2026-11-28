"""Measure cold workspace entry and the profile requests issued by one UI upload."""
import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from chart_analysis_review.runtime import Review, chromium


def measure(dist, samples, verify):
    with TemporaryDirectory(prefix='prism-workspace-load-') as directory:
        review = Review(0, dist, Path(directory))
        with review.server() as url, review.client(url) as client, sync_playwright() as pw:
            browser, initial_page = chromium(pw, review)
            initial_page.close()
            timings = []
            for _ in range(samples):
                context = browser.new_context(viewport=review.report['viewport'])
                page = context.new_page()
                page.on('pageerror', lambda error: review.report['page_errors'].append(str(error)))
                cdp = context.new_cdp_session(page)
                cdp.send('Network.enable')
                cdp.send('Network.emulateNetworkConditions', {
                    'offline': False, 'latency': 40, 'downloadThroughput': 1250000,
                    'uploadThroughput': 1250000,
                })
                # The timing ends on an actionable workspace, independently of Playwright's polling interval.
                page.add_init_script("""new MutationObserver((_, observer) => {
                    if (document.querySelector('input[type=file][accept^=".csv"]:enabled')) {
                        performance.mark('prism-upload-ready'); observer.disconnect();
                    }
                }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled']});""")
                page.goto(url + '/?view=work', wait_until='domcontentloaded')
                page.wait_for_function("performance.getEntriesByName('prism-upload-ready').length")
                timings.append(round(page.evaluate("performance.getEntriesByName('prism-upload-ready')[0].startTime")))
                resources = page.evaluate("""performance.getEntriesByType('resource').filter(r =>
                    /\\/assets\\/.*\\.(css|js)$/.test(r.name)).map(r => ({
                    name:new URL(r.name).pathname, decoded:r.decodedBodySize, transferred:r.encodedBodySize
                }))""")
                if _ < samples - 1:
                    context.close()
            gets = []
            page.on('request', lambda request: gets.append(urlsplit(request.url).path) if request.method == 'GET' else None)
            page.locator('input[type=file][accept^=".csv"]').first.set_input_files({
                'name':'workspace-load.csv','mimeType':'text/csv','buffer':b'x,y\n1,2\n2,4\n',
            })
            expect(page.locator('.dataset-list button').filter(has_text='workspace-load.csv')).to_be_visible(timeout=45000)
            identifier = client.get('/api/datasets').json()[0]['id']
            page.wait_for_load_state('networkidle')
            reads = gets.count('/api/datasets/' + identifier)
            if verify:
                assert reads == 1, gets
                assert not any('/Dashboard-' in asset['name'] or '/ChartView-' in asset['name'] for asset in resources), resources
                assert sum(a['transferred'] for a in resources) < sum(a['decoded'] for a in resources), resources
            assert not review.report['page_errors'], review.report['page_errors']
            browser.close()
    return dict(cold_ready_ms=timings, median_ms=median(timings),
                encoded_bytes=sum(a['transferred'] for a in resources),
                decoded_bytes=sum(a['decoded'] for a in resources), upload_profile_GETs=reads, assets=resources)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dist', type=Path)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.samples < 1:
        parser.error('--samples must be positive')
    print(json.dumps(measure(args.dist.resolve(), args.samples, args.verify), indent=2))
