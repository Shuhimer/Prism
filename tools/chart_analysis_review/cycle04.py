"""Supplied OHLC windows and Gaussian mixture model controls/receipts."""
from datetime import datetime, timedelta, timezone
import math
import re

from playwright.sync_api import expect, sync_playwright

from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium, execute_analysis


def candles():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    lines = ['time,open,close,low,high']
    for i in range(12):
        opened = 100 + i
        closed = opened + (2 if i % 3 == 0 else -2 if i % 3 == 1 else 0)
        lines.append(f'{(start+timedelta(hours=i)).isoformat()},{opened},{closed},{min(opened,closed)-1},{max(opened,closed)+1}')
    lines += [f'{(start+timedelta(hours=12)).isoformat()},100,101,99,99',
              f'{(start+timedelta(hours=13)).isoformat()},100,,99,102', ',100,101,99,102']
    return ('\n'.join(lines) + '\n').encode()


def candle_config():
    return {'kind': 'candlestick', 'title': 'Supplied OHLC', 'x': 'time', 'y': 'open',
            'secondary_y': 'close', 'lower': 'low', 'upper': 'high', 'max_points': 5,
            'time_zone': 'Asia/Seoul'}


def open_chart(page, url):
    page.goto(url + '/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text='C04 supplied candles.csv').click()
    navigation_item(page, 'Chart builder').click()
    page.get_by_label('Search chart types').fill('candlestick')
    choice = page.locator('.chart-gallery-grid button')
    expect(choice).to_have_count(1)
    choice.focus()
    page.keyboard.press('Enter')
    for label, value in [('Candle time', 'time'), ('Open price', 'open'), ('Close price', 'close'),
                         ('Low price', 'low'), ('High price', 'high')]:
        select_value(page.get_by_role('combobox', name=label, exact=True), value)
    page.get_by_role('spinbutton', name='Maximum displayed candles', exact=True).fill('5')
    page.get_by_label('Time zone (IANA)', exact=True).fill('Asia/Seoul')


def chart_checks(review, page, url, client, dataset):
    response = client.post(f'/api/datasets/{dataset}/chart', json=candle_config())
    response.raise_for_status()
    value = response.json()
    assert value['ohlc']['valid_rows'] == 12 and value['ohlc']['displayed_rows'] == 5
    assert value['ohlc']['excluded_rows'] == 3 and value['ohlc']['older_valid_rows'] == 7
    assert value['ohlc']['exclusions'] == {'missing_time': 1, 'missing_or_nonfinite_prices': 1, 'invalid_envelope': 1}
    open_chart(page, url)
    expect(page.get_by_label('Aggregation', exact=True)).to_have_count(0)
    expect(page.get_by_label('Time aggregation', exact=True)).to_have_count(0)
    details = page.locator('.distribution-data')
    details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount', '6', timeout=30000)
    expect(details).to_contain_text('Asia/Seoul')
    expect(page.locator('.chart-preview canvas').first).to_be_visible()
    review.capture(page, '01-candlestick-latest-valid-window.png')
    review.check('OHLC five explicit roles, no implicit aggregation, latest five of 12 valid candles with three separately counted exclusions and seven older candles')
    review.exports(page)
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as saved:
        page.get_by_role('button', name='Send to dashboard', exact=True).click()
    assert saved.value.ok
    review.check('Actual OHLC UI save sends the configured five roles and display window to the dashboard')
    board = {'name': 'C04 supplied time-window report', 'widgets': [
        {'id': 'candles', 'kind': 'chart', 'datasetId': dataset, 'showTitle': False, 'placed': True,
         'layout': {'x': 0, 'y': 0, 'w': 660, 'h': 440, 'z': 1}, 'config': candle_config()},
        {'id': 'close', 'kind': 'chart', 'datasetId': dataset, 'showTitle': True, 'placed': True,
         'layout': {'x': 680, 'y': 0, 'w': 620, 'h': 440, 'z': 2},
         'config': {'kind': 'line', 'title': 'Linked closing price', 'x': 'time', 'y': 'close', 'aggregation': 'mean'}}]}
    response = client.put('/api/dashboards/c04-candle-review', json=board)
    response.raise_for_status()
    page.goto(url + '/?board=c04-candle-review')
    page.get_by_label('The whole widget.', exact=True).click()
    widget = page.locator('[data-widget-id="candles"]')
    expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    expect(page.locator('.dashboard-widget .distribution-data')).to_have_count(0)
    widget.get_by_role('button', name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector = widget.locator('.widget-selector select')
    expect(selector.locator('option')).to_have_count(6)
    with page.expect_request(lambda r: '/chart' in r.url and r.method == 'POST'
                             and len(r.post_data_json.get('cross_filters', [])) == 1) as filtered:
        selector.select_option('0')
    conditions = filtered.value.post_data_json['cross_filters']
    assert conditions[0]['column'] == 'time' and conditions[0]['operator'] == 'range'
    assert conditions[0]['lower'] == conditions[0]['upper']
    review.capture(page, '02-candlestick-linked-time-selection.png')
    review.check('A displayed candle selects its original timestamp in the other chart without granting price-range filters')
    # Duplicate checks include an old timestamp outside the selected display window.
    duplicated = review.upload(client, 'C04 duplicate old candle.csv', candles() + candles().splitlines()[1] + b'\n')
    response = client.post(f'/api/datasets/{duplicated}/chart', json=candle_config())
    assert response.status_code == 422 and 'Duplicate' in response.text
    review.check('An old duplicate timestamp outside the latest display window is rejected instead of being silently merged')


def run(review):
    with review.server() as url, review.client(url) as client:
        review.profile(client)
        dataset = review.upload(client, 'C04 supplied candles.csv', candles())
        with sync_playwright() as playwright:
            browser, page = chromium(playwright, review)
            try:
                if review.part in ('full', 'charts'):
                    chart_checks(review, page, url, client, dataset)
                if review.part in ('full', 'analysis'):
                    from .cycle04_mixture import analysis_checks
                    analysis_checks(review, page, url, client)
            finally:
                browser.close()
