"""Focused fresh UI latency captures for before/after service reviews.

The analysis-delay case pauses the real browser request before forwarding it to
the disposable API. It does not synthesize an API response or job result.
"""
import argparse
import csv
import hashlib
import io
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from chart_analysis_review.runtime import Review, chromium
from browser_navigation import navigation_item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--delay-seconds', type=float, default=4.0)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    review = Review(0, args.dist.resolve(), out)
    review.report.update(review='focused-latency', source='built frontend + live backend source',
                         artificial_delay={'seconds': args.delay_seconds,
                           'mechanism': 'browser request held before forwarding real analysis POST'})
    try:
        with review.server() as url, review.client(url) as client:
            review.profile(client)
            buf = io.StringIO()
            writer = csv.writer(buf)
            feature_names=[f'feature_{i:03}' for i in range(297)]
            writer.writerow(['x', 'y', 'group', *feature_names])
            for i in range(1000):
                writer.writerow([i % 101, (i * 7) % 211, 'ABC'[i % 3], *((i * (j + 1)) % 10007 for j in range(len(feature_names)))])
            dataset = review.upload(client, 'Latency fixture 1000x300.csv', buf.getvalue().encode())
            with sync_playwright() as pw:
                browser, page = chromium(pw, review)
                page.set_viewport_size({'width': 1440, 'height': 1000})
                review.report['viewport']={'width':1440,'height':1000}
                timings, resources, api = [], [], []
                page.on('request', lambda r: api.append({'method': r.method, 'url': r.url.split(url)[-1], 'body':(r.post_data_json if r.method=='POST' and r.url.endswith('/chart') else None),'start_ms': round((time.perf_counter()-started)*1000, 1)}) if '/api/' in r.url else None)
                page.on('response', lambda r: next((x.update(response_ms=round((time.perf_counter()-started)*1000, 1), status=r.status) for x in reversed(api) if x.get('url') == r.url.split(url)[-1] and 'response_ms' not in x), None) if '/api/' in r.url else None)
                started = time.perf_counter()
                page.goto(url + '/', wait_until='domcontentloaded')
                expect(page.locator('.home-workspace-select')).to_be_visible(timeout=30000)
                timings.append({'event': 'home_useful_content', 'ms': round((time.perf_counter()-started)*1000, 1)})
                resources = page.evaluate("performance.getEntriesByType('resource').filter(r=>r.name.includes('/assets/')&&r.name.endsWith('.js')).map(r=>({path:new URL(r.name).pathname,bytes:r.decodedBodySize}))")
                page.screenshot(path=str(out / 'home.png'))
                # Representative navigation round trips, measured three times.
                for label, menu, ready in [
                    ('management', 'Data management', '.management-detail h3'),
                    ('explore', 'Explore data', '.virtual-table'),
                    ('preparation', 'Data preprocessing', '.react-flow__node'),
                    ('relationships', 'Data relationship model', '.react-flow'),
                ]:
                    values = []
                    for _ in range(3):
                        t = time.perf_counter()
                        page.goto(url + '/?view=work', wait_until='domcontentloaded')
                        expect(page.locator('.hierarchical-navigation')).to_be_visible(timeout=30000)
                        navigation_item(page, menu).click()
                        expect(page.locator(ready)).to_be_visible(timeout=30000)
                        if label == 'explore':
                            page.wait_for_function("""() => {const cell=document.querySelector('.virtual-table tbody td[data-cell-row="0"][data-cell-column="0"]');const value=cell?.textContent?.trim();return !!value&&value!=='…'&&value!=='...' }""",timeout=60000)
                        elif label == 'relationships':
                            try:
                                page.wait_for_function("""() => {const root=document.querySelector('.relationship-model');if(!root)return false;const working=[...root.querySelectorAll('[role="status"]')].some(e=>e.textContent.trim()==='Working…');return !working&&!!root.querySelector('.relationship-toolbar')&&!!root.querySelector('.relationship-canvas')}""",timeout=60000)
                            except BaseException:
                                page.screenshot(path=str(out/'relationships-readiness-timeout.png'))
                                review.report['relationship_readiness_dom']=page.evaluate("""()=>{const root=document.querySelector('.relationship-model');return {status:[...(root?.querySelectorAll('[role="status"]')||[])].map(e=>e.textContent),buttons:[...(root?.querySelectorAll('button')||[])].map(e=>({text:e.textContent.trim(),disabled:e.disabled})),canvas:!!root?.querySelector('.relationship-canvas'),toolbar:!!root?.querySelector('.relationship-toolbar')}}""")
                                review.report['timings']=timings
                                review.report['api_requests']=api
                                raise
                        values.append(round((time.perf_counter()-t)*1000, 1))
                    timings.append({'event': 'nav_' + label, 'samples_ms': values})
                    review.report['timings']=timings
                    review.report['api_requests']=api
                    page.screenshot(path=str(out / f'{label}.png'))
                # Open a fresh dashboard with twelve chart objects to exercise a
                # genuinely full dashboard surface; all API calls remain real.
                widgets=[]
                for i in range(12):
                    widgets.append({'id':f'chart-{i}', 'kind':'chart', 'datasetId':dataset,
                      'placed':True,'showTitle':True,
                      'layout':{'x':(i%3)*380,'y':(i//3)*300,'w':360,'h':280,'z':i+1},
                      'config':{'kind':'bar','title':f'Metric {i+1}','x':'group','y':feature_names[i],'aggregation':'sum','color':'#6c5ce7'}})
                client.put('/api/dashboards/latency-review', json={'name':'Latency review · twelve charts','widgets':widgets}).raise_for_status()
                t=time.perf_counter(); page.goto(url+'/?board=latency-review',wait_until='domcontentloaded')
                # The first viewport intentionally leaves the lower row deferred.
                # Fit the canvas to activate all widgets, then verify that the
                # complete dashboard is ready before recording/exporting it.
                expect(page.locator('.canvas-stage .canvas-item')).to_have_count(12,timeout=30000)
                page.get_by_label('The whole widget.', exact=True).click()
                try:
                    expect(page.locator('.canvas-item-content[data-chart-deferred="true"]')).to_have_count(0,timeout=30000)
                    expect(page.locator('.canvas-stage .chart-canvas')).to_have_count(12,timeout=30000)
                    expect(page.locator('.canvas-stage .chart-canvas[data-chart-ready="true"]').first).to_be_visible(timeout=60000)
                    first_ready_ms=round((time.perf_counter()-t)*1000,1)
                    expect(page.locator('.canvas-stage .chart-canvas[data-chart-ready="true"]')).to_have_count(12,timeout=60000)
                except BaseException:
                    page.screenshot(path=str(out/'dashboard-readiness-failure.png'))
                    review.report['dashboard_readiness_dom']=page.evaluate("""()=>{const stage=document.querySelector('.canvas-stage');const s=stage?.getBoundingClientRect();return {stage:s&&{left:s.left,top:s.top,right:s.right,bottom:s.bottom,width:s.width,height:s.height},world:stage?.querySelector('.canvas-world')?.getAttribute('style'),items:[...(stage?.querySelectorAll('.canvas-item')||[])].map(e=>{const r=e.getBoundingClientRect(),c=e.querySelector('.chart-canvas');return {id:e.getAttribute('data-widget-id'),deferred:e.querySelector('.canvas-item-content')?.getAttribute('data-chart-deferred'),chart:!!c,chartReady:c?.dataset.chartReady,left:r.left,top:r.top,right:r.right,bottom:r.bottom,text:e.innerText.slice(0,120)}})}}""")
                    review.report['api_requests']=api
                    review.report['timings']=timings
                    raise
                bounds=page.locator('.canvas-stage').evaluate("stage=>{const s=stage.getBoundingClientRect();const items=[...stage.querySelectorAll('.canvas-item')].map(e=>{const r=e.getBoundingClientRect();return {id:e.getAttribute('data-widget-id'),left:r.left,top:r.top,right:r.right,bottom:r.bottom}});return {stage:{left:s.left,top:s.top,right:s.right,bottom:s.bottom,width:s.width,height:s.height},items,allContained:items.length===12&&items.every(r=>r.left>=s.left-1&&r.top>=s.top-1&&r.right<=s.right+1&&r.bottom<=s.bottom+1)}}")
                if not bounds['allContained']:
                    raise AssertionError(f'Fit all left one or more cards outside stage bounds: {bounds}')
                timings.append({'event':'dashboard_first_chart_ready_after_navigation_and_fit','ms':first_ready_ms})
                timings.append({'event':'dashboard_12_chart_ready_after_navigation_and_fit','ms':round((time.perf_counter()-t)*1000,1)})
                review.report['fit_all_bounds']=bounds
                with page.expect_download(timeout=60000) as download:
                    page.get_by_role('button',name='Export',exact=True).click()
                    page.get_by_role('button',name='Dashboard PNG',exact=True).click()
                download.value.save_as(out/'dashboard-12.png')
                # Capture the pending-analysis UI while delaying the real POST.
                page.goto(url+'/?view=work',wait_until='domcontentloaded')
                expect(page.locator('.hierarchical-navigation')).to_be_visible(timeout=30000)
                page.locator('.dataset-list button').filter(has_text='Latency fixture 1000x300.csv').click()
                navigation_item(page, 'Statistical tests').click()
                run=page.get_by_role('button',name='Run analysis',exact=True)
                # A lightweight descriptive case is already selected by default;
                # fixture readiness is explicit in case the selected screen differs.
                expect(run).to_be_visible(timeout=30000)
                delayed=[]
                def hold_analysis(route):
                    if '/analysis?background=true' in route.request.url:
                        delayed.append({'started_at':time.perf_counter()})
                        time.sleep(args.delay_seconds)
                    route.continue_()
                page.route('**/api/datasets/*/analysis*',hold_analysis)
                analysis_started=time.perf_counter()
                run.click()
                page.wait_for_timeout(500)
                page.screenshot(path=str(out/'analysis-delayed-pending.png'))
                delayed[0]['snapshot_after_ms']=round((time.perf_counter()-analysis_started)*1000,1) if delayed else None
                page.unroute('**/api/datasets/*/analysis*',hold_analysis)
                # `.analysis-results` is a persistent container even while the
                # spinner is active. Wait for the completed-run badge so this
                # duration is action-to-result, not action-to-wrapper-visible.
                expect(page.locator('.analysis-results .analysis-progress')).to_have_count(0,timeout=60000)
                expect(page.locator('.analysis-results .badge')).to_be_visible(timeout=30000)
                timings.append({'event':'analysis_full_interaction_with_delayed_POST','configured_delay_ms':round(args.delay_seconds*1000), 'observed_ms':round((time.perf_counter()-analysis_started)*1000,1)})
                if page.locator('.analysis-results').is_visible(): page.screenshot(path=str(out/'analysis-result.png'))
                page.get_by_role('button',name='Open settings',exact=True).click()
                expect(page.get_by_role('dialog',name='Settings',exact=True)).to_be_visible(timeout=30000)
                page.screenshot(path=str(out/'settings.png'))
                page.set_viewport_size({'width':390,'height':844})
                page.screenshot(path=str(out/'settings-mobile.png'))
                # Layout-only AI dock smoke: no prompt submission or provider call.
                page.set_viewport_size({'width':1440,'height':1000})
                page.goto(url+'/?view=work',wait_until='domcontentloaded')
                expect(page.locator('.hierarchical-navigation')).to_be_visible(timeout=30000)
                page.get_by_role('button',name='AI agent',exact=True).click()
                page.wait_for_timeout(250)
                dock = page.locator('.agent-host-slot')
                expect(dock).to_be_visible(timeout=10000)
                dock_box = dock.evaluate("e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}}")
                main_box = page.locator('.workspace-body').evaluate("e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}}")
                if dock_box['x'] < main_box['right'] and main_box['x'] < dock_box['right']:
                    raise AssertionError(f'AI dock overlaps workbench horizontally: main={main_box}, dock={dock_box}')
                page.screenshot(path=str(out/'ai-dock-open.png'))
                page.get_by_role('button',name='AI agent',exact=True).click()
                review.report['ai_dock_layout_smoke']={'open_button_toggled':True,'main_box':main_box,'dock_box':dock_box,'horizontal_overlap':False,'prompt_submitted':False}
                for path in out.glob('*.png'):
                    data=path.read_bytes()
                    review.report['screenshots_sha256'][path.name]=hashlib.sha256(data).hexdigest()
                review.report.update(timings=timings, javascript_resources=resources,
                                     javascript_bytes=sum(x['bytes'] for x in resources),
                                     api_requests=api, analysis_delay=delayed)
                browser.close()
        review.finish()
    except BaseException as error:
        review.finish(error)
        raise
    print(f'Focused latency review complete: {out}')


if __name__ == '__main__':
    main()
