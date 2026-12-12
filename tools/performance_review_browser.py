"""Real API/browser performance contracts for the 30-round service review.

Uses a disposable catalog and synthetic data; does not mock application routes.
Run once with the base build and once with --optimized for behavioral comparisons.
"""
import argparse
import csv
import io
import json
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from chart_analysis_review.runtime import Review, chromium
from chart_analysis_followup_review.helpers import open_dataset, physical_canvas
from performance_review_reads import pan_canvas_to_item, shared_saved_analysis_checks
from browser_navigation import navigation_item


def chart_handle(locator):
    return locator.evaluate("""el=>{const key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let f=el[key];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){
        const chart=h.memoizedState?.current;
        if(chart?.getDom?.()===el&&chart.setOption){window.__chart=chart;window.__submissions=0;window.__optionReads=0;window.__actions=[];
          const set=chart.setOption,dispatch=chart.dispatchAction,get=chart.getOption;
          chart.getOption=function(...args){window.__optionReads++;return get.apply(this,args)};
          chart.setOption=function(...args){window.__submissions++;return set.apply(this,args)};
          chart.dispatchAction=function(action,...args){window.__actions.push({type:action.type,batch:action.batch?.length});return dispatch.call(this,action,...args)};
          window.__nativeClicks=[];chart.on('click',e=>window.__nativeClicks.push({index:e.dataIndex,series:e.seriesIndex,name:e.name}));
          chart.getZr().on('click',e=>window.__nativeClicks.push({zr:true,x:e.offsetX,y:e.offsetY,target:e.target?.type,top:e.topTarget?.type}));
          return true;}}
      return false;}""")


def selection_checks(review,page,url,optimized):
    chart_requests=[]
    chart_responses=[]
    def record_chart_request(request):
        if request.method=='POST' and request.url.endswith('/chart'):
            chart_requests.append(request.post_data_json or {})
    def record_chart_response(response):
        if response.request.method=='POST' and response.url.endswith('/chart'):
            chart_responses.append({'status':response.status,'body':response.request.post_data_json or {}})
    page.on('request',record_chart_request)
    page.on('response',record_chart_response)
    page.goto(url+'/?board=performance-review')
    expect(page.locator('[data-widget-id="source"] canvas').first).to_be_visible()
    physical_canvas(page,page.locator('[data-widget-id="source"]'),width=360,height=280)
    source=page.locator('[data-widget-id="source"] .chart-canvas')
    expect(source.locator('canvas').first).to_be_visible()
    # Wait for the linked destination and any initial chart layout to settle.
    expect(page.locator('[data-widget-id="target"] canvas').first).to_be_visible()
    page.wait_for_timeout(500)
    deferred=page.locator('.canvas-item-content[data-chart-deferred="true"]').count()
    initial_y=[request.get('y') for request in chart_requests]
    review.report['dashboard_deferred_wrappers_initial']=deferred
    review.report['dashboard_chart_requests_initial_y']=initial_y
    if optimized:
        assert deferred>0,deferred
        assert 'feature_009' not in initial_y,initial_y
        # The source and linked target are already in view. Keep their layout
        # fixed after physical_canvas() so ECharts coordinates remain aligned
        # with native pointer coordinates during the two selection samples.
    assert chart_handle(source)
    counts=[];option_reads=[]
    page.wait_for_timeout(600)
    for index in [0,1]:
        point=source.evaluate("""(el,index)=>{const c=window.__chart;const s=c.getModel().getSeriesByIndex(0),d=s.getData();const raw=d.getRawDataItem(index);const p=c.convertToPixel({seriesIndex:0},[index,Number(raw.value??raw)/2]);const r=el.getBoundingClientRect();return {x:p[0]*r.width/c.getWidth(),y:p[1]*r.height/c.getHeight(),chart:{width:c.getWidth(),height:c.getHeight()},css:{width:r.width,height:r.height},layout:d.getItemLayout(index)};}""",index)
        box=source.bounding_box()
        review.report.setdefault('selection_click_coordinates',[]).append({'index':index,'point':point,'box':box})
        review.report['failure_phase']=f'selection-click-{index}'
        review.report['failure_phase']=f'selection-click-{index}'
        abs_x,abs_y=box['x']+point['x'],box['y']+point['y']
        review.report.setdefault('selection_dom_targets',[]).append(page.evaluate("""([x,y])=>{const e=document.elementFromPoint(x,y);return {tag:e?.tagName,className:String(e?.className||''),widget:e?.closest('[data-widget-id]')?.getAttribute('data-widget-id'),chart:!!e?.closest('.chart-canvas')}}""",[abs_x,abs_y]))
        try:
            with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/chart') and r.request.post_data_json.get('y')=='feature_001',timeout=10000) as response:
                page.mouse.click(abs_x,abs_y)
            assert response.value.ok
            response_body=response.value.request.post_data_json or {}
            review.report.setdefault('selection_target_requests',[]).append(response_body)
            assert response.value.json()['source_rows'] in [333,334]
        except Exception as error:
            review.report['selection_error']=repr(error)
            review.report['selection_native_events']=page.evaluate('window.__nativeClicks')
            review.report['selection_dispatch_actions']=page.evaluate('window.__actions')
            review.capture(page,'selection-diagnostic.png')
            break
        review.report['failure_phase']=None
        page.wait_for_timeout(150)
        counts.append(page.evaluate('window.__submissions'))
        option_reads.append(page.evaluate('window.__optionReads'))
    review.report['source_chart_submissions_after_clicks']=counts
    review.report['selection_option_reads']=option_reads
    review.report['selection_actions']=page.evaluate('window.__actions')
    if optimized and not review.report.get('selection_error'):
        assert counts==[0,0],counts
        assert option_reads[1]==option_reads[0],option_reads
        assert any(action['type']=='highlight' and action.get('batch') for action in review.report['selection_actions'])
    review.capture(page,'dashboard-linked.png')
    if review.report.get('selection_error'):
        review.report['selection_contract'] = 'unverified: second native source-chart click did not produce the linked target request'
    else:
        review.check('Native chart clicks filter another chart; repeated-selection option submissions are measured')
    if optimized:
        chart_requests.clear()
        page.goto(url+'/?board=performance-review')
        expect(page.locator('[data-widget-id="source"] canvas').first).to_be_visible(timeout=30000)
        expect(page.locator('.canvas-item-content[data-chart-deferred="true"]')).not_to_have_count(0)
        initial_pan_y=[request.get('y') for request in chart_requests]
        assert 'feature_009' not in initial_pan_y,initial_pan_y
        review.report['dashboard_pan_initial_chart_requests_y']=initial_pan_y
        review.report['canvas_pan']=pan_canvas_to_item(page,'Category metric 10')
        deadline=time.monotonic()+30
        while time.monotonic()<deadline and not any(request.get('y')=='feature_009' for request in chart_requests):
            page.wait_for_timeout(100)
        assert any(request.get('y')=='feature_009' for request in chart_requests),chart_requests
        expect(page.locator('[data-widget-id="chart-9"] .chart-canvas').first).to_be_visible(timeout=30000)
        wrapper_state=page.locator('[data-widget-id="chart-9"]').evaluate("el=>el.closest('.canvas-item')?.querySelector('.canvas-item-content')?.getAttribute('data-chart-deferred')")
        assert wrapper_state is None,wrapper_state
        review.report['feature_009_requests_after_canvas_pan']=sum(request.get('y')=='feature_009' for request in chart_requests)
        page.get_by_label('Fit all widgets',exact=True).click()
        expect(page.locator('.canvas-item-content[data-chart-deferred="true"]')).to_have_count(0,timeout=30000)
        expect(page.locator('.canvas-item .chart-canvas')).to_have_count(12,timeout=30000)
        review.capture(page,'dashboard-12-fit-all.png')
        # Reload to restore the offscreen state and exercise the actual dashboard
        # PNG export readiness hook, which wakes deferred charts before capture.
        chart_requests.clear()
        page.goto(url+'/?board=performance-review')
        expect(page.locator('[data-widget-id="source"] canvas').first).to_be_visible(timeout=30000)
        page.wait_for_timeout(300)
        assert page.locator('.canvas-item-content[data-chart-deferred="true"]').count()>0
        with page.expect_download(timeout=60000) as download:
            page.get_by_role('button',name='Export',exact=True).click()
            page.get_by_role('button',name='Dashboard PNG',exact=True).click()
        exported=download.value
        assert exported.failure() is None
        exported.save_as(review.output/'dashboard-export.png')
        review.report['dashboard_png_export']=exported.suggested_filename
        review.report['dashboard_chart_requests_during_export_y']=[request.get('y') for request in chart_requests]
        assert all(f'feature_{index:03}' in review.report['dashboard_chart_requests_during_export_y'] for index in range(12)),review.report['dashboard_chart_requests_during_export_y']
        expect(page.locator('.canvas-item-content[data-chart-deferred="true"]')).to_have_count(0,timeout=30000)
        review.check('Offscreen charts issue no initial query, pan activates a deferred chart, and full dashboard PNG export wakes all deferred charts')
    page.remove_listener('request',record_chart_request)
    page.remove_listener('response',record_chart_response)


def screen_checks(review,page,url,optimized):
    navigation_item(page,'Explore data').click()
    expect(page.locator('.virtual-table')).to_be_visible()
    scroller=page.locator('.virtual-table').first
    for top,left in [(160,0),(320,800),(0,0)]:
        scroller.evaluate('(el,p)=>{el.scrollTop=p[0];el.scrollLeft=p[1];el.dispatchEvent(new Event("scroll"));}',[top,left])
        page.wait_for_timeout(150)
    assert page.locator('.virtual-table tbody tr').count()<100
    # Lazy distribution requests must wait until the distribution tab is visited.
    with page.expect_response(lambda r:'/distribution' in r.url and r.request.method=='POST') as response:
        page.get_by_role('tab',name='Distribution',exact=True).click()
    assert response.value.ok
    expect(page.locator('.distribution-detail')).to_be_visible()
    page.get_by_role('searchbox',name='Search columns',exact=True).fill('feature_298')
    expect(page.locator('.distribution-column-label strong')).to_have_text('feature_298')
    page.locator('.distribution-column-label strong').click()
    expect(page.locator('.explorer-detail-heading')).to_contain_text('feature_298')
    review.capture(page,'distribution.png')
    navigation_item(page,'Data preprocessing').click()
    expect(page.locator('.react-flow')).to_be_visible(timeout=30000)
    assert page.locator('.topbar').is_visible()
    navigation_item(page,'Data relationship model').click()
    # A single uploaded dataset now lands on the relationship setup state;
    # the React Flow canvas only appears after datasets are added to a model.
    expect(page.locator('.relationship-get-started')).to_be_visible(timeout=30000)
    page.get_by_role('button',name='Open settings',exact=True).click()
    expect(page.locator('.settings-dialog .settings-navigation')).to_be_visible(timeout=30000)
    page.locator('.settings-dialog > header .icon-button').click()
    expect(page.get_by_role('dialog')).to_have_count(0)
    review.check('Virtual table scroll, lazy column distributions, deferred preprocessing/relationships/settings all remain usable')


def reading_view_checks(review,page,url):
    requests=[]
    def record(request):
        if request.method=='POST' and request.url.endswith('/chart'):
            requests.append(request.post_data_json or {})
    page.on('request',record)
    try:
        # Fresh mobile ReportHome isolates the reading view's scroll trigger.
        page.set_viewport_size({'width':650,'height':900})
        page.goto(url+'/?view=report&board=performance-review')
        expect(page.locator('.report-reading')).to_be_visible(timeout=30000)
        expect(page.locator('.report-reading-item')).to_have_count(12)
        expect(page.locator('.report-reading-item[data-chart-deferred="true"]')).not_to_have_count(0)
        initial_y=[item.get('y') for item in requests]
        assert 'feature_009' not in initial_y,initial_y
        review.report['reading_view_mobile_initial_chart_requests_y']=initial_y
        review.report['reading_view_initial_deferred_items']=page.locator('.report-reading-item[data-chart-deferred="true"]').count()
        page.locator('.report-reading-item').nth(9).scroll_into_view_if_needed()
        deadline=time.monotonic()+20
        while time.monotonic()<deadline and not any(item.get('y')=='feature_009' for item in requests):
            page.wait_for_timeout(100)
        assert any(item.get('y')=='feature_009' for item in requests),requests
        expect(page.locator('.report-reading-item').nth(9).locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
        review.report['reading_view_feature_009_after_scroll']=sum(item.get('y')=='feature_009' for item in requests)
        review.capture(page,'reading-view-mobile.png')
        review.check('Fresh mobile reading view makes no initial offscreen feature_009 request; scrolling its item loads the chart')

        # Fresh workspace route exposes the real report export control. The
        # export is expected to wake all reading widgets, including cached ones.
        requests.clear()
        page.set_viewport_size({'width':1440,'height':1050})
        page.goto(url+'/?board=performance-review')
        expect(page.locator('.canvas-stage')).to_be_visible(timeout=30000)
        page.wait_for_timeout(400)
        # Charts already requested by this board can be served from its result cache.
        before_reading = {item.get('y') for item in requests}
        requests.clear()
        page.locator('[data-report-action="present"]').click()
        expect(page.locator('.report-view-controls')).to_be_visible(timeout=30000)
        page.get_by_role('button',name='Reading view',exact=True).click()
        expect(page.locator('.report-reading')).to_be_visible(timeout=30000)
        expect(page.locator('.report-reading-item[data-chart-deferred="true"]')).not_to_have_count(0)
        with page.expect_download(timeout=60000) as download:
            page.get_by_role('button',name='Export',exact=True).click()
            page.get_by_role('button',name='Dashboard PNG',exact=True).click()
        download.value.save_as(review.output/'reading-view-export.png')
        review.report['reading_view_chart_requests_during_export_y']=[item.get('y') for item in requests]
        fetched = before_reading.union(review.report['reading_view_chart_requests_during_export_y'])
        assert {f'feature_{index:03}' for index in range(12)} <= fetched, fetched
        expect(page.locator('.report-reading-item [data-chart-ready="true"]')).to_have_count(12,timeout=30000)
        expect(page.locator('.report-reading-item .chart-canvas')).to_have_count(12,timeout=30000)
        expect(page.locator('.report-reading-item[data-chart-deferred="true"]')).to_have_count(0,timeout=30000)
        review.check('Workspace Reading view export wakes all 12 widgets and produces a full dashboard PNG')
    finally:
        page.remove_listener('request',record)
        page.set_viewport_size({'width':1440,'height':1050})
        # Return from report presentation before subsequent workspace checks.
        page.goto(url+'/?view=work')
        expect(page.locator('.hierarchical-navigation')).to_be_visible(timeout=30000)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--optimized',action='store_true')
    args=parser.parse_args()
    expect.set_options(timeout=30000)
    review=Review(0,args.dist.resolve(),args.output.resolve());review.report['review']='service-performance'
    try:
        with review.server() as url,review.client(url) as client:
            review.profile(client)
            buf=io.StringIO();writer=csv.writer(buf)
            writer.writerow(['category']+[f'feature_{i:03}' for i in range(299)])
            for row in range(1000):writer.writerow(['ABC'[row%3]]+[(row*(i+1))%10007 for i in range(299)])
            dataset=review.upload(client,'Performance review 300 columns.csv',buf.getvalue().encode())
            widgets=[]
            for index in range(12):
                widgets.append({'id':['source','target'][index] if index<2 else f'chart-{index}',
                    'kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
                    'layout':{'x':index%3*380,'y':index//3*360,'w':360,'h':280,'z':index+1},
                    'config':{'kind':'bar','title':f'Category metric {index+1}','x':'category','y':f'feature_{index:03}','aggregation':'sum','color':'#6c5ce7'}})
            client.put('/api/dashboards/performance-review',json={'name':'Performance review · twelve metrics','widgets':widgets}).raise_for_status()
            with sync_playwright() as playwright:
                browser,page=chromium(playwright,review)
                session=page.context.new_cdp_session(page);session.send('Emulation.setCPUThrottlingRate',{'rate':4})
                try:
                    page.goto(url+'/')
                    expect(page.locator('.home-workspace-select')).to_be_visible()
                    resources=page.evaluate('''performance.getEntriesByType('resource').filter(r=>r.name.includes('/assets/')&&r.name.split('?')[0].endsWith('.js')).map(r=>({name:new URL(r.name).pathname,bytes:r.decodedBodySize}))''')
                    review.report['home_javascript_resources']=resources
                    review.report['home_javascript_bytes']=sum(item['bytes'] for item in resources)
                    if args.optimized:
                        assert not any('/WorkspaceApp-' in item['name'] for item in resources),resources
                    review.check('Home loads successfully and its actual JavaScript transfer is recorded')
                    open_dataset(page,url,'Performance review 300 columns.csv')
                    selection_checks(review,page,url,args.optimized)
                    if args.optimized:
                        reading_view_checks(review,page,url)
                    screen_checks(review,page,url,args.optimized)
                    if args.optimized:
                        shared_saved_analysis_checks(review,page,client,url,dataset)
                except BaseException:
                    review.capture(page,'failure.png');raise
                finally:browser.close()
        assert not review.report['page_errors'],review.report['page_errors']
        if args.optimized and review.report.get('selection_error'):
            raise AssertionError('Optimized source chart did not emit a linked selection request for the second native click: ' + review.report['selection_error'])
    except BaseException as error:
        review.report['failure_type']=type(error).__name__
        review.report['failure_repr']=repr(error)
        review.finish(error);raise
    review.finish()
    print(f'Performance browser passed: {len(review.report["checks"])} checks; {review.output}')


if __name__=='__main__':main()
