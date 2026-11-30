"""Run the bundled chart benchmark against loopback HTTP with Playwright."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
import shutil
from pathlib import Path
import statistics
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def positive_integer(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('must be at least 1')
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--repeats', type=positive_integer, default=5)
    parser.add_argument('--points', type=positive_integer, nargs='+', default=[100, 5000])
    parser.add_argument('--modes', choices=['canvas', 'webgl', 'fast-canvas', 'auto'], nargs='+', default=['canvas', 'webgl'])
    args = parser.parse_args()
    if not (args.directory / 'index.html').is_file():
        parser.error('benchmark directory must contain index.html')
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(args.directory.resolve())))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                executable_path=os.environ.get("PRISM_CHROMIUM_PATH") or shutil.which("chromium") or shutil.which("google-chrome"),
            )
            try:
                page = browser.new_page(viewport={'width': 900, 'height': 500}, device_scale_factor=1)
                page.goto(f'http://127.0.0.1:{server.server_port}/')
                page.wait_for_function('typeof window.runTrial === "function"')
                cases = []
                for count in args.points:
                    for mode in args.modes:
                        results = [page.evaluate('([mode,count]) => window.runTrial(mode,count)', [mode, count]) for _ in range(args.repeats)]
                        samples = sorted(result['milliseconds'] for result in results)
                        cases.append({
                            'points': count, 'requested_renderer': mode,
                            'actual_renderers': sorted({result['renderer'] for result in results}),
                            'samples_ms': samples, 'median_ms': statistics.median(samples),
                            'p95_ms': samples[math.ceil(.95 * len(samples)) - 1],
                            'drivers': sorted({result['driver'] for result in results if result.get('driver')}),
                        })
                report = {
                    'scope': 'fresh DOM/chart/context; initialization + setOption + finished; no query/network time; process/shader cache may persist',
                    'browser': browser.version, 'viewport': [900, 500], 'device_pixel_ratio': 1,
                    'repeats': args.repeats, 'cases': cases,
                    'automatic_large_renderer': page.evaluate('window.runTrial("auto",5000)'),
                    'limitations': 'Empirical sample only. Software WebGL is not physical GPU evidence. No production SLA claim.',
                }
                args.report.parent.mkdir(parents=True, exist_ok=True)
                args.report.write_text(json.dumps(report, indent=2) + '\n')
                print(f'Wrote {len(cases)} benchmark cases to {args.report}')
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == '__main__':
    main()
