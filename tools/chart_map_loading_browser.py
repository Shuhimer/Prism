"""Verify geographic assets are loaded only for geographic charts in the built app."""
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

from chart_analysis_review.runtime import Review, chromium
from performance_review_browser import chart_handle


def check(review):
    with review.server() as url, review.client(url) as client, sync_playwright() as playwright:
        review.profile(client)
        dataset = review.upload(client, 'cities.csv', b'city,longitude,latitude\nSeoul,127,37\nParis,2,49\n')
        for board, kind, x in [('cities-bar', 'bar', 'city'), ('cities-map', 'geo', 'longitude')]:
            widgets = [{
                'id': f'w{i}', 'kind': 'chart', 'datasetId': dataset, 'placed': True,
                'layout': {'x': i * 520, 'y': 0, 'w': 500, 'h': 360, 'z': i + 1},
                'config': {'kind': kind, 'title': f'{kind} {i}', 'x': x, 'y': 'latitude'},
            } for i in range(2)]
            client.put(f'/api/dashboards/{board}', json={'name': board, 'widgets': widgets}).raise_for_status()
        browser, page = chromium(playwright, review)
        map_responses = []
        page.on('response', lambda response: map_responses.append(response)
                if '/assets/world-' in response.url else None)
        requests = []
        page.on('request', lambda req: requests.append(Path(urlparse(req.url).path).name))
        for board, kind in [('cities-bar', 'bar'), ('cities-map', 'geo')]:
            page.goto(f'{url}/?board={board}')
            for i in range(2):
                widget = page.locator(f'[data-widget-id="w{i}"] .chart-canvas')
                expect(widget).to_have_attribute('data-chart-ready', 'true', timeout=30000)
                assert chart_handle(widget)
                if kind == 'geo':
                    assert page.evaluate("window.__chart.getModel().getComponent('geo').coordinateSystem.regions.length > 100")
            maps = [path for path in requests if path.startswith('world-') and path.endswith('.json')]
            assert len(maps) == int(kind == 'geo'), maps
        assert len(map_responses) == 1
        headers = map_responses[0].all_headers()
        assert headers.get('content-encoding') == 'gzip' and 'application/json' in headers['content-type'], headers
        # Both widgets must recover when a single user retries a transient map failure.
        pattern = '**/world-*.json'
        page.route(pattern, lambda route: route.abort())
        page.reload()
        retry = page.get_by_role('button', name='Try again', exact=True)
        expect(retry).to_have_count(2)
        page.unroute(pattern)
        retry.first.click()
        expect(page.locator('.chart-canvas[data-chart-ready="true"]')).to_have_count(2, timeout=30000)
        assert not review.report['page_errors'], review.report['page_errors']
        browser.close()
        print('Two bars requested no world geometry; two maps shared one asset and both rendered country regions.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as output:
        review = Review(0, Path(__file__).resolve().parents[1] / 'frontend/dist', Path(output))
        try:
            check(review)
        finally:
            shutil.rmtree(review.work)
