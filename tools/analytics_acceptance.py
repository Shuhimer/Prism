from browser_inputs import select_value
"""Disposable real API/browser checks for classification, tuning, scenarios and boards."""
import argparse,csv,io,json,os,shutil,subprocess,sys,tempfile,time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'.tools/acceptance/analytics')
parser.add_argument('--surface',action='store_true')
parser.add_argument('--navigation',action='store_true')
args=parser.parse_args()
OUT=args.output
URL='http://127.0.0.1:18090'
OUT.mkdir(parents=True,exist_ok=True)
SURFACE=args.surface
NAVIGATION=args.navigation
with tempfile.TemporaryDirectory(prefix='prism-analytics-') as directory:
    env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':directory,'PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    with open(Path(directory)/'api.log','w') as log:
        process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--host','127.0.0.1','--port','18090'],env=env,stdout=log,stderr=log)
        try:
            with httpx.Client(base_url=URL,trust_env=False) as client:
                for _ in range(150):
                    try:
                        if client.get('/api/ready').is_success:break
                    except httpx.HTTPError:pass
                    time.sleep(.1)
                else:raise RuntimeError('API readiness failed')
                profile=client.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False)
                client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
                buffer=io.StringIO();writer=csv.writer(buffer,lineterminator='\n');writer.writerow(['usage','visits','renewal'])
                for i in range(400):
                    usage=(i*17%101)/10;visits=i*11%31
                    writer.writerow([usage,visits,'renew' if usage+visits/10>6 else 'leave'])
                response=client.post('/api/datasets',files={'file':('synthetic-retention.csv',buffer.getvalue().encode(),'text/csv')});response.raise_for_status()
                dataset=response.json()['id']
                widgets=[]
                def add(identifier,kind,title,x,y,w,h,**extra):
                    widgets.append(dict(id=identifier,kind=kind,datasetId=dataset,config=dict(kind='bar',title=title,x='renewal',y='usage',aggregation='mean',bins=15,color='#6c5ce7'),placed=True,layout=dict(x=x,y=y,w=w,h=h,z=len(widgets)+1),**extra))
                for i,(title,value) in enumerate([('분석 표본','400건'),('독립변수','usage · visits'),('평가 방법','층화 홀드아웃 25%')]):
                    add(f'kpi-{i}','markdown',title,i*480,0,464,125,content=f'### {title}\n# {value}\n합성 데이터 · 운영 성과 아님')
                for i,(kind,x,y,title) in enumerate([('bar','renewal','usage','갱신 여부별 평균 이용량'),('scatter','usage','visits','이용량과 방문 횟수'),('histogram','usage','usage','이용량 분포')]):
                    add(f'chart-{i}','chart',title,i*480,145,464,420)
                    widgets[-1]['config'].update(kind=kind,x=x,y=y)
                add('table','table','분석 원본',0,585,464,350,tableColumns=['usage','visits','renewal'])
                add('note','markdown','해석 기준',1120,585,304,350,content='## 예측 해석\n합성 고객 400건의 분류 예제입니다.\n\n시뮬레이션은 저장된 모델의 예측이며 인과 효과가 아닙니다. 대시보드 필터로 재학습하지 않습니다.')
                client.put('/api/dashboards/analytics-guide',json={'name':'예측 모델과 시뮬레이션 · 합성 데이터','widgets':widgets}).raise_for_status()
            with sync_playwright() as pw:
                browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=shutil.which('chromium'),args=['--disable-gpu'])
                page=browser.new_page(locale='ko-KR',viewport={'width':1600,'height':1100})
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(URL+'/?board=analytics-guide')
                if page.locator('.analysis-navigation').get_attribute('open') is None:page.locator('.analysis-navigation summary').click()
                page.locator('.sidebar nav').get_by_role('button',name='회귀·분류',exact=True).click()
                page.locator('.method-picker summary').click()
                page.get_by_role('button',name='Logistic classification',exact=False).click()
                select_value(page.get_by_label('Class target',exact=True),'renewal')
                page.get_by_role('checkbox',name='usage',exact=True).check();page.get_by_role('checkbox',name='visits',exact=True).check()
                page.get_by_text('Model parameters and evaluation',exact=True).click()
                page.get_by_role('checkbox',name='Enable bounded cross-validation search',exact=True).check()
                page.get_by_label('CV folds',exact=True).fill('2');page.get_by_label('Maximum candidates',exact=True).fill('2')
                page.get_by_label('Maximum iterations',exact=True).fill('200')
                page.get_by_role('button',name='분석 실행',exact=True).click()
                page.get_by_role('heading',name='Prediction simulation',exact=True).wait_for(timeout=30000)
                if NAVIGATION:
                    # The same analysis survives navigation to another task screen.
                    page.locator('.sidebar nav').get_by_role('button',name='데이터 탐색',exact=True).click()
                    page.locator('.workspace-context').get_by_role('button',name='분석',exact=True).click()
                    expect(page.get_by_role('heading',name='Prediction simulation',exact=True)).to_be_visible()
                    page.locator('.sidebar nav').get_by_role('button',name='통계검정',exact=True).click()
                    page.locator('.method-picker summary').click()
                    expect(page.get_by_role('button',name='Logistic classification',exact=False)).to_have_count(0)
                    page.locator('.method-picker summary').click()
                    page.locator('.sidebar nav').get_by_role('button',name='분석 이력·비교',exact=True).click()
                    page.get_by_role('button',name='분석 열기',exact=True).first.click()
                    expect(page.locator('.sidebar nav').get_by_role('button',name='회귀·분류',exact=True)).to_have_attribute('aria-current','page')
                    expect(page.get_by_role('heading',name='Prediction simulation',exact=True)).to_be_visible()
                    page.get_by_role('button',name='AI 에이전트',exact=True).click()
                    page.locator('.agent-settings>summary').click()
                    page.locator('.agent-context summary').click()
                    context=json.loads(page.locator('.agent-context pre').inner_text())
                    assert context['analysis_category']=='prediction'
                    assert context['navigation_path']==['분석','회귀·분류']
                    page.keyboard.press('Escape')
                    page.screenshot(path=str(OUT/'navigation-analysis.png'))
                    page.get_by_role('button',name='다크 테마',exact=True).click()
                    expect(page.locator('html')).to_have_attribute('data-theme','dark')
                    page.wait_for_timeout(300) # allow theme transitions to settle
                    page.screenshot(path=str(OUT/'navigation-dark.png'))
                    page.get_by_role('button',name='다크 테마',exact=True).click()
                    page.set_viewport_size({'width':390,'height':844})
                    page.get_by_role('button',name='메뉴 열기',exact=True).click()
                    expect(page.locator('.sidebar.open')).to_be_visible()
                    page.locator('.sidebar nav').get_by_role('button',name='분석 이력·비교',exact=True).click()
                    expect(page.locator('.sidebar.open')).to_have_count(0)
                    page.get_by_role('button',name='분석 열기',exact=True).first.click()
                    expect(page.get_by_role('heading',name='Prediction simulation',exact=True)).to_be_visible()
                    page.set_viewport_size({'width':1600,'height':1100})

                if not SURFACE:
                    page.locator('.analysis-results').evaluate('(e)=>e.scrollIntoView({block:"start"})')
                    page.screenshot(path=str(OUT/'classification.png'),full_page=False)
                scenario=page.locator('section').filter(has=page.get_by_role('heading',name='Prediction simulation',exact=True))
                scenario.get_by_label('usage',exact=True).fill('8')
                if SURFACE:
                    scenario.get_by_role('checkbox',name='Vary two predictors together',exact=True).check()
                    select_value(scenario.get_by_label('Probability class',exact=True),'renew')
                    scenario.get_by_label('X lower',exact=True).fill('-1')
                scenario.get_by_role('button',name='Compare predictions',exact=True).click()
                expect(scenario.get_by_text('Scenario',exact=False).first).to_be_visible()
                if SURFACE:
                    expect(scenario.locator('.response-surface rect')).to_have_count(121)
                    expect(scenario.get_by_text('Dashed cells include inputs outside the training range.',exact=True)).to_be_visible()
                    scenario.locator('.response-surface').screenshot(path=str(OUT/'surface-heatmap.png'))
                    scenario.get_by_role('button',name='3D response surface',exact=True).click()
                    expect(scenario.locator('.response-surface polygon')).to_have_count(100)
                    scenario.get_by_label('Rotation',exact=True).fill('55')
                    scenario.locator('.response-surface').screenshot(path=str(OUT/'surface-3d.png'))
                else:
                    expect(scenario.locator('.chart-canvas canvas').first).to_be_visible()
                    scenario.screenshot(path=str(OUT/'simulation.png'))
                scenario.get_by_role('button',name='Save scenario to dashboard',exact=True).click()
                page.get_by_role('button',name='대시보드에서 배치',exact=True).wait_for(timeout=30000)
                page.get_by_role('button',name='대시보드에서 배치',exact=True).click()
                card=page.locator('.shelf-card').filter(has_text='Saved scenario').first
                with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method=='PUT' and r.status==200):
                    card.get_by_role('button',name='배치',exact=True).click()
                expect(card.get_by_text('배치됨',exact=True)).to_be_visible()
                with httpx.Client(base_url=URL,trust_env=False) as client:
                    board=next(b for b in client.get('/api/dashboards').json() if b['id']=='analytics-guide')
                    for widget in board['widgets']:
                        if widget.get('kind')=='analysis':widget['layout']=dict(x=480,y=585,w=624,h=730 if SURFACE else 350,z=9)
                    client.put('/api/dashboards/analytics-guide',json=board).raise_for_status()
                page.reload()
                expect(page.locator('.canvas-item')).to_have_count(9)
                if SURFACE:
                    expect(page.locator('.canvas-item .response-surface polygon')).to_have_count(100)
                    expect(page.locator('.canvas-item').get_by_label('Rotation',exact=True)).to_have_value('55')
                else:expect(page.locator('.canvas-item').get_by_text('scenario',exact=True)).to_be_visible(timeout=15000)
                page.get_by_role('button',name='보고 보기',exact=True).click()
                expect(page.locator('.chart-canvas:visible')).to_have_count(3)
                expect(page.get_by_text('데이터를 준비하고 있습니다…',exact=True)).to_have_count(0)
                for chart in page.locator('.chart-canvas:visible').all():expect(chart.locator('canvas').first).to_be_visible()
                page.wait_for_timeout(700) # finish chart entrance animation before documentation capture
                page.screenshot(path=str(OUT/('surface-dashboard.png' if SURFACE else 'scenario-dashboard.png')),full_page=True)
                assert not errors,errors
                print('PASS: real classification/tuning; probability sensitivity; save scenario; place and reload board; zero browser errors')
                browser.close()
        finally:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
