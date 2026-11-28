"""Exercise real dataset table viewport reuse and stale-view suppression."""
import argparse
from pathlib import Path
from chart_analysis_review.runtime import Review, chromium
from browser_navigation import navigation_item
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--dist', type=Path, default=Path('frontend/dist'))
parser.add_argument('--output', type=Path, default=Path('/tmp/prism-table-cache-review'))
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
review = Review(0, args.dist.resolve(), args.output.resolve())

with review.server() as url, review.client(url) as api, sync_playwright() as pw:
    profile = api.get('/api/me').json()
    profile['preferences'].update(language='ko', theme='light', auto_recommend=False, navigation_position='top')
    api.patch('/api/me', json={key: profile[key] for key in ('display_name', 'preferences', 'revision')}).raise_for_status()
    raw = 'id,group,value\n' + ''.join(f'{index},g{index % 20},{index * 1.2}\n' for index in range(40_000))
    uploaded = api.post('/api/datasets', files={'file': ('table-cache.csv', raw.encode())}, timeout=120)
    uploaded.raise_for_status()
    browser, page = chromium(pw, review)
    queries = []
    page.on('request', lambda request: queries.append(request) if request.method == 'POST' and request.url.endswith('/query') else None)
    page.goto(url + '/?view=work')
    navigation_item(page, '데이터 탐색').click()
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text='table-cache.csv').click()
    table = page.locator('.dataset-viewport .table-scroll')
    expect(table).to_be_visible(timeout=30_000)

    def wait_queries(count):
        import time
        deadline = time.monotonic() + 30
        while len(queries) < count and time.monotonic() < deadline:
            page.wait_for_timeout(25)
        assert len(queries) >= count, f'Expected {count} queries; saw {len(queries)}'
    wait_queries(1)
    table.evaluate('(node) => { node.scrollTop = 1800; node.dispatchEvent(new Event("scroll")); }')
    wait_queries(2)
    table.evaluate('(node) => { node.scrollTop = 0; node.dispatchEvent(new Event("scroll")); }')
    page.wait_for_timeout(350)
    table.evaluate('(node) => { node.scrollTop = 1800; node.dispatchEvent(new Event("scroll")); }')
    page.wait_for_timeout(350)
    assert len(queries) == 2, f'Revisited viewports made extra requests: {len(queries)}'

    held = []
    def hold_query(route):
        held.append(route)
    page.route('**/api/datasets/*/query', hold_query)
    table.evaluate('(node) => { node.scrollTop = 0; node.dispatchEvent(new Event("scroll")); }')
    # Scrolling back to the top hits the cache. A changed sort key must miss it.
    page.wait_for_timeout(150)
    page.locator('.table-sort-header').first.click()
    import time
    deadline = time.monotonic() + 10
    while not held and time.monotonic() < deadline: page.wait_for_timeout(25)
    assert len(held) == 1, f'Expected a fresh query for the changed sort; held {len(held)}'
    first_cell = table.locator('td[data-cell-row="0"][data-cell-column="0"]')
    expect(first_cell).to_have_text('…')
    response = held[0].fetch()
    held[0].fulfill(response=response)
    expect(first_cell).not_to_have_text('…', timeout=30_000)
    assert len(queries) == 3
    assert not review.report['page_errors'], review.report['page_errors']
    review.check('Repeated viewport navigation reused same-version pages; changed sort fetched fresh data and showed no stale cells')
    browser.close()
    print('PASS: 2 table queries for 4 viewport visits; sort change fetched a fresh page and hid prior rows while pending')
