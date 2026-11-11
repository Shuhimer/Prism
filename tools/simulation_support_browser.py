"""Disposable real-API/browser acceptance for joint-input simulation diagnostics."""
import argparse, io, json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright, expect
from browser_inputs import select_value
ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('/tmp/prism-joint-support-ui'))
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    labels=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
    with tempfile.TemporaryDirectory(prefix='prism-joint-support-') as folder:
        work=Path(folder);shutil.copytree(ROOT/'frontend/dist',work/'dist')
        listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen()
        url=f'http://127.0.0.1:{listener.getsockname()[1]}'
        env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(work/'data'),'PRISM_STATIC_DIR':str(work/'dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
        with (args.output/'api.log').open('w') as log:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(listener.fileno())],env=env,pass_fds=(listener.fileno(),),stdout=log,stderr=log)
            listener.close()
            try:
                with httpx.Client(base_url=url,trust_env=False,timeout=60) as client:
                    for _ in range(200):
                        try:
                            if client.get('/api/ready').is_success:break
                        except httpx.HTTPError:pass
                        time.sleep(.1)
                    else:raise RuntimeError('Disposable API failed to start')
                    profile=client.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,default_page='statistics')
                    client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
                    rng=np.random.default_rng(14);a=rng.normal(size=600);b=2*a+rng.normal(scale=.01,size=600)
                    raw=pd.DataFrame({'a':a,'b':b,'target':a+b,**{f'predictor_{i:02}':rng.normal(size=600) for i in range(18)}}).to_csv(index=False).encode()
                    response=client.post('/api/datasets',files={'file':('Joint input fixture.csv',raw)});response.raise_for_status();dataset=response.json()['id']
                    config={'method':'ridge','features':['a','b'],'target':'target','observation_unit':'independent'}
                    def execute(spec):
                        response=client.post(f'/api/datasets/{dataset}/analysis?background=true',json=spec);response.raise_for_status();job=response.json()
                        for _ in range(200):
                            job=client.get('/api/jobs/'+job['id']).json()
                            if job['status'] in ['succeeded','failed']:break
                            time.sleep(.1)
                        assert job['status']=='succeeded',job
                        return job
                    wide_job=execute({**config,'features':['a','b']+[f'predictor_{i:02}' for i in range(18)]})
                    job=execute(config)
                    scenario={'values':{'a':1.,'b':-2.},'surface':{'x':'a','y':'b','x_lower':-1,'x_upper':1,'y_lower':-2,'y_upper':2,'points':11}}
                    saved=execute({**config,'scenario_run_id':job['id'],'scenario':scenario})
                    cells=saved['result']['analysis']['plot']['surface']['cells'];assert any(c['support_status']=='outside' for c in cells)
                    widgets=[{'id':'support-'+str(i),'kind':'analysis','datasetId':dataset,'runId':saved['id'],'view':view,'tableIndex':1,'placed':True,'layout':{'x':i*680,'y':0,'w':660,'h':740,'z':i+1},'config':{'kind':'bar','title':title,'x':'a','y':'b'}} for i,(view,title) in enumerate([('plot','입력 조합의 민감도'),('table','시나리오 예측과 입력 근거')])]
                    client.put('/api/dashboards/joint-support',json={'name':'Joint-input diagnostic · 600 source rows / 450 training rows','widgets':widgets}).raise_for_status()
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
                    page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR')
                    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                    try:
                        page.goto(url+'/?view=work')
                        page.locator('#library-data-tab').click()
                        page.locator('.dataset-list button').filter(has_text='Joint input fixture').click()
                        page.locator('summary[title='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']').click()
                        page.locator('select[aria-label='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']').select_option(job['id'])
                        panel=page.locator('section').filter(has=page.get_by_role('heading',name=L('Prediction simulation'),exact=True)).last
                        expect(panel).to_be_visible()
                        expect(panel.locator('.scenario-metrics')).to_be_visible(timeout=20000)
                        select_value(panel.get_by_role('combobox',name=L('Add simulation variable'),exact=True),'b')
                        expect(panel.get_by_role('checkbox',name=L('Auto update'),exact=True)).to_be_checked()
                        panel.get_by_label('a '+L('Slider'),exact=True).fill('0.25')
                        expect(panel.get_by_label('a',exact=True)).to_have_value('0.25')
                        expect(panel.get_by_text(L('Prediction is up to date.'),exact=True)).to_be_visible(timeout=20000)
                        panel.get_by_role('checkbox',name=L('Auto update'),exact=True).uncheck()
                        panel.get_by_label('a',exact=True).fill('')
                        expect(panel.get_by_role('button',name=L('Compare predictions'),exact=True)).to_be_disabled()
                        expect(panel.get_by_text(L('Enter a valid number for each predictor.'),exact=True)).to_be_visible()
                        expect(panel.locator('input[type=range]')).to_have_count(2)
                        panel.get_by_label('a',exact=True).fill('1');panel.get_by_label('b',exact=True).fill('-2')
                        panel.get_by_role('button',name=L('Compare predictions'),exact=True).click()
                        expect(panel.locator('summary').filter(has_text=L('Outside joint-input summary'))).to_be_visible()
                        panel.locator('summary').filter(has_text=L('Outside joint-input summary')).click()
                        panel.locator('.analysis-evaluation').screenshot(path=str(args.output/'01-main-scenario.png'))
                        panel.get_by_label('a '+L('Slider'),exact=True).fill('0.5')
                        expect(panel.get_by_label('a',exact=True)).to_have_value('0.5')
                        expect(panel.get_by_role('button',name=L('Save scenario to dashboard'),exact=True)).to_be_disabled()
                        expect(panel.locator('.scenario-preview .chart-canvas')).to_be_visible()
                        panel.get_by_role('button',name=L('Compare predictions'),exact=True).click()
                        expect(panel.get_by_role('button',name=L('Save scenario to dashboard'),exact=True)).to_be_enabled()
                        panel.locator('.analysis-evaluation summary').click()
                        panel.screenshot(path=str(args.output/'05-compact-sliders.png'))
                        for width in [780,390,1600]:
                            page.set_viewport_size({'width':width,'height':1100})
                            # Chart/table sizes update after ResizeObserver and
                            # chart-render frames. Check the settled viewport,
                            # then verify that the document itself cannot pan.
                            page.evaluate('''async()=>{await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))}''')
                            page.wait_for_function('document.documentElement.scrollWidth<=innerWidth+1',timeout=3000)
                            page.evaluate('scrollTo(10000,0)')
                            page.wait_for_timeout(100)
                            assert page.evaluate('scrollX===0')
                            page.evaluate('scrollTo(0,0)')
                        panel.get_by_label(L('Vary two predictors together'),exact=True).check()
                        panel.get_by_label('X · '+L('Lower bound'),exact=True).fill('-1');panel.get_by_label('X · '+L('Upper bound'),exact=True).fill('1')
                        panel.get_by_label('Y · '+L('Lower bound'),exact=True).fill('-2');panel.get_by_label('Y · '+L('Upper bound'),exact=True).fill('2')
                        panel.get_by_role('button',name=L('Compare predictions'),exact=True).click()
                        expect(panel.locator('.response-surface')).to_be_visible()
                        assert panel.locator('.response-surface rect[stroke="var(--text)"]').count()>0
                        panel.locator('.response-surface').screenshot(path=str(args.output/'02-grid-light.png'))
                        history_select=page.locator('select[aria-label='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']')
                        if not history_select.is_visible():page.locator('summary[title='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']').click()
                        history_select.select_option(wide_job['id'])
                        expect(panel.locator('input[type=range]')).to_have_count(1)
                        expect(panel.get_by_text(L('Prediction is up to date.'),exact=True)).to_be_visible(timeout=20000)
                        panel.screenshot(path=str(args.output/'07-variable-add.png'))
                        add=panel.get_by_role('combobox',name=L('Add simulation variable'),exact=True)
                        add.fill('target');expect(page.locator('[id='+json.dumps(add.get_attribute('aria-controls'))+'] [role=option]')).to_have_count(0);add.press('Escape')
                        for name in ['b']+[f'predictor_{i:02}' for i in range(18)]:
                            select_value(panel.get_by_role('combobox',name=L('Add simulation variable'),exact=True),name)
                        expect(panel.locator('input[type=range]')).to_have_count(20)
                        expect(panel.locator('.scenario-metrics')).to_be_visible(timeout=20000)
                        assert panel.locator('.scenario-controls').evaluate('(e)=>e.scrollHeight>e.clientHeight')
                        panel.get_by_label('predictor_17',exact=True).fill('1.23')
                        panel.get_by_role('button',name=L('Remove simulation variable')+' predictor_17',exact=True).click()
                        expect(panel.locator('input[type=range]')).to_have_count(19)
                        select_value(panel.get_by_role('combobox',name=L('Add simulation variable'),exact=True),'predictor_17')
                        assert panel.get_by_label('predictor_17',exact=True).input_value()!='1.23'
                        held=[]
                        def delay_first(route):
                            if not held:
                                response=route.fetch();held.append((route,response))
                            else:route.continue_()
                        page.route('**/analysis-runs/*/simulate',delay_first)
                        panel.get_by_label('a',exact=True).fill('0.4')
                        for _ in range(100):
                            if held:break
                            page.wait_for_timeout(50)
                        assert held,'No automatic prediction request observed'
                        panel.get_by_label('a',exact=True).fill('0.8')
                        expect(panel.get_by_text(L('Prediction is up to date.'),exact=True)).to_be_visible(timeout=20000)
                        latest=panel.locator('.scenario-metrics').inner_text()
                        try:held[0][0].fulfill(response=held[0][1])
                        except Exception:pass  # The browser may have already cancelled this request.
                        page.wait_for_timeout(300)
                        assert panel.locator('.scenario-metrics').inner_text()==latest
                        page.unroute('**/analysis-runs/*/simulate',delay_first)
                        panel.screenshot(path=str(args.output/'06-wide-controls.png'))
                        page.goto(url+'/?board=joint-support')
                        expect(page.locator('.response-surface')).to_be_visible()
                        expect(page.get_by_text(L('Input combination'),exact=True).first).to_be_visible()
                        page.screenshot(path=str(args.output/'03-dashboard-light.png'))
                        page.get_by_role('button',name=L('다크 테마'),exact=True).click()
                        expect(page.locator('html')).to_have_attribute('data-theme','dark')
                        page.screenshot(path=str(args.output/'04-dashboard-dark.png'))
                        assert not errors,errors
                        (args.output/'result.json').write_text(json.dumps({'page_errors':errors,'rows':600,'main_input_outside_individual_range':False,'joint_status':'outside','grid_cells':len(cells),'grid_outside':sum(c['support_status']=='outside' for c in cells)},indent=2))
                        print('PASS: real analysis, main joint diagnostic, 2D grid, saved dashboard, light/dark, no page errors')
                    except Exception:
                        page.screenshot(path=str(args.output/'failure.png'),full_page=True);raise
                    finally:browser.close()
            finally:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()

if __name__=='__main__':main()
