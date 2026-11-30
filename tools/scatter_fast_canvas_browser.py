"""Check the fast Canvas renderer preference, native point picking and dashboard cross-filtering."""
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


def verify(review):
    count = 24_001
    index = np.arange(count)
    x, y = index % 100, (index // 100) % 100
    x[-2:], y[-2:] = [125,150], [125,150]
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
        source = page.locator('[data-widget-id="positions"] .chart-canvas')
        expect(source).to_have_attribute('data-renderer','fast-canvas',timeout=30000)
        expect(source).to_have_attribute('data-chart-ready','true',timeout=30000)
        expect(page.locator('[data-widget-id="counts"] canvas').first).to_be_visible()
        assert chart_handle(source)
        assert page.evaluate('window.__chart.getModel().getSeriesByIndex(0).getData().count()') == count
        button = page.locator('[data-widget-id="positions"]').get_by_role('button',name='Select chart range')
        button.click()
        expect(source).to_have_attribute('data-renderer','canvas')
        button.click()
        expect(source).to_have_attribute('data-renderer','fast-canvas')
        expect(source).to_have_attribute('data-chart-ready','true',timeout=30000)
        (hx,hy),(px,py) = source.evaluate("""el=>{
            const c=window.__chart,r=el.getBoundingClientRect();
            c.on('mousemove',e=>window.__hovered=e.data?.value);
            return [125,150].map(v=>{
              const [x,y]=c.convertToPixel({seriesIndex:0},[v,v]);
              return [r.left+x*r.width/c.getWidth(),r.top+y*r.height/c.getHeight()];
            });
        }""")
        page.mouse.move(hx,hy)
        page.wait_for_function("window.__hovered?.[0]===125 && window.__hovered?.[1]===125",timeout=10000)
        def linked(response):
            return (response.request.method=='POST' and response.url.split('?')[0].endswith('/chart')
                    and response.request.post_data_json.get('kind')=='bar'
                    and response.request.post_data_json.get('cross_filters'))
        # A direct click must use its own coordinates, even when the last hover
        # belonged to a different observation in the same batched drawing path.
        cdp = page.context.new_cdp_session(page)
        with page.expect_response(linked,timeout=20000) as response:
            for event in ('mousePressed','mouseReleased'):
                cdp.send('Input.dispatchMouseEvent',{'type':event,'x':px,'y':py,'button':'left','clickCount':1})
        filters = response.value.request.post_data_json['cross_filters']
        assert {f['column']:(f['lower'],f['upper']) for f in filters} == {'x':(150,150),'y':(150,150)},filters
        assert response.value.ok
        result=response.value.json()
        assert result['source_rows']==1 and result['data'][0]['value']==1,result
        assert not review.report['page_errors'],review.report['page_errors']
        browser.close()
        print(f'Loaded {count} points, toggled range selection, picked the isolated point and filtered to one row.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    review=Review(0,Path(__file__).resolve().parents[1]/'frontend/dist',args.output)
    try: verify(review)
    finally: shutil.rmtree(review.work)
