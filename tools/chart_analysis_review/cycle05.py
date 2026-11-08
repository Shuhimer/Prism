"""Measurement agreement and independently tested grouped distributions."""
import math
import random
import re
import statistics

from playwright.sync_api import expect, sync_playwright

from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium

SUPPORTED_PARTS = ('full', 'charts', 'analysis', 'curves', 'compact')


def measurements():
    randomizer = random.Random(42)
    rows, differences = ['a,b'], []
    for i in range(21000):
        a = float(f'{1+i*.01+randomizer.gauss(0,.1):.8f}')
        b = float(f'{a+.2+randomizer.gauss(0,.5):.8f}')
        rows.append(f'{a},{b}')
        differences.append(b-a)
    rows.extend(['1,', ',2'])
    return ('\n'.join(rows)+'\n').encode(), statistics.mean(differences), statistics.stdev(differences)


def chart_checks(review, page, url, client):
    data, bias, sd = measurements()
    dataset = review.upload(client, 'C05 paired agreement.csv', data)
    config = {'kind': 'bland_altman', 'title': 'Paired measurement agreement', 'x': 'a', 'y': 'b',
              'point_mode': 'sample', 'max_points': 5000}
    response = client.post(f'/api/datasets/{dataset}/chart', json=config)
    response.raise_for_status()
    original = response.json()['agreement']
    assert original['valid_rows'] == 21000 and original['displayed_rows'] == 5000
    assert original['excluded_rows'] == 2
    assert math.isclose(original['bias'], bias, abs_tol=1e-12)
    assert math.isclose(original['sd'], sd, rel_tol=1e-11)
    page.goto(url+'/?view=work')
    navigation_item(page, 'Chart builder').click()
    page.get_by_label('Search chart types').fill('bland')
    choices = page.locator('.chart-gallery-grid button')
    expect(choices).to_have_count(1)
    choices.focus(); page.keyboard.press('Enter')
    select_value(page.get_by_role('combobox', name='First measurement (A)', exact=True), 'a')
    select_value(page.get_by_role('combobox', name='Second measurement (B)', exact=True), 'b')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details = page.locator('.distribution-data')
    details.locator('summary').click()
    expect(details).to_contain_text('21,000')
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount', '5001')
    review.capture(page, '01-agreement-full-moments-sampled-points.png')
    review.check('Actual 21000 matched pairs retain full bias/sample SD/95% agreement limits while 5000 pairs are displayed; two invalid pairs are disclosed')
    review.exports(page)
    select_value(page.get_by_role('combobox', name='Agreement point display', exact=True), 'full')
    expect(page.locator('.chart-preview')).to_contain_text(re.compile(r'20,?000'), timeout=30000)
    select_value(page.get_by_role('combobox', name='Agreement point display', exact=True), 'sample')
    with page.expect_response(lambda r: '/chart' in r.url and r.request.method == 'POST'
            and r.request.post_data_json.get('kind') == 'bland_altman'
            and r.request.post_data_json.get('max_points') == 25) as refreshed:
        page.get_by_role('spinbutton', name='Maximum displayed pairs', exact=True).fill('25')
    assert refreshed.value.ok
    expect(details.locator('summary')).to_be_visible(timeout=30000)
    if not details.evaluate('(node)=>node.open'):
        details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount', '26', timeout=30000)
    reduced = client.post(f'/api/datasets/{dataset}/chart', json={**config, 'max_points': 25}).json()['agreement']
    for key in ('bias', 'sd', 'lower', 'upper'):
        assert math.isclose(reduced[key], original[key], rel_tol=1e-12, abs_tol=1e-12)
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as saved:
        page.get_by_role('button', name='Send to dashboard', exact=True).click()
    assert saved.value.ok
    review.check('Full display above 20000 explains the cap; sample recovery and reducing to 25 displayed pairs preserve every full-population moment; UI save succeeds')
    duplicated = review.upload(client, 'C05 repeated matched coordinates.csv', b'a,b\n1,1.5\n1,1.5\n2,2.2\n3,3.7\n')
    board = {'name': 'C05 native paired selection', 'widgets': [
        {'id': 'agreement', 'kind': 'chart', 'datasetId': duplicated, 'showTitle': False, 'placed': True,
         'layout': {'x': 0, 'y': 0, 'w': 650, 'h': 440, 'z': 1}, 'config': {**config, 'point_mode': 'full'}},
        {'id': 'paired', 'kind': 'chart', 'datasetId': duplicated, 'showTitle': True, 'placed': True,
         'layout': {'x': 670, 'y': 0, 'w': 620, 'h': 440, 'z': 2},
         'config': {'kind': 'scatter', 'title': 'Matching original measurements', 'x': 'a', 'y': 'b'}}]}
    client.put('/api/dashboards/c05-pair-review', json=board).raise_for_status()
    page.goto(url+'/?board=c05-pair-review')
    page.get_by_label('The whole widget.', exact=True).click()
    widget = page.locator('[data-widget-id="agreement"]')
    expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    expect(widget.get_by_role('button', name='Select chart range', exact=True)).to_have_count(0)
    widget.get_by_role('button', name=re.compile(r'^(Select items|Choice of item)$')).click()
    with page.expect_response(lambda r: '/chart' in r.url and r.request.method == 'POST'
            and r.request.post_data_json.get('kind') == 'scatter'
            and len(r.request.post_data_json.get('cross_filters', [])) == 2) as filtered:
        widget.locator('.widget-selector select').select_option('0')
    linked = filtered.value.json()
    assert linked['source_rows'] == 2
    assert {c['column'] for c in filtered.value.request.post_data_json['cross_filters']} == {'a', 'b'}
    review.capture(page, '02-agreement-native-pair-link.png')
    review.check('A paired point filters the other chart by both native measurements and honestly selects two duplicate pairs; derived-axis brush is absent')


def run(review):
    with review.server() as url, review.client(url) as client:
        review.profile(client)
        with sync_playwright() as playwright:
            browser, page = chromium(playwright, review)
            try:
                if review.part in ('full', 'charts'):
                    chart_checks(review, page, url, client)
                if review.part in ('full', 'analysis'):
                    from .cycle05_ks import analysis_checks
                    analysis_checks(review, page, url, client)
                if review.part in ('full', 'curves'):
                    from .cycle05_cdf import curve_checks
                    curve_checks(review, page, url, client)
                if review.part in ('full', 'compact'):
                    from .cycle05_compact import compact_checks
                    compact_checks(review, page, url, client)
            finally:
                browser.close()
