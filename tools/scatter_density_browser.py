"""Check oversized raw scatter → exact grid → clicked raw points on a real local API."""
import argparse
import io
from pathlib import Path
import shutil

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from playwright.sync_api import expect, sync_playwright

from browser_inputs import select_value
from browser_navigation import navigation_item
from chart_analysis_review.runtime import Review, chromium
from chart_analysis_reassessment_review.density_offset import inspect


def verify(review):
    population = 240_001
    indices = np.arange(population)
    buffer = io.BytesIO()
    pq.write_table(pa.table({'a': indices % 100, 'b': (indices // 100) % 100}), buffer)
    with review.server() as url, review.client(url) as client, sync_playwright() as playwright:
        review.profile(client)
        review.upload(client, 'scatter.parquet', buffer.getvalue())
        browser, page = chromium(playwright, review)
        page.goto(url + '/?view=work')
        navigation_item(page, 'Chart builder').click()
        page.get_by_label('Search chart types', exact=True).fill('scatter')
        page.locator('[data-chart-kind="scatter"]').click()
        select_value(page.get_by_label('Horizontal coordinate', exact=True), 'a')
        select_value(page.get_by_label('Vertical coordinate', exact=True), 'b')
        preview = page.locator('.chart-preview')
        select_value(page.get_by_label('Point display mode', exact=True), 'full')
        expect(preview.get_by_role('alert')).to_contain_text('200,000')
        def chart_response(response, kind):
            return (response.request.method == 'POST' and response.url.split('?')[0].endswith('/chart')
                    and response.request.post_data_json['kind'] == kind)
        with page.expect_response(lambda r: chart_response(r, 'density2d')) as density:
            preview.get_by_role('button', name='Show full 2D density').click()
        grid = density.value.json()
        assert sum(cell['value'] for cell in grid['data']) == population
        canvas = preview.locator('canvas').first
        expect(canvas).to_be_visible()
        canvas.scroll_into_view_if_needed()
        cells = inspect(canvas)['cells']
        cell = cells[len(cells)//2]
        with page.expect_response(lambda r: chart_response(r, 'scatter') and r.request.post_data_json.get('cross_filters')) as scatter:
            canvas.click(position=dict(zip(('x','y'),cell['center'])))
        points = scatter.value.json()
        expected = grid['data'][cell['i']]['value']
        assert expected == points['source_rows'] == points['displayed_rows'] == len(points['data'])
        assert points['point_mode'] == 'full' and not points['truncated']
        preview.get_by_role('button', name='Back to full density').click()
        picker = preview.get_by_role('combobox', name='Density cell')
        expect(picker).to_be_visible()
        picker.focus()
        picker.press('ArrowDown')
        with page.expect_response(lambda r: chart_response(r, 'scatter') and r.request.post_data_json.get('cross_filters')) as keyboard_scatter:
            picker.press('Enter')
        keyboard_points = keyboard_scatter.value.json()
        assert keyboard_points['point_mode'] == 'full' and not keyboard_points['truncated']
        assert keyboard_points['source_rows'] == len(keyboard_points['data']) > 0
        preview.get_by_role('button', name='Back to full density').click()
        preview.get_by_role('button', name='Back to scatter').click()
        expect(preview.get_by_role('alert')).to_contain_text('200,000')
        assert not review.report['page_errors'], review.report['page_errors']
        browser.close()
        print(f'{population:,} rows → {len(cells)} occupied cells → {expected:,} exact points; restored original full mode')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    review = Review(0, Path(__file__).resolve().parents[1]/'frontend/dist', args.output)
    try:
        verify(review)
    finally:
        shutil.rmtree(review.work)
