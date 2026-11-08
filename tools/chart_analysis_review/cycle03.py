"""Mosaic geometry/interactions/exports and exact Fisher inference acceptance."""
import math
import re

from playwright.sync_api import expect, sync_playwright

from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium


def csv_counts(matrix):
    return ('exposure,outcome\n' + ''.join(f'{a},{b}\n' for i, a in enumerate(['A', 'B'])
            for j, b in enumerate(['No', 'Yes']) for _ in range(matrix[i][j])) + ',\n').encode()


def open_builder(page, url):
    page.goto(url + '/?view=work')
    navigation_item(page, 'Chart builder').click()
    page.get_by_label('Search chart types').fill('mosaic')
    choices = page.locator('.chart-gallery-grid button')
    expect(choices).to_have_count(1)
    choices.focus()
    page.keyboard.press('Enter')
    select_value(page.get_by_label('First category', exact=True), 'exposure')
    select_value(page.get_by_label('Second category', exact=True), 'outcome')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)


def chart_checks(review, page, url, client, dataset):
    config = {'kind': 'mosaic', 'title': 'C03 Mosaic', 'x': 'exposure', 'group': 'outcome', 'y': ''}
    response = client.post(f'/api/datasets/{dataset}/chart', json=config)
    response.raise_for_status()
    result = response.json()
    assert result['mosaic']['valid_rows'] == 13 and result['mosaic']['excluded_rows'] == 1
    assert math.isclose(sum(row['joint_fraction'] for row in result['data']), 1)
    open_builder(page, url)
    expect(page.get_by_label('Aggregation', exact=True)).to_have_count(0)
    select_value(page.get_by_label('Second category', exact=True), 'exposure')
    expect(page.locator('.chart-input-issues')).to_be_visible()
    select_value(page.get_by_label('Second category', exact=True), 'outcome')
    expect(page.locator('.chart-preview canvas').first).to_be_visible()
    details = page.locator('.distribution-data')
    details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount', '5')
    expect(details).to_contain_text('13')
    review.capture(page, '01-mosaic-builder.png')
    review.check('Keyboard goal selection, no fake Y/aggregation, duplicate-role rejection and recovery, complete N13/excluded1 virtual data')
    review.exports(page)
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as saved:
        page.get_by_role('button', name='Send to dashboard', exact=True).click()
    assert saved.value.ok
    review.check('Mosaic persists through the actual UI send-to-dashboard action')
    board = {'name': 'C03 Mosaic linked report', 'widgets': [
        {'id': 'mosaic', 'kind': 'chart', 'datasetId': dataset, 'showTitle': False, 'placed': True,
         'layout': {'x': 0, 'y': 0, 'w': 680, 'h': 430, 'z': 1}, 'config': config},
        {'id': 'counts', 'kind': 'chart', 'datasetId': dataset, 'showTitle': True, 'placed': True,
         'layout': {'x': 700, 'y': 0, 'w': 620, 'h': 430, 'z': 2},
         'config': {'kind': 'bar', 'title': 'Linked counts', 'x': 'exposure', 'y': 'outcome', 'aggregation': 'count'}}]}
    response = client.put('/api/dashboards/c03-mosaic-review', json=board)
    response.raise_for_status()
    page.goto(url + '/?board=c03-mosaic-review')
    page.get_by_label('The whole widget.', exact=True).click()
    widget = page.locator('.dashboard-widget').filter(has=page.locator('canvas')).first
    expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    expect(page.locator('.dashboard-widget .distribution-data')).to_have_count(0)
    # Native click inside the known A/No rectangle: normalized (.3,.3).
    canvas = widget.locator('canvas').first
    bounds = canvas.bounding_box()
    assert bounds
    with page.expect_request(lambda r: '/chart' in r.url and r.method == 'POST' and
                             len(r.post_data_json.get('cross_filters', [])) == 2) as filtered:
        canvas.click(position={'x': 35 + (bounds['width'] - 55) * .3,
                               'y': 20 + (bounds['height'] - 115) * .7})
    conditions = filtered.value.post_data_json['cross_filters']
    assert {c['column'] for c in conditions} == {'exposure', 'outcome'}, conditions
    assert all(c['operator'] == 'in' for c in conditions), conditions
    review.capture(page, '02-mosaic-linked-dashboard.png')
    review.check('Actual mosaic tile click sends both native category predicates to the other chart; title-hidden dashboard has no data footer')
    # Full 20x20 logical output includes 380 zero-area cells and all 400 options.
    big = review.upload(client, 'C03 20 by 20 categories.csv',
                        ('exposure,outcome\n' + ''.join(f'A{i:02d},B{i:02d}\n' for i in range(20))).encode())
    response = client.post(f'/api/datasets/{big}/chart', json=config)
    response.raise_for_status()
    large = response.json()
    assert len(large['data']) == 400 and sum(row['zero_area'] for row in large['data']) == 380
    board['widgets'] = [{**board['widgets'][0], 'datasetId': big, 'showTitle': True,
                         'layout': {'x': 0, 'y': 0, 'w': 1100, 'h': 550, 'z': 1}}]
    response = client.put('/api/dashboards/c03-mosaic-400', json=board)
    response.raise_for_status()
    page.goto(url + '/?board=c03-mosaic-400')
    page.get_by_label('The whole widget.', exact=True).click()
    expect(page.locator('.dashboard-widget canvas').first).to_be_visible(timeout=30000)
    page.locator('.dashboard-widget').get_by_role('button', name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector = page.locator('.widget-selector select')
    expect(selector.locator('option')).to_have_count(401)
    selector.focus()
    page.keyboard.press('End')
    page.keyboard.press('Enter')
    expect(selector).to_have_value('399')
    selector.focus()
    page.keyboard.press('Home')
    page.keyboard.press('ArrowDown')
    page.keyboard.press('ArrowDown')
    page.keyboard.press('Enter')
    expect(selector).to_have_value('1')
    expect(page.locator('.filter-chip')).to_contain_text('0/20')
    review.capture(page, '03-mosaic-400-keyboard.png')
    review.check('All 400 logical cells, including 380 zero-area cells, remain available to the native keyboard selector; a zero cell selects a truthful 0/20 intersection')


def run(review):
    dataset = None
    if review.baseline is not None:
        with review.server(review.baseline) as url, review.client(url) as client:
            review.profile(client)
            dataset = review.upload(client, 'C03 independent categorical fixture.csv', csv_counts([[6, 2], [1, 4]]))
            with sync_playwright() as playwright:
                browser, page = chromium(playwright, review)
                try:
                    page.goto(url + '/?view=work')
                    navigation_item(page, 'Chart builder').click()
                    page.get_by_label('Search chart types').fill('mosaic')
                    review.capture(page, '00-baseline-chart-gallery.png')
                finally:
                    browser.close()
    with review.server() as url, review.client(url) as client:
        review.profile(client)
        dataset = dataset or review.upload(client, 'C03 independent categorical fixture.csv', csv_counts([[6, 2], [1, 4]]))
        review.report['fixture'] = {'observed_counts': [[6, 2], [1, 4]], 'complete_pairs': 13, 'excluded_rows': 1}
        with sync_playwright() as playwright:
            browser, page = chromium(playwright, review)
            try:
                if review.part in ('full', 'charts'):
                    chart_checks(review, page, url, client, dataset)
                if review.part in ('full', 'analysis'):
                    from .cycle03_fisher import analysis_checks
                    analysis_checks(review, page, url, client, dataset)
            finally:
                browser.close()
