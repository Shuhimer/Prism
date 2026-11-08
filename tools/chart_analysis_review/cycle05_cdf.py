"""C01 numeric-domain follow-up executed against the C05 shared renderer."""
import io
import math
import re
import sys

import pyarrow as pa
import pyarrow.parquet as pq
from playwright.sync_api import expect

from browser_inputs import select_value
from browser_navigation import navigation_item


def parquet(values):
    output = io.BytesIO()
    pq.write_table(pa.table({'value': pa.array(values, type=pa.float64()),
                            'g': ['A']*len(values)}), output)
    return output.getvalue()


def curve_checks(review, page, url, client):
    constant = None
    for key, values in [('extreme', [-1.7e308, 0., 1.7e308]),
                        ('constant-max', [sys.float_info.max]*3),
                        ('subnormal', [5e-324, 1e-323, 1.5e-323])]:
        name = f'C05 {key} ECDF.parquet'
        dataset = review.upload(client, name, parquet(values))
        cfg = {'kind': 'ecdf', 'title': key+' empirical CDF', 'x': '', 'y': 'value', 'group': 'g'}
        prepared = client.post(f'/api/datasets/{dataset}/chart', json=cfg)
        prepared.raise_for_status()
        source = prepared.json()
        assert source['distribution']['mode'] == 'exact' and source['distribution']['valid_rows'] == 3
        assert all(math.isfinite(row['x']) for row in source['data'])
        if key == 'subnormal':
            assert max(row['x'] for row in source['data']) > 0
        if key == 'constant-max':
            constant = dataset
        page.goto(url+'/?view=work')
        page.locator('#library-data-tab').click()
        page.locator('.dataset-list button').filter(has_text=name).click()
        navigation_item(page, 'Chart builder').click()
        page.get_by_label('Search chart types').fill('ecdf')
        choice = page.locator('.chart-gallery-grid button')
        expect(choice).to_have_count(1)
        choice.click()
        select_value(page.get_by_role('combobox', name='Measured column (numeric)', exact=True), 'value')
        expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
        review.capture(page, f'07-ecdf-{key}-finite-domain.png')
    review.check('Actual Parquet ±1.7e308, constant MAX and subnormal Float64 ECDFs render finite engineering-coordinate axes while server x/count semantics stay raw and exact')
    assert constant
    board = {'name': 'C01 raw brush bounds after C05 domain normalization', 'widgets': [
        {'id': 'cdf', 'kind': 'chart', 'datasetId': constant, 'showTitle': False, 'placed': True,
         'layout': {'x': 0, 'y': 0, 'w': 640, 'h': 440, 'z': 1},
         'config': {'kind': 'ecdf', 'title': 'Constant MAX CDF', 'x': '', 'y': 'value', 'group': 'g'}},
        {'id': 'count', 'kind': 'chart', 'datasetId': constant, 'showTitle': True, 'placed': True,
         'layout': {'x': 660, 'y': 0, 'w': 620, 'h': 440, 'z': 2},
         'config': {'kind': 'bar', 'title': 'Matching original values', 'x': 'g', 'y': 'value', 'aggregation': 'count'}}]}
    client.put('/api/dashboards/c05-cdf-brush-review', json=board).raise_for_status()
    page.goto(url+'/?board=c05-cdf-brush-review')
    page.get_by_label('The whole widget.', exact=True).click()
    widget = page.locator('[data-widget-id="cdf"]')
    canvas = widget.locator('canvas').first
    expect(canvas).to_be_visible(timeout=30000)
    choose = widget.get_by_role('button', name='Select chart range', exact=True)
    choose.click()
    expect(choose).to_have_attribute('aria-pressed', 'true')
    bounds = canvas.bounding_box()
    assert bounds
    with page.expect_response(lambda r: '/chart' in r.url and r.request.method == 'POST'
            and r.request.post_data_json.get('kind') == 'bar'
            and len(r.request.post_data_json.get('cross_filters', [])) == 1) as filtered:
        page.mouse.move(bounds['x']+bounds['width']*.18, bounds['y']+bounds['height']*.5)
        page.mouse.down()
        page.mouse.move(bounds['x']+bounds['width']*.9, bounds['y']+bounds['height']*.5, steps=12)
        page.mouse.up()
    condition = filtered.value.request.post_data_json['cross_filters'][0]
    assert condition['column'] == 'value' and condition['operator'] == 'range'
    assert all(math.isfinite(condition[key]) for key in ('lower', 'upper'))
    assert condition['upper'] == sys.float_info.max, condition
    assert filtered.value.json()['source_rows'] == 3
    review.capture(page, '08-ecdf-raw-brush-clamped-to-max.png')
    review.check('An actual normalized-axis brush denormalizes to the raw measurement field, clamps the upper bound to finite MAX and preserves all three original matching rows')

    # A brush wholly beyond the constant coordinate must select no boundary row.
    bounds = canvas.bounding_box()
    with page.expect_response(lambda r: '/chart' in r.url and r.request.method == 'POST'
            and r.request.post_data_json.get('kind') == 'bar'
            and len(r.request.post_data_json.get('cross_filters', [])) == 1) as outside:
        page.mouse.move(bounds['x']+bounds['width']*.80, bounds['y']+bounds['height']*.5)
        page.mouse.down()
        page.mouse.move(bounds['x']+bounds['width']*.90, bounds['y']+bounds['height']*.5, steps=12)
        page.mouse.up()
    empty = outside.value.request.post_data_json['cross_filters'][0]
    assert empty['lower'] == empty['upper'] == 0 and empty['upper_inclusive'] is False, empty
    assert outside.value.json()['source_rows'] == 0
    review.capture(page, '10-ecdf-outside-brush-empty-selection.png')
    review.check('A real brush wholly beyond constant MAX emits an empty raw interval and the linked chart has zero matching rows, without falsely including the finite boundary')
