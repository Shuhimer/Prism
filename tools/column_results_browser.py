"""Real-API acceptance for one comparison table and one selected column plot."""
import argparse,csv,io,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
import httpx
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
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
                    for method in ['normality','qq']:
                        response=client.post(f'/api/datasets/{dataset}/analysis?background=true',json={'method':method,'features':list(frame.columns)});response.raise_for_status();job=response.json()
                        for _ in range(200):
                            job=client.get('/api/jobs/'+job['id']).json()
                            if job['status'] in ['succeeded','failed']:break
                            time.sleep(.1)
                        assert job['status']=='succeeded',job
                        assert [r['status'] for r in job['result']['analysis']['column_results']]==['succeeded']*3+['failed' if method=='normality' else 'succeeded']
                        jobs[method]=job
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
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
                        with page.expect_download() as download:
                            area.get_by_role('button',name=L('Export column comparison CSV'),exact=True).click()
                        download.value.save_as(str(args.output/'comparison.csv'))
                        rows=list(csv.DictReader((args.output/'comparison.csv').open(encoding='utf-8-sig')))
                        assert len(rows)==4 and rows[-1]['status']=='failed' and 'p-value (Holm)' in rows[0]
                        area.locator('[data-column-view-button=column]').click()
                        select_value(area.get_by_role('combobox',name=L('Result column'),exact=True),'3')
                        expect(area.locator('.column-analysis-selected p[role=status]')).to_be_visible()
                        area.locator('[data-column-view-button=comparison]').click()
                        page.locator('.analysis-result-actions select').select_option('table')
                        page.locator('.analysis-result-actions').get_by_role('button',name=L('대시보드로 보내기'),exact=True).click()
                        def saved_widgets(expected):
                            for _ in range(100):
                                boards=page.request.get(url+'/api/dashboards').json()
                                found=next((b for b in boards if len([w for w in b['widgets'] if w.get('runId') in [j['id'] for j in jobs.values()]])>=expected),None)
                                if found:return found
                                page.wait_for_timeout(100)
                            raise AssertionError('Saved widgets were not persisted')
                        board=saved_widgets(1)
                        widget=next(w for w in board['widgets'] if w.get('runId')==jobs['normality']['id'])
                        assert widget['view']=='table' and widget['tableIndex']==0 and widget.get('columnIndex') is None
                        if page.locator('.toast button').is_visible():page.locator('.toast button').click()
                        if page.locator('.journey-action .icon-button').is_visible():page.locator('.journey-action .icon-button').click()
                        restore('qq')
                        expect(area.locator('.chart-canvas')).to_have_count(1)
                        select_value(area.get_by_role('combobox',name=L('Result column'),exact=True),'1')
                        expect(area.locator('.chart-canvas')).to_have_count(1)
                        chart=area.locator('.column-result-plot .chart-canvas')
                        expect(chart).to_be_visible()
                        assert area.locator('.column-result-reading .result-interpretation').count()==1
                        bounds=chart.bounding_box()
                        assert bounds['y']>=60 and bounds['y']+bounds['height']<=900, f'Q-Q plot must fit the initial desktop viewport: {bounds}'
                        assert bounds['width']>=500 and bounds['height']>=280, f'Q-Q plot must retain useful size: {bounds}'
                        page.screenshot(path=str(args.output/'02-selected-qq.png'))
                        page.set_viewport_size({'width':780,'height':900})
                        page.wait_for_timeout(150)
                        reading=area.locator('.column-result-reading').bounding_box()
                        narrow_chart=chart.bounding_box()
                        assert narrow_chart['y']>reading['y']+reading['height']-1, 'Narrow column result must stack its chart below the reading'
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Column result caused horizontal overflow'
                        page.screenshot(path=str(args.output/'02b-selected-qq-narrow.png'))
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
                        assert not errors,errors
                        (args.output/'result.json').write_text(json.dumps({'page_errors':errors,'columns':4,'failed_columns':1,'comparison_tables':1,'simultaneous_plots':1,'csv_rows':len(rows),'comparison_table_index':0,'saved_plot_column_index':1,'desktop_plot_bounds':bounds,'narrow_layout_stacks':True},indent=2))
                        print('PASS: normality single comparison, Holm+failure rows, CSV, selected QQ, saved summary table and selected plot, no page errors')
                    except Exception:page.screenshot(path=str(args.output/'failure.png'),full_page=True);raise
                    finally:browser.close()
            finally:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()

if __name__=='__main__':main()
