"""Verify discovery and aggregation of the last of 10,000 columns in a real browser."""
import argparse
import csv
import io
import shutil
from pathlib import Path
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from playwright.sync_api import expect, sync_playwright

from browser_navigation import navigation_item
from chart_analysis_review.runtime import Review, chromium


def parquet_fixture():
    values = np.arange(128, dtype=np.int64)
    fields = {f'c{i}': pa.array(values + i) for i in range(9998)}
    fields['c9998'] = pa.array(['a', 'b'] * 64)
    fields['c9999'] = pa.array(values * 10)
    stream = io.BytesIO()
    pq.write_table(pa.table(fields), stream)
    return stream.getvalue()


def verify(review):
    with review.server() as url, review.client(url) as client, sync_playwright() as playwright:
        review.profile(client)
        review.upload(client, 'wide.parquet', parquet_fixture())
        browser, page = chromium(playwright, review)
        page.goto(url + '/?view=work')
        navigation_item(page, 'Chart builder').click()
        field = page.get_by_role('combobox', name='Measure', exact=True)
        field.click()
        options = page.locator('.search-select-popup').get_by_role('option')
        expect(options).to_have_count(100)
        started = perf_counter()
        field.fill('c9999')
        expect(options).to_have_count(1)
        review.report['search_ms'] = round(1000 * (perf_counter() - started), 1)
        started = perf_counter()
        with page.expect_response(lambda r: r.url.endswith('/chart') and r.request.method == 'POST'
                                  and r.request.post_data_json.get('y') == 'c9999') as preview:
            options.click()
        result = preview.value
        assert result.ok, result.status
        sums = {row['label']: row['value'] for row in result.json()['data']}
        assert sums == {'a': 40320, 'b': 40960}, sums
        expect(field).to_have_attribute('data-value', 'c9999')
        expect(page.locator('.chart-preview .chart-canvas[data-chart-ready="true"] canvas').first).to_be_visible()
        review.report['selection_to_ready_chart_ms'] = round(1000 * (perf_counter() - started), 1)
        reads = []
        page.on('request', lambda r: reads.append(r.url) if r.url.endswith(('/chart', '/query')) else None)
        page.get_by_role('button', name='Export chart', exact=True).click()
        with page.expect_download() as downloaded:
            page.get_by_role('menuitem', name='Chart result rows (CSV)', exact=True).click()
        with downloaded.value.path().open(encoding='utf-8-sig', newline='') as exported:
            assert {row['label']: float(row['value']) for row in csv.DictReader(exported)} == sums
        assert not reads, reads
        review.capture(page, 'wide-chart.png')
        assert not review.report['page_errors'], review.report['page_errors']
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    review = Review(0, Path(__file__).resolve().parents[1] / 'frontend/dist', args.output)
    try:
        verify(review)
    except Exception as error:
        review.finish(error)
        raise
    else:
        review.finish()
    finally:
        shutil.rmtree(review.work)
