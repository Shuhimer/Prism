"""Real API + Chromium acceptance for every current chart kind and guide screenshots."""
from browser_inputs import select_value
from browser_dashboard import wait_for_report_charts
from browser_runtime import local_api
import argparse,io,json,os,shutil,sys,tempfile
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
parser.add_argument('--port',type=int,default=0,help='Loopback port (default: allocated by the OS)')
args=parser.parse_args()
OUT=args.output;OUT.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='prism-charts-') as directory:
    env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':directory,'PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    with open(Path(directory)/'api.log','w') as log:
        with local_api(env, log, port=args.port) as URL:
            with httpx.Client(base_url=URL,trust_env=False,timeout=60) as client:
                profile=client.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False)
                client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
                start=datetime(2025,1,1,tzinfo=timezone.utc);n=1440
                rows=[dict(time=start+timedelta(hours=i),finish=start+timedelta(hours=i+2),open=100+(i*17%89)+(i//24)*2,close=105+(i*17%89)+(i//24)*2,category=['Product A','Product B','Product C'][i%3],region=['East','West','North','South'][i%4],value=100+(i*17%89)+(i//24)*2,other=80+(i*13%101),low=80+(i*17%89)+(i//24)*2,high=125+(i*17%89)+(i//24)*2,longitude=float(i*7%340-170),latitude=float(i*11%150-75)) for i in range(n)]
                stream=io.BytesIO();pl.DataFrame(rows).write_parquet(stream)
                response=client.post('/api/datasets',files={'file':('synthetic-chart-guide.parquet',stream.getvalue())});response.raise_for_status();dataset=response.json()['id']
                # Forest preserves supplied intervals without thinning and has a 500-row limit.
                forest_stream=io.BytesIO();pl.DataFrame(rows[:120]).write_parquet(forest_stream)
                response=client.post('/api/datasets',files={'file':('reported-intervals.parquet',forest_stream.getvalue())});response.raise_for_status();forest_dataset=response.json()['id']
                all_kinds=list(get_args(ChartKind));boards=[];board_kinds={}
                for batch in range(0,len(all_kinds),6):
                    kinds=all_kinds[batch:batch+6];widgets=[]
                    for i,kind in enumerate(kinds):
                        config={**spec(kind),'title':kind.replace('_',' ').title(),'color':['#6c5ce7','#38b9a0','#68a6f1'][i%3]}
                        if kind=='gantt':config.update(y='finish')
                        if kind=='candlestick':config.update(y='open',secondary_y='close')
                        if kind in ['multi_line','stacked_area','interval','combo']:
                            config.update(x='time',time_unit='day',time_zone='Asia/Seoul',aggregation='mean')
                        chart_dataset=forest_dataset if kind=='forest' else dataset
                        result=client.post(f'/api/datasets/{chart_dataset}/chart',json=config)
                        assert result.is_success, (kind,result.status_code,result.text)
                        assert result.json()['data'],kind
                        if kind=='multi_line':assert result.json()['source_rows']==n
                        widgets.append(dict(id=f'chart-{kind}',kind='chart',datasetId=chart_dataset,config=config,placed=True,layout=dict(x=(i%3)*480,y=(i//3)*420,w=464,h=400,z=i+1)))
                    board=f'charts-{batch//6}';boards.append(board);board_kinds[board]=kinds
                    client.put(f'/api/dashboards/{board}',json={'name':'Chart gallery · 1,440 synthetic observations','widgets':widgets}).raise_for_status()
                # Full population semantics and persisted editing parameters.
                temporal_board=next(board for board,kinds in board_kinds.items() if 'stacked_area' in kinds)
                temporal=next(b for b in client.get('/api/dashboards').json() if b['id']==temporal_board)
                assert any(w['config'].get('time_zone')=='Asia/Seoul' for w in temporal['widgets'])
            with sync_playwright() as pw:
                browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=shutil.which('chromium'),args=['--disable-gpu'])
                page=browser.new_page(viewport={'width':1700,'height':1150},locale='ko-KR')
                errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                for i,board in enumerate(boards):
                    page.goto(URL+f'/?board={board}')
                    page.get_by_role('button',name='보고 보기',exact=True).wait_for()
                    page.get_by_role('button',name='보고 보기',exact=True).click()
                    expect(page.locator('.chart-canvas')).to_have_count(len(board_kinds[board]),timeout=30000)
                    for kind in board_kinds[board]:
                        chart=page.locator(f'[data-widget-id=chart-{kind}] .chart-canvas')
                        chart.scroll_into_view_if_needed()
                        expect(chart).to_be_visible()
                        expect(chart.locator('canvas').first).to_be_visible(timeout=30000)
                        # A mounted canvas alone can be blank or contain only a status message.
                        # Require visible colored chart marks after lazy activation and rendering.
                        page.wait_for_function('''kind => {
                            const host=document.querySelector(`[data-widget-id="chart-${kind}"] .chart-canvas`);
                            if(!host || host.dataset.chartDeferred || host.getAttribute('aria-busy')==='true')return false;
                            return [...host.querySelectorAll('canvas')].some(canvas=>{
                                if(canvas.width<100 || canvas.height<100)return false;
                                const context=canvas.getContext('2d');if(!context)return false;
                                const pixels=context.getImageData(0,0,canvas.width,canvas.height).data;
                                let marks=0;
                                for(let p=0;p<pixels.length;p+=16){
                                    if(pixels[p+3]>100 && Math.max(pixels[p],pixels[p+1],pixels[p+2])-Math.min(pixels[p],pixels[p+1],pixels[p+2])>25)marks++;
                                }
                                return marks>30;
                            });
                        }''',arg=kind,timeout=30000)
                    assert page.locator('.inline-error').count()==0
                    page.screenshot(path=str(OUT/f'gallery-{i+1}.png'),full_page=True)
                page.goto(URL+f'/?board={temporal_board}')
                page.get_by_role('button',name='보고 보기',exact=True).wait_for()
                page.wait_for_function("document.querySelectorAll('.chart-canvas canvas').length>=6")
                page.locator('[data-widget-id=chart-stacked_area]').get_by_role('button',name='차트 편집',exact=True).click()
                dialog=page.get_by_role('dialog')
                # Address the chart by kind so catalog ordering cannot change the interaction target.
                expect(dialog.get_by_label('시간 집계',exact=True)).to_have_value('day')
                select_value(dialog.get_by_label('시간 집계',exact=True),'week')
                with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.method=='POST'
                                          and r.request.post_data_json.get('time_unit')=='week'
                                          and r.request.post_data_json.get('time_zone')=='America/New_York') as edited:
                    dialog.get_by_label('시간대 (IANA)',exact=True).fill('America/New_York')
                assert edited.value.ok, edited.value.text()
                expect(dialog.locator('.chart-canvas[data-chart-ready="true"]')).to_have_count(1)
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
                peer=page.locator('[data-widget-id=chart-multi_line]')
                expect(peer.locator('.widget-status')).to_contain_text('연동 필터 적용')
                # Clearing can restore the cached full-population result without a new request.
                select_value(page.get_by_label('Stacked Area 연동 항목',exact=True),'')
                expect(page.locator('.dashboard-widget.has-selection')).to_have_count(0)
                expect(peer.locator('.widget-status')).to_have_count(0)
                expect(peer.locator('.chart-canvas canvas').first).to_be_visible()
                saved=page.request.get(URL+'/api/dashboards')
                assert saved.ok
                saved_board=next(board for board in saved.json() if board['id']==temporal_board)
                saved_chart=next(widget for widget in saved_board['widgets'] if widget['id']=='chart-stacked_area')
                assert saved_chart['config']['time_unit']=='week'
                assert saved_chart['config']['time_zone']=='America/New_York'
                page.get_by_role('button',name='다크 테마',exact=True).click()
                expect(page.locator('html')).to_have_attribute('data-theme','dark')
                page.get_by_role('button',name='보고 보기',exact=True).click()
                wait_for_report_charts(page, len(board_kinds[temporal_board]))
                page.screenshot(path=str(OUT/'gallery-dark.png'),animations='disabled')
                page.goto(URL+'/?board=charts-0')
                page.locator('[data-widget-id=chart-scatter]').get_by_role('button',name='차트 편집',exact=True).click()
                full_dialog=page.get_by_role('dialog')
                with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.method=='POST'
                                          and r.request.post_data_json.get('kind')=='scatter'
                                          and r.request.post_data_json.get('point_mode')=='full') as full:
                    select_value(full_dialog.get_by_label('점 표시 범위',exact=True),'full')
                assert full.value.ok, full.value.text()
                expect(full_dialog.locator('.chart-canvas[data-chart-ready="true"]')).to_be_visible()
                page.screenshot(path=str(OUT/'scatter-full-editor.png'))
                page.keyboard.press('Escape')
                assert not errors,errors
                browser.close()
            print(f'PASS: {len(all_kinds)} chart API/Chromium render cases across {len(boards)} galleries, time parameter popup editing, linked filtering, board persistence, full-point editing, light/dark screenshots, no browser errors.')
