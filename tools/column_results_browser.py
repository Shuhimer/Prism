"""Real-API acceptance for one comparison table and one selected column plot."""
import argparse,csv,io,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
import httpx
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=Path('/tmp/prism-column-results-ui'));args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    labels=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
    with tempfile.TemporaryDirectory(prefix='prism-column-results-') as directory:
        work=Path(directory);shutil.copytree(ROOT/'frontend/dist',work/'dist')
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen();url=f'http://127.0.0.1:{sock.getsockname()[1]}'
        env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(work/'data'),'PRISM_STATIC_DIR':str(work/'dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
        with (args.output/'api.log').open('w') as log:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(sock.fileno())],env=env,pass_fds=(sock.fileno(),),stdout=log,stderr=log);sock.close()
            try:
                with httpx.Client(base_url=url,trust_env=False,timeout=60) as client:
                    for _ in range(200):
                        try:
                            if client.get('/api/ready').is_success:break
                        except httpx.HTTPError:pass
                        time.sleep(.1)
                    else:raise RuntimeError('API failed to start')
                    profile=client.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,default_page='statistics')
                    client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
                    rng=np.random.default_rng(41);sparse=rng.normal(size=600);sparse[:300]=np.nan
                    frame=pd.DataFrame({'normal':rng.normal(size=600),'skewed':rng.exponential(size=600),'sparse':sparse,'constant':np.ones(600)})
                    response=client.post('/api/datasets',files={'file':('Column comparison fixture.csv',frame.to_csv(index=False).encode())});response.raise_for_status();dataset=response.json()['id']
                    jobs={}
                    wide_columns=[f'measurement_{i:02d}_long_column_name_for_selection' for i in range(24)]
                    wide_frame=pd.DataFrame({name:rng.normal(size=120) for name in wide_columns})
                    wide_upload=client.post('/api/datasets',files={'file':('Wide column fixture.csv',wide_frame.to_csv(index=False).encode())});wide_upload.raise_for_status();wide_dataset=wide_upload.json()['id']
                    for method in ['normality','qq','qq_wide']:
                        response=client.post(f'/api/datasets/{wide_dataset if method=="qq_wide" else dataset}/analysis?background=true',json={'method':'qq' if method=='qq_wide' else method,'features':wide_columns if method=='qq_wide' else list(frame.columns)});response.raise_for_status();job=response.json()
                        for _ in range(200):
                            job=client.get('/api/jobs/'+job['id']).json()
                            if job['status'] in ['succeeded','failed']:break
                            time.sleep(.1)
                        assert job['status']=='succeeded',job
                        assert [r['status'] for r in job['result']['analysis']['column_results']]==(['succeeded']*24 if method=='qq_wide' else ['succeeded']*3+['failed' if method=='normality' else 'succeeded'])
                        jobs[method]=job
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
                    page=browser.new_page(viewport={'width':1440,'height':900},locale='ko-KR');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                    try:
                        page.goto(url+'/?view=work');page.locator('#library-data-tab').click();page.locator('.dataset-list button').filter(has_text='Column comparison fixture').click()
                        def restore(method):
                            navigation_item(page,'통계검정' if method=='normality' else '기술통계·분포').click()
                            page.locator('summary[title='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']').click()
                            page.locator('select[aria-label='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']').select_option(jobs[method]['id'])
                            expect(page.locator('.column-analysis-results')).to_be_visible()
                        restore('normality')
                        area=page.locator('.column-analysis-results')
                        expect(area.get_by_role('grid')).to_have_count(1)
                        assert area.evaluate('(node)=>node.getBoundingClientRect().right<=node.closest(".analysis-results").getBoundingClientRect().right'), 'Comparison overflowed the results panel'
                        expect(area.get_by_role('grid')).to_have_attribute('aria-rowcount','5')
                        expect(page.locator('.column-analysis-result')).to_have_count(0)
                        expect(area.get_by_role('columnheader',name=L('p-value (Holm)'))).to_be_visible()
                        assert area.get_by_role('gridcell').filter(has_text='…').count()==0
                        page.screenshot(path=str(args.output/'01-normality-comparison.png'))
                        # Sorting, filtering and table scroll must survive a trip to detail and back.
                        comparison=area.get_by_role('grid',name=L('Column comparison'),exact=True)
                        first_header=comparison.get_by_role('columnheader').nth(1)
                        first_header.locator('.table-sort-header').click()
                        expect(first_header).to_have_attribute('aria-sort','ascending')
                        first_header.locator('.table-column-filter').click()
                        filter_dialog=page.get_by_role('dialog',name=L('Filter and sort'),exact=True)
                        filter_dialog.get_by_label(L('Filter value'),exact=True).fill('skew')
                        filter_dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
                        filter_dialog.get_by_role('button',name=L('닫기'),exact=True).click()
                        expect(comparison).to_have_attribute('aria-rowcount','2')
                        scroller=area.locator('.column-comparison-primary .virtual-table')
                        scroller.evaluate('(node)=>node.scrollLeft=120')
                        scroll_before=scroller.evaluate('(node)=>node.scrollLeft')
                        assert scroll_before>0, 'Fixture must scroll horizontally to exercise restoration'
                        comparison.get_by_role('gridcell',name='skewed',exact=True).focus()
                        comparison.get_by_role('gridcell',name='skewed',exact=True).press('Enter')
                        expect(area.locator('.column-analysis-selected')).to_be_focused()
                        area.locator('[data-column-view-button=comparison]').click()
                        expect(first_header).to_have_attribute('aria-sort','ascending')
                        expect(comparison).to_have_attribute('aria-rowcount','2')
                        assert scroller.evaluate('(node)=>node.scrollLeft')==scroll_before, 'Comparison scroll position was lost'
                        page.screenshot(path=str(args.output/'01a-comparison-restored.png'))
                        # Clear the filter for the remaining saved-table checks.
                        area.locator('.column-comparison-primary .table-controls-trigger').click()
                        filter_dialog.get_by_role('button',name=L('Reset table view'),exact=True).click()
                        filter_dialog.get_by_role('button',name=L('닫기'),exact=True).click()
                        with page.expect_download() as download:
                            area.get_by_role('button',name=L('Export column comparison CSV'),exact=True).click()
                        download.value.save_as(str(args.output/'comparison.csv'))
                        rows=list(csv.DictReader((args.output/'comparison.csv').open(encoding='utf-8-sig')))
                        assert len(rows)==4 and rows[-1]['status']=='failed' and 'p-value (Holm)' in rows[0]
                        area.locator('[data-column-view-button=column]').click()
                        area.locator('[role=option][data-column-index="3"]').click()
                        expect(area.locator('.column-analysis-selected p[role=status]')).to_be_visible()
                        area.locator('[data-column-view-button=comparison]').click()
                        page.locator('.analysis-result-actions select').select_option('table')
                        page.locator('.analysis-result-actions').get_by_role('button',name=L('Send to dashboard'),exact=True).click()
                        def saved_widgets(expected):
                            deadline=time.monotonic()+10
                            while time.monotonic()<deadline:
                                boards=page.request.get(url+'/api/dashboards').json()
                                found=next((b for b in boards if len([w for w in b['widgets'] if w.get('runId') in [j['id'] for j in jobs.values()]])>=expected),None)
                                if found:return found
                                time.sleep(.1)  # Poll the persisted API state until the deadline.
                            raise AssertionError('Saved widgets were not persisted')
                        board=saved_widgets(1)
                        widget=next(w for w in board['widgets'] if w.get('runId')==jobs['normality']['id'])
                        assert widget['view']=='table' and widget['tableIndex']==0 and widget.get('columnIndex') is None
                        if page.locator('.toast button').is_visible():page.locator('.toast button').click()
                        if page.locator('.journey-action .icon-button').is_visible():page.locator('.journey-action .icon-button').click()
                        restore('qq')
                        expect(area.locator('.chart-canvas')).to_have_count(1)
                        expect(area.get_by_role('listbox',name=L('Result column'),exact=True)).to_be_visible()
                        page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                        page.wait_for_function('window.scrollY === 0')
                        page_scroll=page.evaluate('scrollY')
                        area.locator('[role=option][data-column-index="1"]').click()
                        expect(area.locator('[role=option][data-column-index="1"]')).to_have_attribute('aria-selected','true')
                        assert page.evaluate('scrollY')==page_scroll, 'One-click column selection moved the page'
                        expect(area.locator('.chart-canvas')).to_have_count(1)
                        chart=area.locator('.column-result-plot .chart-canvas')
                        expect(chart).to_be_visible()
                        assert area.locator('.column-result-reading .result-interpretation').count()==1
                        desktop_layouts={}
                        def resize_and_wait(width,height):
                            page.set_viewport_size({'width':width,'height':height})
                            # ResizeObserver updates ECharts on a later frame. Wait for the
                            # rendered surface to match its container before measuring it.
                            page.wait_for_function('''() => {
                                const node=document.querySelector('.column-result-plot .chart-canvas');
                                const surface=node?.firstElementChild;
                                if (!node || !surface || node.dataset.chartReady !== 'true') return false;
                                const a=node.getBoundingClientRect(), b=surface.getBoundingClientRect();
                                return a.width>0 && a.height>0 && Math.abs(a.width-b.width)<1 && Math.abs(a.height-b.height)<1;
                            }''', timeout=15000)
                        def desktop_layout(width,height):
                            resize_and_wait(width,height)
                            nav=area.locator('.column-result-toolbar')
                            reading=area.locator('.column-result-reading')
                            plot=area.locator('.column-result-plot')
                            assert nav.evaluate('(node)=>{const content=node.parentElement.querySelector(":scope>.column-result-content");return !!content&&!node.contains(content)&&!!content.querySelector(":scope>.column-result-reading")&&!!content.querySelector(":scope>.column-result-plot");}'), 'Column navigation must be independent of the right content pane'
                            boxes={name:node.bounding_box() for name,node in [('navigation',nav),('reading',reading),('plot',plot),('chart',chart)]}
                            n,r,p,c=[boxes[key] for key in ['navigation','reading','plot','chart']]
                            assert n['x']+n['width']<=min(r['x'],p['x'])+1, f'Navigation must stay left of chart and reading: {boxes}'
                            assert abs(r['x']-p['x'])<=1 and abs(r['width']-p['width'])<=1, f'Desktop reading and chart must share the right content pane: {boxes}'
                            assert r['y']+r['height']<=p['y']+1, f'Desktop interpretation must appear above the chart: {boxes}'
                            assert c['y']>=60 and c['y']+c['height']<=height+1, f'Q-Q plot must fit the initial desktop viewport: {boxes}'
                            assert c['width']>=480 and 230<=c['height']<=400, f'Q-Q plot must retain useful size: {c}'
                            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Desktop result caused horizontal overflow'
                            desktop_layouts[str(width)]=boxes
                            return boxes
                        for width,height,name in [(1440,900,'02-selected-qq.png'),(1366,768,'02a-selected-qq-laptop.png'),(1920,1080,'02d-selected-qq-wide.png')]:
                            desktop_layout(width,height)
                            page.screenshot(path=str(args.output/name))
                        bounds=desktop_layouts['1440']['chart']
                        resize_and_wait(780,900)
                        selector=area.locator('.column-result-toolbar').bounding_box()
                        reading=area.locator('.column-result-reading .result-interpretation').bounding_box()
                        narrow_chart=chart.bounding_box()
                        assert narrow_chart['y']>=selector['y']+selector['height']-1, 'Place the narrow plot below its column list'
                        assert reading['y']>=narrow_chart['y']+narrow_chart['height']-1, 'Show the plot before the longer reading on narrow screens'
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Column result caused horizontal overflow'
                        page.screenshot(path=str(args.output/'02b-selected-qq-narrow.png'))
                        resize_and_wait(390,844)
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Mobile list caused horizontal overflow'
                        expect(area.get_by_role('listbox',name=L('Result column'),exact=True)).to_be_visible()
                        page.screenshot(path=str(args.output/'02c-selected-qq-mobile.png'))
                        page.set_viewport_size({'width':1440,'height':900})
                        area.get_by_role('button',name=L('Send selected plot to dashboard'),exact=True).click()
                        board=saved_widgets(2)
                        plotted=next(w for w in board['widgets'] if w.get('runId')==jobs['qq']['id'])
                        assert plotted['columnIndex']==1 and plotted['view']=='plot'
                        widgets=[w for w in board['widgets'] if w.get('runId') in [j['id'] for j in jobs.values()]]
                        for i,w in enumerate(widgets):w.update(placed=True,layout={'x':i*720,'y':0,'w':700,'h':700,'z':i+1})
                        response=page.request.put(url+'/api/dashboards/'+board['id'],data={'name':'컬럼 비교 · 선택한 Q–Q 그림','widgets':widgets,'revision':board.get('revision',0)})
                        assert response.ok,response.text()
                        page.goto(url+'/?board='+board['id'])
                        expect(page.locator('.analysis-widget .chart-canvas')).to_have_count(1)
                        assert page.locator('.analysis-widget .chart-canvas').bounding_box()['height']>240
                        expect(page.locator('.analysis-widget [role=grid]')).to_have_attribute('aria-rowcount','5')
                        page.screenshot(path=str(args.output/'03-dashboard.png'))
                        page.goto(url+'/?view=work')
                        page.locator('#library-data-tab').click()
                        page.locator('.dataset-list button').filter(has_text='Wide column fixture').click()
                        restore('qq_wide')
                        wide_list=area.get_by_role('listbox',name=L('Result column'),exact=True)
                        expect(wide_list.get_by_role('option')).to_have_count(24)
                        wide_anchor_checks=[]
                        def anchors():
                            return {name:area.locator(selector).bounding_box() for name,selector in [('chart','.column-result-plot'),('reading','.column-result-reading')]}
                        def assert_anchors(before,label):
                            after=anchors()
                            for pane in before:
                                for axis in (['x','y','width','height'] if pane=='chart' else ['x','y','width']):
                                    assert abs(before[pane][axis]-after[pane][axis])<=1, f'{label} moved {pane} {axis}: {before} -> {after}'
                        for width,height,target in [(1120,900,12),(1366,768,5),(1440,900,17),(1920,1080,23)]:
                            desktop_layout(width,height)
                            before=anchors();position=page.evaluate('scrollY')
                            area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill(f'measurement_{target:02d}')
                            expect(wide_list.get_by_role('option')).to_have_count(1)
                            assert_anchors(before,'Filtering columns')
                            wide_list.get_by_role('option').click()
                            expect(wide_list.get_by_role('option')).to_have_attribute('aria-selected','true')
                            assert_anchors(before,'One-click selection')
                            area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill('no_column_matches_this')
                            expect(area.get_by_text(L('No matching items.'),exact=True)).to_be_visible()
                            assert_anchors(before,'Empty column search')
                            area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill('')
                            assert_anchors(before,'Clearing column search')
                            assert page.evaluate('scrollY')==position, 'Filtering or selecting moved the desktop page'
                            wide_anchor_checks.append(width)
                        resize_and_wait(1440,900)
                        assert wide_list.evaluate('(node)=>node.scrollHeight>node.clientHeight'), 'Wide list must scroll within its own pane'
                        page_scroll=page.evaluate('scrollY')
                        wide_list.get_by_role('option',selected=True).focus()
                        wide_list.get_by_role('option',selected=True).press('Home')
                        expect(wide_list.locator('[data-column-index="0"]')).to_have_attribute('aria-selected','true')
                        wide_list.get_by_role('option',selected=True).press('End')
                        expect(wide_list.locator('[data-column-index="23"]')).to_have_attribute('aria-selected','true')
                        assert wide_list.evaluate('(node)=>node.scrollTop>0'), 'Keyboard selection must scroll the list pane'
                        assert page.evaluate('scrollY')==page_scroll, 'Keyboard selection moved the page'
                        last=wide_list.locator('[data-column-index="23"]').bounding_box();pane=wide_list.bounding_box()
                        assert last['y']>=pane['y'] and last['y']+last['height']<=pane['y']+pane['height']+1
                        area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill('measurement_12')
                        expect(wide_list.get_by_role('option')).to_have_count(1)
                        wide_list.get_by_role('option').click()
                        expect(wide_list.get_by_role('option')).to_have_attribute('aria-selected','true')
                        area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill('')
                        expect(wide_list.locator('[data-column-index="12"] .column-result-option-name')).to_have_attribute('title',wide_columns[12])
                        area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill('no_column_matches_this')
                        expect(area.get_by_text(L('No matching items.'),exact=True)).to_be_visible()
                        area.get_by_role('searchbox',name=L('Search columns'),exact=True).fill('')
                        page.screenshot(path=str(args.output/'04-wide-column-list.png'))
                        page.get_by_role('button',name=L('다크 테마'),exact=True).click()
                        expect(page.locator('html')).to_have_attribute('data-theme','dark')
                        # Measure the final CSS color after the selected option's transition.
                        page.wait_for_function('''() => {
                            const selected=document.querySelector('.column-result-toolbar [role=option][aria-selected=true]');
                            if (!selected) return false;
                            getComputedStyle(selected).backgroundColor;
                            return selected.getAnimations().every(animation => animation.playState !== 'running' && animation.playState !== 'pending');
                        }''', timeout=5000)
                        selected_contrast=wide_list.get_by_role('option',selected=True).evaluate(r'''node=>{
                          const style=getComputedStyle(node),rgb=value=>value.match(/[\d.]+/g).slice(0,3).map(Number),lum=value=>rgb(value).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
                          const a=lum(style.color),b=lum(style.backgroundColor);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
                        }''')
                        assert selected_contrast>=4.5, f'Selected dark list text contrast is too low: {selected_contrast}'
                        page.screenshot(path=str(args.output/'05-wide-column-list-dark.png'))
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        assert not errors,errors
                        (args.output/'result.json').write_text(json.dumps({'page_errors':errors,'columns':4,'failed_columns':1,'comparison_tables':1,'simultaneous_plots':1,'csv_rows':len(rows),'comparison_table_index':0,'saved_plot_column_index':1,'desktop_plot_bounds':bounds,'desktop_layouts':desktop_layouts,'stable_anchor_viewports':wide_anchor_checks,'narrow_layout_stacks':True,'wide_column_count':24,'selection_clicks':1,'keyboard_pane_scroll':True,'selected_dark_text_contrast':selected_contrast},indent=2))
                        print('PASS: normality single comparison, Holm+failure rows, CSV, selected QQ, saved summary table and selected plot, no page errors')
                    except Exception:page.screenshot(path=str(args.output/'failure.png'),full_page=True);raise
                    finally:browser.close()
            finally:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()

if __name__=='__main__':main()
