"""Real 1000-column data, plus a clearly synthetic 100M-row scroll geometry case."""
import shutil
import math
import os
from pathlib import Path
from browser_support import navigation_item
from playwright.sync_api import sync_playwright, expect

expect.set_options(timeout=30000)
BASE = 'http://127.0.0.1:18080'
TOKEN = os.environ['PRISM_TEST_TOKEN']
DATASET = os.environ['PRISM_TEST_WIDE_DATASET']
TOTAL_COLUMNS = 1000
TOTAL_REAL_ROWS = 200
TOTAL_SYNTHETIC_ROWS = 100_000_001


def assert_bounded(page):
    scroller = page.locator('.dataset-viewport .virtual-table')
    dimensions = scroller.evaluate('(node) => ({width:node.clientWidth,height:node.clientHeight})')
    max_rows = math.ceil(dimensions['height'] / 32) + 11
    max_columns = math.ceil(dimensions['width'] / 160) + 5
    grid = scroller.get_by_role('grid')
    assert grid.locator('tbody tr').count() <= max_rows
    assert grid.locator('thead th').count() <= max_columns + 1
    assert grid.locator('tbody td').count() <= max_rows * max_columns
    assert grid.locator('tbody tr').count() < TOTAL_REAL_ROWS
    assert grid.locator('thead th').count() < TOTAL_COLUMNS


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'), headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(locale='ko-KR',viewport={'width': 1600, 'height': 1100})
    context.route(BASE + '/**', lambda route: route.continue_(headers={**route.request.headers, 'authorization': 'Bearer ' + TOKEN}))
    page = context.new_page(); page.set_default_timeout(45000)
    errors = []; queries = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: queries.append(request.post_data_json) if request.method == 'POST' and request.url.endswith('/api/datasets/' + DATASET + '/query') else None)
    page.goto(BASE+'/?view=work', wait_until='networkidle')
    navigation_item(page,'데이터 탐색').click()
    scroller = page.locator('.dataset-viewport .virtual-table')
    grid = scroller.get_by_role('grid')
    expect(grid).to_have_attribute('aria-rowcount', '201')
    expect(grid).to_have_attribute('aria-colcount', '1001')
    expect(grid.locator('tbody tr[aria-rowindex="2"] td[aria-colindex="2"]')).to_have_text('0')
    assert_bounded(page)
    scroller.evaluate('(node) => { node.scrollLeft = node.scrollWidth; node.scrollTop = node.scrollHeight; }')
    last_cell = grid.locator('tbody tr[aria-rowindex="201"] td[aria-colindex="1001"]')
    expect(last_cell).to_have_text('199,999')
    expect(grid.locator('thead th[aria-colindex="1001"]').get_by_role('button', name='col_0999 기준 정렬', exact=True)).to_contain_text('col_0999')
    assert_bounded(page)
    assert any(q['offset'] > 0 and 'col_0999' in q['columns'] for q in queries)
    # DatasetTable prefetches 20 rows beyond each side of the visible window; still far below the 200-row dataset.
    assert all(0 < q['limit'] <= 80 and 0 < len(q['columns']) <= 20 for q in queries), queries
    # Header and row index remain pinned after both axes scroll.
    bounds = scroller.bounding_box()
    header = grid.locator('thead').bounding_box()
    row_index = grid.locator('tbody tr').first.locator('[role="rowheader"]').bounding_box()
    assert bounds and header and row_index
    assert abs(header['y'] - bounds['y']) < 3, (bounds, header)
    assert abs(row_index['x'] - bounds['x']) < 3, (bounds, row_index)
    page.screenshot(path=str(Path(os.environ['PRISM_TEST_ARTIFACTS']) / 'prism-wide-table.png'), full_page=True)

    # Geometry-only test: replace metadata/query responses. No 100M-row file or
    # server capacity claim is involved. Absolute endpoint coordinates are checked.
    synthetic_queries = []
    def metadata(route):
        response = route.fetch(headers={**route.request.headers, 'authorization': 'Bearer ' + TOKEN})
        profile = response.json(); profile['rows'] = TOTAL_SYNTHETIC_ROWS
        route.fulfill(response=response, json=profile)
    def query(route):
        request = route.request.post_data_json
        synthetic_queries.append(request)
        offset, limit, columns = request['offset'], request['limit'], request['columns']
        rows = [{name: f'R{index}:C{int(name[4:])}' for name in columns} for index in range(offset, min(TOTAL_SYNTHETIC_ROWS, offset + limit))]
        route.fulfill(status=200, json={'total_rows': TOTAL_SYNTHETIC_ROWS, 'columns': columns, 'rows': rows, 'returned_rows': len(rows), 'has_more': offset + limit < TOTAL_SYNTHETIC_ROWS})
    page.route(BASE + '/api/datasets/' + DATASET, metadata)
    page.route(BASE + '/api/datasets/' + DATASET + '/query', query)
    page.reload(wait_until='networkidle')
    navigation_item(page,'데이터 탐색').click()
    expect(grid).to_have_attribute('aria-rowcount', str(TOTAL_SYNTHETIC_ROWS + 1))
    # Direct row addressing retains sub-pixel logical precision even though the
    # browser rounds physical scrollTop for this 3.2-billion-pixel logical table.
    jump = page.locator('.dataset-viewport').get_by_role('spinbutton', name='데이터 표 이동할 행 번호', exact=True)
    jump.fill('12345679')
    page.locator('.dataset-viewport').get_by_role('button', name='행으로 이동', exact=True).click()
    scroller.evaluate('(node) => { node.scrollLeft = node.scrollWidth; }')
    middle = grid.locator('tbody tr[aria-rowindex="12345680"] td[aria-colindex="1001"]')
    expect(middle).to_have_text('R12345678:C999')
    scroller.focus(); scroller.press('ArrowDown')
    expect(grid.locator('tbody tr[aria-rowindex="12345681"] td[aria-colindex="1001"]')).to_have_text('R12345679:C999')
    assert_bounded(page)
    scroller.evaluate('(node) => { node.scrollLeft = node.scrollWidth; node.scrollTop = node.scrollHeight; }')
    final_synthetic = grid.locator(f'tbody tr[aria-rowindex="{TOTAL_SYNTHETIC_ROWS + 1}"] td[aria-colindex="1001"]')
    expect(final_synthetic).to_have_text('R100000000:C999')
    assert_bounded(page)
    assert scroller.evaluate('(node) => node.scrollHeight') <= 8_000_000
    assert any(q['offset'] > 99_999_000 for q in synthetic_queries)
    assert all(q['limit'] <= 80 and len(q['columns']) <= 20 for q in synthetic_queries)
    assert not errors, errors
    print('Wide grid browser: real 1000x200 dataset viewport/DOM bounds, sticky axes and final cell passed; synthetic 100,000,001-row precise middle-row/keyboard jump and end-of-scroll geometry passed.')
    browser.close()
