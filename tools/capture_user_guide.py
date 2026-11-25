from browser_navigation import navigation_item
from browser_inputs import open_node_properties, select_value
"""Capture the real Korean UI using synthetic data in a disposable local catalog.
Run after npm run build --prefix frontend. No external model or mail is used.
"""
import base64, csv, io, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/images/guide'
URL='http://127.0.0.1:18089'

def run():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for month in range(1,13):
        for region_index,region in enumerate(['수도권','충청','영남','호남']):
            for channel_index,channel in enumerate(['온라인','직영','파트너']):
                for order in range(10):
                    sales=round((55+month*4+region_index*5+channel_index*8+order*2)*(1.14 if month>=10 else 1),1)
                    rows.append([f'2026-{month:02d}-01',f'{month:02d}월',region,channel,sales,round(sales*(.22+channel_index*.025),1)])
    buffer=io.StringIO();writer=csv.writer(buffer,lineterminator="\n");writer.writerow(['날짜','월','지역','채널','매출','이익']);writer.writerows(rows)
    data=buffer.getvalue().encode('utf-8-sig')
    (ROOT/'docs/product/examples/sales-demo.csv').write_bytes(data)
    with tempfile.TemporaryDirectory(prefix='prism-guide-') as directory:
        env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':directory,'PRISM_STATIC_DIR':str(ROOT/'frontend/dist'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
        with open(Path(directory)/'server.log','w') as log:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--host','127.0.0.1','--port','18089'],env=env,stdout=log,stderr=log)
            try:
                with httpx.Client(base_url=URL,trust_env=False,timeout=60) as client:
                    for _ in range(150):
                        if process.poll() is not None:raise RuntimeError('Disposable API failed to start')
                        try:
                            if client.get('/api/ready').is_success:break
                        except httpx.HTTPError:pass
                        time.sleep(.1)
                    else:raise RuntimeError('API readiness timed out')
                    profile=client.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',timezone='Asia/Seoul',auto_recommend=False)
                    response=client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']});response.raise_for_status()
                    response=client.post('/api/datasets',files={'file':('sales-demo.csv',data,'text/csv')});response.raise_for_status();dataset=response.json()['id']
                    config=dict(kind='bar',title='',x='지역',y='매출',group='',size='',aggregation='sum',bins=15,color='#6c5ce7',filter_column='',filter_op='contains',filter_value='')
                    widgets=[]
                    def add(identifier,kind,title,x,y,w,h,**extra):
                        widgets.append(dict(id=identifier,kind=kind,datasetId=dataset,config=dict(config,title=title),placed=True,layout=dict(x=x,y=y,w=w,h=h,z=len(widgets)+1),**extra))
                    total=sum(r[4] for r in rows);profit=sum(r[5] for r in rows)
                    for i,(title,value) in enumerate([('누적 매출',f'{total:,.1f}'),('누적 이익',f'{profit:,.1f}'),('거래 건수',f'{len(rows):,}')]):
                        add(f'kpi-{i}','markdown',title,i*480,0,464,125,content=f'### {title}\n# {value}\n합성 거래 · {"단위: 건" if i==2 else "금액 단위: 백만원"}')
                    for i,(kind,x,y,title) in enumerate([('line','날짜','매출','월별 매출 추이'),('bar','지역','매출','지역별 매출 비교'),('donut','채널','매출','채널별 매출 구성'),('area','날짜','이익','월별 이익 추이')]):
                        add(f'chart-{i}','chart',title,(i%3)*480,145+(i//3)*320,464,300)
                        widgets[-1]['config'].update(kind=kind,x=x,y=y)
                        if x=='날짜': widgets[-1]['config'].update(time_unit='month',time_zone='Asia/Seoul')
                    add('table','table','거래 상세',480,465,624,300,tableColumns=['월','지역','채널','매출','이익'])
                    add('note','markdown','보고 기준',1120,465,304,300,content='## 보고 기준\n- 2026년 1~12월\n- 합성 거래 1,440건\n- 금액: 백만원\n\n차트나 표를 선택해 같은 데이터셋을 함께 필터링하세요.')
                    response=client.put('/api/dashboards/guide-demo',json={'name':'2026 매출 분석 · 사용자 가이드','widgets':widgets});response.raise_for_status()
                capture(dataset)
            finally:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()

def capture(dataset):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader'])
        try:
            page=browser.new_page(locale='ko-KR',viewport={'width':1600,'height':1080},device_scale_factor=1)
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            def snap(name,targets=()):
                page.wait_for_timeout(650)
                page.evaluate('document.fonts.ready')
                for number,locator in enumerate(targets,1):
                    box=locator.bounding_box()
                    if not box:raise AssertionError(f'{name}: missing callout {number}')
                    page.evaluate('''({box,number})=>{const node=document.createElement('div');node.className='guide-callout';Object.assign(node.style,{position:'absolute',left:Math.max(3,box.x+scrollX-8)+'px',top:Math.max(3,box.y+scrollY-12)+'px',width:'30px',height:'30px',borderRadius:'50%',background:'#075fb8',color:'white',border:'2px solid white',boxShadow:'0 1px 6px #0006',font:'bold 16px/26px sans-serif',textAlign:'center',zIndex:2147483647,pointerEvents:'none'});node.textContent=number;document.body.appendChild(node)}''',{'box':box,'number':number})
                page.screenshot(path=str(OUT/f'{name}.png'),full_page=False)
                page.evaluate("document.querySelectorAll('.guide-callout').forEach(e=>e.remove())")
                print('Captured',name,flush=True)
            def go(name):
                navigation_item(page,name).click();page.wait_for_timeout(500)
            page.goto(URL+'/?view=work&workspace=local&board=guide-demo');page.get_by_role('button',name='보고 보기',exact=True).wait_for()
            # Row navigation must leave the last virtualized row and column reachable.
            widget=page.locator('.dashboard-table-widget')
            scroller=widget.locator('.virtual-table')
            expect(widget.get_by_role('grid')).to_have_attribute('aria-rowcount','1441')
            for compact in [False,True]:
                if compact:
                    widget.evaluate('(n)=>n.style.height="180px"')
                    widget.get_by_role('button',name='행 이동',exact=True).click()
                scroller.evaluate('(n)=>{n.scrollLeft=n.scrollWidth;n.scrollTop=n.scrollHeight}')
                expect(scroller.locator('tbody tr[aria-rowindex="1441"] td[aria-colindex="6"]')).not_to_have_text('…',timeout=15000)
                expect(scroller.locator('tbody tr[aria-rowindex="1441"] td[aria-colindex="6"]')).to_be_attached()
                widget.evaluate('(n)=>n.scrollTop=n.scrollHeight')
                assert scroller.evaluate('(n)=>{const r=n.getBoundingClientRect(),p=n.closest(".dashboard-table-widget").getBoundingClientRect();return r.bottom<=p.bottom+1 && r.top>=p.top && n.offsetWidth-n.clientWidth>=12 && n.offsetHeight-n.clientHeight>=12}')
                assert scroller.get_by_role('gridcell').count()<150
            widget.evaluate('(n)=>{n.style.removeProperty("height");n.scrollTop=0}')
            widget.get_by_role('button',name='행 이동',exact=True).click()
            scroller.evaluate('(n)=>{n.scrollLeft=0;n.scrollTop=0}')
            page.evaluate('window.scrollTo(0,0)')
            snap('01-workspace',[page.get_by_role('navigation',name='기능 메뉴'),page.locator('.dashboard-toolbar-compact'),page.locator('.canvas-stage')])
            page.get_by_role('button',name='보고 보기',exact=True).click()
            page.wait_for_function("document.querySelectorAll('.chart-canvas canvas').length>=4")
            snap('08-report')
            page.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))")
            snap('08-report-dark')
            page.evaluate("document.documentElement.dataset.theme='light';window.dispatchEvent(new Event('prism-theme-change'))")
            page.keyboard.press('Escape')
            region_widget=page.locator('.dashboard-widget').filter(has=page.get_by_role('heading',name='지역별 매출 비교',exact=True))
            region_widget.get_by_role('button',name='항목 선택',exact=True).click()
            region_widget.get_by_role('combobox').select_option('0')
            expect(widget.get_by_role('grid')).to_have_attribute('aria-rowcount','361')
            page.get_by_role('button',name='보고 보기',exact=True).click()
            snap('12-linked-filter')
            page.keyboard.press('Escape')
            page.get_by_role('button',name='전체 초기화',exact=True).click()
            page.get_by_role('button',name='차트 편집',exact=True).first.click()
            snap('07-widget-editor',[page.get_by_role('dialog')]);page.keyboard.press('Escape')
            page.get_by_role('button',name='대시보드 더보기',exact=True).click()
            page.get_by_role('menuitem',name='이 대시보드 예약',exact=True).click()
            snap('09-schedule',[page.get_by_label('발송할 대시보드',exact=True)]);page.keyboard.press('Escape')
            go('데이터 관리')
            page.get_by_role('button',name='원천 삭제',exact=True).click()
            expect(page.get_by_role('dialog',name='데이터셋 삭제',exact=True)).to_be_visible()
            expect(page.get_by_role('dialog',name='데이터셋 삭제',exact=True)).to_contain_text('참조 대시보드')
            snap('16-dataset-delete')
            page.get_by_role('dialog',name='데이터셋 삭제',exact=True).get_by_role('button',name='취소',exact=True).click()
            go('데이터 탐색')
            snap('02-data',[page.get_by_role('tablist',name='데이터 탐색'),page.locator('.dataset-viewport')])
            page.locator('.dataset-viewport').get_by_role('button',name='지역 필터',exact=True).click()
            snap('03-filter',[page.get_by_role('dialog')]);page.keyboard.press('Escape')
            go('차트 빌더')
            page.get_by_label('차트 제목',exact=True).fill('지역별 매출 비교')
            category=page.get_by_role('combobox',name='범주',exact=True)
            select_value(category,'지역')
            category.click()
            page.keyboard.insert_text('매')
            expect(page.locator('.search-select-popup').get_by_role('option',name='# 매출',exact=True)).to_be_visible()
            snap('17-column-search')
            page.keyboard.press('Escape')
            page.locator('.config-panel:visible').scroll_into_view_if_needed()
            snap('04-chart',[page.get_by_label('차트 제목',exact=True),page.get_by_role('button',name='대시보드로 보내기',exact=True)])
            go('기술통계·분포')
            page.get_by_role('checkbox',name='매출',exact=True).check()
            page.get_by_role('checkbox',name='이익',exact=True).check()
            page.get_by_role('button',name='분석 실행',exact=True).click()
            page.locator('.analysis-meta').wait_for(timeout=30000)
            page.locator('.analysis-results').evaluate('(e)=>e.scrollIntoView({block:"start"})')
            snap('05-analysis',[page.get_by_role('button',name='분석 실행',exact=True),page.locator('.analysis-results')])
            go('통계검정')

            page.locator('.method-picker:visible .picker-options button').filter(has=page.get_by_text('대응 t 검정',exact=True)).click()
            page.get_by_role('checkbox',name='이익',exact=True).uncheck()
            expect(page.locator('.analysis-preflight .error-banner').first).to_be_visible(timeout=15000)
            expect(page.get_by_role('button',name='분석 실행',exact=True)).to_be_disabled()
            page.locator('.config-panel').scroll_into_view_if_needed()
            page.locator('.config-panel').evaluate('(n)=>n.scrollTop=n.scrollHeight')
            snap('15-analysis-input-check',[page.locator('.analysis-preflight')])

            go('데이터 연결·준비')
            select_value(page.get_by_label('전처리 원본 데이터셋',exact=True),dataset)
            page.get_by_role('complementary',name='전처리 노드').get_by_role('button',name='계산 컬럼',exact=True).click()
            node_settings=page.get_by_role('dialog',name='노드 설정',exact=True)
            node_settings.get_by_label('결과 컬럼 이름',exact=True).fill('비용')
            page.get_by_label('계산 수식 · 직접 편집 가능',exact=True).fill('col("매출") - col("이익")')
            open_node_properties(node_settings);node_settings.get_by_label('출력 데이터셋 이름 (비우면 중간 노드)',exact=True).fill('비용을 추가한 매출 데이터')
            node_settings.screenshot(path=str(OUT/'06-settings.png'))
            node_settings.get_by_role('button',name='설정 적용',exact=True).click()
            page.locator('.dag-panel').scroll_into_view_if_needed()
            page.get_by_role('button',name='자동 정렬',exact=True).click()
            page.get_by_role('button',name='전체 보기',exact=True).click()
            page.wait_for_timeout(800)
            expect(page.locator('.react-flow__node')).to_have_count(3)
            # Capture the viewport, avoiding element-capture scroll/compositor races in React Flow.
            page.locator('.dag-panel').evaluate('(e)=>e.scrollIntoView({block:"center"})')
            page.get_by_role('button',name='전체 보기',exact=True).click()
            page.wait_for_timeout(1000)
            for node in page.locator('.react-flow__node').all():
                expect(node).to_be_visible()
                expect(node).to_be_in_viewport()
            # DOM visibility alone does not prove that transformed layers reached the PNG.
            boxes=page.locator('.react-flow__node').evaluate_all('(nodes)=>nodes.map(n=>n.getBoundingClientRect().toJSON())')
            for attempt in range(4):
                png=page.screenshot(full_page=False)
                painted=page.evaluate('''async ({image,boxes})=>{
                    const img=new Image();img.src=image;await img.decode();
                    const canvas=document.createElement('canvas');canvas.width=img.width;canvas.height=img.height;
                    const ctx=canvas.getContext('2d');ctx.drawImage(img,0,0);
                    return boxes.every(b=>{
                        const pixels=ctx.getImageData(Math.floor(b.x),Math.floor(b.y),Math.ceil(b.width),Math.ceil(b.height)).data;
                        let colored=0;
                        for(let i=0;i<pixels.length;i+=4){
                            const r=pixels[i],g=pixels[i+1],blue=pixels[i+2];
                            if(Math.max(r,g,blue)-Math.min(r,g,blue)>60 && r<120 && (g>70 || blue>100))colored++;
                        }
                        return colored>30;
                    });
                }''',{'image':'data:image/png;base64,'+base64.b64encode(png).decode(),'boxes':boxes})
                if painted:
                    (OUT/'06-graph.png').write_bytes(png)
                    break
                page.wait_for_timeout(350)
            else:
                Path('/tmp/prism-workflow-failed.png').write_bytes(png)
                print('Workflow capture boxes:',boxes,flush=True)
                raise AssertionError('Workflow nodes are absent from screenshot; refusing to replace guide image')
            print('Captured preparation graph and settings',flush=True)
            page.get_by_role('button',name='설정 열기',exact=True).click()
            snap('10-profile',[page.get_by_role('dialog')])
            page.locator('.settings-dialog nav').get_by_role('button',name='AI 모델 설정',exact=True).click()
            expect(page.get_by_role('dialog')).to_have_count(1)
            expect(page.locator('.settings-content .agent-models-form')).to_be_visible()
            snap('13-ai-model-settings',[page.locator('.settings-dialog nav button[aria-current=page]'),page.locator('.agent-models-form')])
            page.evaluate("document.documentElement.dataset.theme='dark'")
            snap('13-ai-model-settings-dark')
            page.set_viewport_size({'width':390,'height':844})
            snap('14-ai-model-settings-mobile')
            page.set_viewport_size({'width':1600,'height':1080})
            page.evaluate("document.documentElement.dataset.theme='light'")
            page.get_by_role('button',name='설정 닫기',exact=True).click()
            expect(page.get_by_role('dialog')).to_have_count(0)
            go('차트 빌더')
            page.get_by_role('button',name='AI 에이전트',exact=True).first.click()
            snap('11-agent',[page.get_by_role('complementary',name='AI 에이전트',exact=True)])
            page.keyboard.press('Escape')
            assert not errors,errors
            (OUT/'capture.json').write_text(json.dumps({'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'locale':'ko','theme':'light; report dark','viewport':[1600,1080],'data':'synthetic 1440 rows; actual local API','annotations':'numbered DOM overlays for documentation only','page_errors':errors},ensure_ascii=False,indent=2)+'\n')
        finally:browser.close()

if __name__=='__main__':run()
