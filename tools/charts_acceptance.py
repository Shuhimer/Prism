from browser_inputs import select_value
"""Real API + browser acceptance and reproducible chart guide screenshots."""
import argparse,io,json,os,shutil,subprocess,sys,tempfile,time
from datetime import datetime,timedelta,timezone
from pathlib import Path
import httpx
import polars as pl
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from tests.support.charts import spec
from app.charts import ChartKind
from typing import get_args
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'.tools/acceptance/charts')
parser.add_argument('--port',type=int,default=18091)
args=parser.parse_args()
OUT=args.output;OUT.mkdir(parents=True,exist_ok=True)
URL=f'http://127.0.0.1:{args.port}'
with tempfile.TemporaryDirectory(prefix='prism-charts-') as directory:
    env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':directory,'PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    with open(Path(directory)/'api.log','w') as log:
        process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--host','127.0.0.1','--port',str(args.port)],env=env,stdout=log,stderr=log)
        try:
            with httpx.Client(base_url=URL,trust_env=False,timeout=60) as client:
                for _ in range(150):
                    try:
                        if client.get('/api/ready').is_success:break
                    except httpx.HTTPError:pass
                    time.sleep(.1)
                else:raise RuntimeError('API did not start')
                profile=client.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False)
                client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
                start=datetime(2025,1,1,tzinfo=timezone.utc);n=1440
                rows=[dict(time=start+timedelta(hours=i),category=['Product A','Product B','Product C'][i%3],region=['East','West','North','South'][i%4],value=100+(i*17%89)+(i//24)*2,other=80+(i*13%101),low=80+(i*17%89)+(i//24)*2,high=125+(i*17%89)+(i//24)*2,longitude=float(i*7%340-170),latitude=float(i*11%150-75)) for i in range(n)]
                stream=io.BytesIO();pl.DataFrame(rows).write_parquet(stream)
                response=client.post('/api/datasets',files={'file':('synthetic-chart-guide.parquet',stream.getvalue())});response.raise_for_status();dataset=response.json()['id']
                all_kinds=list(get_args(ChartKind));boards=[]
                for batch in range(0,len(all_kinds),6):
                    kinds=all_kinds[batch:batch+6];widgets=[]
                    for i,kind in enumerate(kinds):
                        config={**spec(kind),'title':kind.replace('_',' ').title(),'color':['#6c5ce7','#38b9a0','#68a6f1'][i%3]}
                        if kind in ['multi_line','stacked_area','interval','combo']:
                            config.update(x='time',time_unit='day',time_zone='Asia/Seoul',aggregation='mean')
                        result=client.post(f'/api/datasets/{dataset}/chart',json=config);result.raise_for_status();assert result.json()['data']
                        widgets.append(dict(id=f'chart-{kind}',kind='chart',datasetId=dataset,config=config,placed=True,layout=dict(x=(i%3)*480,y=(i//3)*420,w=464,h=400,z=i+1)))
                    board=f'charts-{batch//6}';boards.append(board)
                    client.put(f'/api/dashboards/{board}',json={'name':'Chart gallery · 1,440 synthetic observations','widgets':widgets}).raise_for_status()
                # Full population semantics and persisted editing parameters.
                temporal=next(b for b in client.get('/api/dashboards').json() if b['id']=='charts-3')
                assert any(w['config'].get('time_zone')=='Asia/Seoul' for w in temporal['widgets'])
            with sync_playwright() as pw:
                browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=shutil.which('chromium'),args=['--disable-gpu'])
                page=browser.new_page(viewport={'width':1700,'height':1150},locale='ko-KR')
                errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                for i,board in enumerate(boards):
                    page.goto(URL+f'/?board={board}')
                    page.get_by_role('button',name='보고 보기',exact=True).wait_for()
                    page.get_by_role('button',name='보고 보기',exact=True).click()
                    expect(page.locator('.chart-canvas')).to_have_count(min(6,34-i*6),timeout=30000)
                    page.wait_for_timeout(700)
                    assert page.locator('.inline-error').count()==0
                    page.screenshot(path=str(OUT/f'gallery-{i+1}.png'))
                page.goto(URL+'/?board=charts-3')
                page.get_by_role('button',name='보고 보기',exact=True).wait_for()
                page.wait_for_function("document.querySelectorAll('.chart-canvas canvas').length>=6")
                page.get_by_role('button',name='차트 편집',exact=True).first.click()
                dialog=page.get_by_role('dialog')
                # Batch 3 first item is stacked_area, using a typed time X.
                expect(dialog.get_by_label('시간 집계',exact=True)).to_have_value('day')
                select_value(dialog.get_by_label('시간 집계',exact=True),'week')
                dialog.get_by_label('시간대 (IANA)',exact=True).fill('America/New_York')
                page.wait_for_timeout(1000)
                expect(dialog.locator('.chart-canvas')).to_have_count(1)
                assert dialog.locator('.inline-error').count()==0
                page.screenshot(path=str(OUT/'time-editor.png'))
                dialog.get_by_role('button',name='저장',exact=True).click()
                expect(dialog).to_have_count(0)
                page.locator('[data-widget-id=chart-stacked_area]').get_by_role('button',name='항목 선택',exact=True).click()
                with page.expect_response(lambda r: '/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='multi_line' and bool(r.request.post_data_json.get('cross_filters'))) as linked:
                    select_value(page.get_by_label('Stacked Area 연동 항목',exact=True),'0')
                assert 0<linked.value.json()['source_rows']<n
                conditions=linked.value.request.post_data_json['cross_filters']
                assert any(c.get('column')=='time' and c.get('upper_inclusive') is False for c in conditions)
                with page.expect_response(lambda r: '/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='multi_line' and not r.request.post_data_json.get('cross_filters')) as cleared:
                    select_value(page.get_by_label('Stacked Area 연동 항목',exact=True),'')
                assert cleared.value.json()['source_rows']==n
                page.get_by_role('button',name='다크 테마',exact=True).click()
                expect(page.locator('html')).to_have_attribute('data-theme','dark')
                page.get_by_role('button',name='보고 보기',exact=True).click()
                page.wait_for_timeout(700)
                page.screenshot(path=str(OUT/'gallery-dark.png'))
                page.goto(URL+'/?board=charts-0')
                page.get_by_role('button',name='차트 편집',exact=True).nth(5).click()
                full_dialog=page.get_by_role('dialog')
                full_dialog.get_by_label('점 표시 범위',exact=True).select_option('full')
                expect(full_dialog.locator('.chart-canvas canvas').first).to_be_visible()
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT/'scatter-full-editor.png'))
                page.keyboard.press('Escape')
                assert not errors,errors
                browser.close()
            print('PASS: 34 chart API/render cases, time parameter popup editing, board persistence, light/dark screenshots, no browser errors.')
        finally:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
