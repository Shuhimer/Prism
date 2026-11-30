"""Check fast Canvas, native point picking and linked dashboard range selection."""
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
from performance_review_browser import chart_handle


def pointer_positions(source, coordinates):
    return source.evaluate("""(el, coordinates) => {
        const chart = window.__chart, bounds = el.getBoundingClientRect();
        return coordinates.map(point => {
          const [x, y] = chart.convertToPixel({seriesIndex: 0}, point);
          return [bounds.left + x * bounds.width / chart.getWidth(),
                  bounds.top + y * bounds.height / chart.getHeight()];
        });
    }""", coordinates)


def expect_bar_count(page, target, count):
    expect(target).to_have_attribute('data-chart-ready', 'true', timeout=30000)
    assert chart_handle(target)
    values = page.evaluate("""() => {
        const data = window.__chart.getModel().getSeriesByIndex(0).getData();
        return Array.from({length: data.count()}, (_, index) => data.getRawDataItem(index).value);
    }""")
    assert values == [count], values


def linked_filters(response, expected_count):
    assert response.ok, response.text()
    result = response.json()
    assert result['source_rows'] == expected_count, result
    assert [row['value'] for row in result['data']] == [expected_count], result
    filters = response.request.post_data_json['cross_filters']
    assert len(filters) == 2 and all(item['operator'] == 'range' for item in filters), filters
    return {item['column']: (item['lower'], item['upper']) for item in filters}


def verify(review):
    count = 24_001
    index = np.arange(count)
    x, y = index % 100, (index // 100) % 100
    x[-3:], y[-3:] = [125, 138, 150], [125, 132, 150]
    buffer = io.BytesIO()
    pq.write_table(pa.table({'x': x, 'y': y, 'category': ['A'] * count}), buffer)
    with review.server() as url, review.client(url) as client, sync_playwright() as playwright:
        review.profile(client)
        dataset = review.upload(client, 'points.parquet', buffer.getvalue())
        scatter = {'kind':'scatter','title':'Positions','x':'x','y':'y','point_mode':'full'}
        bar = {'kind':'bar','title':'Counts','x':'category','y':'y','aggregation':'count'}
        widgets = [
            {'id': name, 'kind':'chart', 'datasetId':dataset, 'placed':True, 'showTitle':True,
             'layout':{'x': offset, 'y':0, 'w':width, 'h':360, 'z':offset+1}, 'config':config}
            for name, offset, width, config in [('positions',0,600,scatter),('counts',610,380,bar)]
        ]
        client.put('/api/dashboards/fast-canvas',json={'name':'Fast Canvas','widgets':widgets}).raise_for_status()
        browser,page = chromium(playwright,review)
        page.goto(url+'/?view=work')
        navigation_item(page,'Chart builder').click()
        page.get_by_label('Search chart types',exact=True).fill('scatter')
        page.locator('[data-chart-kind="scatter"]').click()
        select_value(page.get_by_label('Horizontal coordinate',exact=True),'x')
        select_value(page.get_by_label('Vertical coordinate',exact=True),'y')
        renderer = page.locator('.chart-preview select').filter(has=page.locator('option[value="fast-canvas"]'))
        renderer.select_option('fast-canvas')
        select_value(page.get_by_label('Point display mode',exact=True),'full')
        preview = page.locator('.chart-preview .chart-canvas')
        expect(preview).to_have_attribute('data-renderer','fast-canvas',timeout=30000)
        page.goto(url+'/?board=fast-canvas')
        widget = page.locator('[data-widget-id="positions"]')
        source = widget.locator('.chart-canvas')
        target = page.locator('[data-widget-id="counts"] .chart-canvas')
        expect(source).to_have_attribute('data-renderer','fast-canvas',timeout=30000)
        expect(source).to_have_attribute('data-chart-ready','true',timeout=30000)
        expect_bar_count(page, target, count)
        assert chart_handle(source)
        assert page.evaluate('window.__chart.getModel().getSeriesByIndex(0).getData().count()') == count

        def linked(response):
            return (response.request.method == 'POST'
                    and response.url.split('?')[0].endswith(f'/datasets/{dataset}/chart')
                    and response.request.post_data_json.get('kind') == 'bar'
                    and response.request.post_data_json.get('cross_filters'))

        button = widget.get_by_role('button', name='Select chart range', exact=True)
        button.click()
        expect(source).to_have_attribute('data-renderer', 'canvas')
        expect(source).to_have_attribute('data-chart-ready', 'true', timeout=30000)
        start, end = pointer_positions(source, [[115, 137], [143, 105]])
        with page.expect_response(linked, timeout=20000) as brushed:
            page.mouse.move(*start)
            page.mouse.down()
            page.mouse.move(*end, steps=12)
            page.mouse.up()
        bounds = linked_filters(brushed.value, 2)
        assert set(bounds) == {'x', 'y'}, bounds
        # Pointer coordinates are rounded to screen pixels before conversion back to data.
        for column, (lower, upper) in {'x': (115, 143), 'y': (105, 137)}.items():
            actual_lower, actual_upper = bounds[column]
            assert abs(actual_lower - lower) < 2 and abs(actual_upper - upper) < 2, bounds
        expect(page.locator('.filter-chip[data-filter-widget-id="positions"]')).to_have_count(2)
        expect_bar_count(page, target, 2)

        button.click()
        expect(source).to_have_attribute('data-renderer', 'canvas')
        widget.get_by_role('button', name='Clear chart selection', exact=True).click()
        expect(page.locator('.filter-chip[data-filter-widget-id="positions"]')).to_have_count(0)
        expect(source).to_have_attribute('data-renderer', 'fast-canvas')
        expect(source).to_have_attribute('data-chart-ready', 'true', timeout=30000)
        expect_bar_count(page, target, count)

        assert chart_handle(source)
        page.evaluate("""() => {
            window.__chart.on('mousemove', event => window.__hovered = event.data?.value);
        }""")
        (hx, hy), (px, py) = pointer_positions(source, [[125, 125], [150, 150]])
        page.mouse.move(hx,hy)
        page.wait_for_function("window.__hovered?.[0]===125 && window.__hovered?.[1]===125",timeout=10000)
        # A direct click must use its own coordinates, even when the last hover
        # belonged to a different observation in the same batched drawing path.
        cdp = page.context.new_cdp_session(page)
        with page.expect_response(linked,timeout=20000) as response:
            for event in ('mousePressed','mouseReleased'):
                cdp.send('Input.dispatchMouseEvent',{'type':event,'x':px,'y':py,'button':'left','clickCount':1})
        filters = linked_filters(response.value, 1)
        assert filters == {'x': (150, 150), 'y': (150, 150)}, filters
        expect(source).to_have_attribute('data-renderer', 'canvas')
        page.mouse.move(0, 0)
        # The click switches to progressive Canvas. Its last point must receive
        # selection emphasis after its graphic is created in a later chunk.
        page.wait_for_function("""() => {
            const series = window.__chart.getModel().getSeriesByIndex(0);
            const data = series.getData(), index = data.count() - 1;
            const [x, y] = data.getRawDataItem(index).value;
            const symbol = data.getItemGraphicEl(index);
            return series.pipelineContext.progressiveRender && index >= series.getProgressive()
              && x === 150 && y === 150 && symbol?.getSymbolPath().currentStates.includes('emphasis');
        }""", timeout=30000)
        expect_bar_count(page, target, 1)
        assert not review.report['page_errors'],review.report['page_errors']
        browser.close()
        print(f'Loaded {count} points, brushed two rows, restored Fast Canvas, and picked and emphasized one row.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    review=Review(0,Path(__file__).resolve().parents[1]/'frontend/dist',args.output)
    try: verify(review)
    finally: shutil.rmtree(review.work)
