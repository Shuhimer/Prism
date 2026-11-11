"""Real local-API browser regression for multi-chart selection, lazy fetches and saves."""
import io, json, shutil
from datetime import datetime, timedelta
import polars as pl
from playwright.sync_api import sync_playwright, expect
import agent_questions_browser as harness
from browser_inputs import select_value

ROOT=harness.ROOT

def run_browser(url, provider, output, rows):
    del provider
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1600,'height':1100})
        errors=[]; requests=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('request',lambda request:requests.append(request.post_data_json) if '/chart' in request.url and request.method=='POST' else None)
        profile=page.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',navigation_position='top',auto_recommend=False)
        assert page.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
        n=max(200,rows)
        frame=pl.DataFrame({'time':[datetime(2026,1,1)+timedelta(hours=i) for i in range(n)],'value':[float(i%23) for i in range(n)],'other':[float(i%17) for i in range(n)],**{f'feature_{i:02}':[float((i*j)%31) for j in range(n)] for i in range(17)}})
        buffer=io.BytesIO();frame.write_parquet(buffer)
        response=page.request.post(url+'/api/datasets',multipart={'file':{'name':'Batch browser fixture.parquet','mimeType':'application/octet-stream','buffer':buffer.getvalue()}});assert response.ok,response.text()
        dataset=response.json()
        boards=page.request.get(url+'/api/dashboards').json()
        board=boards[0] if boards else {'id':'batch-capacity-fixture','name':'Multi-chart fixture','revision':None}
        base_widgets=[{'id':f'batch-capacity-{i}','datasetId':dataset['id'],'config':{'kind':'bar','title':f'Existing {i}','x':'time','y':'value','group':'','size':'','aggregation':'sum','bins':20,'color':'#6c5ce7','filter_column':'','filter_op':'contains','filter_value':''},'wide':False,'placed':False} for i in range(79)]
        response=page.request.put(url+f"/api/dashboards/{board['id']}",data={'name':board['name'],'widgets':base_widgets,'revision':board.get('revision')});assert response.ok,response.text()
        page.goto(url+'/?view=work')
        page.locator('.navigation-top').get_by_role('button',name='시각화',exact=True).click()
        page.locator('#workspace-navigation-popup').get_by_role('button',name='차트 빌더',exact=True).click()
        search=page.get_by_label('차트 유형 검색',exact=True);search.fill('scatter');page.locator('.chart-gallery-grid button[data-chart-kind="scatter"]').click()
        select_value(page.get_by_label('X축 · 분류 / 수치 / 시간 변수',exact=True),'feature_00')
        select_value(page.get_by_label('Y축 · 측정값 / 좌표',exact=True),'feature_01')
        expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
        requests_before_batch=len(requests)
        page.get_by_role('button',name='다중 차트',exact=True).click()
        selector=page.locator('.config-panel .feature-selector');selector.get_by_role('button',name='전체 선택',exact=True).click()
        expect(selector.locator('.feature-toolbar')).to_contain_text('20 / 100');expect(page.locator('.batch-chart-card')).to_have_count(20)
        per_row=page.get_by_label('행당 차트 수',exact=True);grid=page.locator('.batch-chart-grid')
        columns=lambda:int(page.evaluate("getComputedStyle(document.querySelector('.batch-chart-grid')).gridTemplateColumns.trim().split(/\\s+/).length"))
        page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(1200)
        batch_requests=lambda:requests[requests_before_batch:]
        initial=len({request.get('x') for request in batch_requests() if request.get('x')})
        assert initial<20, f'Offscreen charts fetched early: {initial}/20'
        cards=page.locator('.batch-chart-card').all()
        for card in cards:
            card.scroll_into_view_if_needed();expect(card.locator('.chart-canvas')).to_be_visible(timeout=30000)
        final_unique=len({request.get('x') for request in batch_requests() if request.get('x')})
        assert final_unique==20,(initial,final_unique)
        requests_before_layout=len(requests);aspect_measurements={}
        for count in ('1','2','3','4'):
            select_value(per_row,count);page.wait_for_timeout(180)
            assert columns()==int(count),f'{count}-column choice did not produce {count} CSS tracks'
            card=page.locator('.batch-chart-card').first;card.scroll_into_view_if_needed()
            expect(card.locator('.batch-chart-viewport')).to_be_visible()
            expect(card.locator('.chart-canvas canvas').first).to_be_visible(timeout=15000)
            viewport=card.locator('.batch-chart-viewport').bounding_box()
            canvas=card.locator('.chart-canvas canvas').first.bounding_box()
            viewport_ratio=viewport['width']/viewport['height'];canvas_ratio=canvas['width']/canvas['height']
            assert abs(viewport_ratio-1.5)<0.025,(count,viewport)
            assert abs(canvas_ratio-1.5)<0.06,(count,canvas)
            assert abs(viewport_ratio-canvas_ratio)<0.06,(count,viewport_ratio,canvas_ratio)
            aspect_measurements[count]={'viewport':[round(viewport['width'],1),round(viewport['height'],1)],'canvas':[round(canvas['width'],1),round(canvas['height'],1)],'viewport_ratio':round(viewport_ratio,3),'canvas_ratio':round(canvas_ratio,3)}
        assert len(requests)==requests_before_layout,'Layout changes recomputed loaded charts'
        select_value(per_row,'3');assert columns()==3
        request_total=len(requests);page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(400)
        for card in cards:card.scroll_into_view_if_needed();page.wait_for_timeout(50)
        assert len(requests)==request_total,'Scrolling back refetched completed charts'
        page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(200)
        before=len(requests);page.get_by_label('차트 제목',exact=True).fill('Batch chart suite');page.locator('.advanced-settings summary').click();page.get_by_label('사용자 지정 색상',exact=True).fill('#245ca6');page.wait_for_timeout(700)
        assert len(requests)==before,'Title or color caused a chart query'
        page.locator('.advanced-settings summary').click();page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(250)
        page.screenshot(path=str(output/'batch-grid-3.png'))
        page.screenshot(path=str(output/'batch-aspect-3.png'))
        select_value(per_row,'auto');page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(250)
        page.screenshot(path=str(output/'batch-light.png'))
        page.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))");page.wait_for_timeout(250);page.screenshot(path=str(output/'batch-dark.png'))
        select_value(per_row,'3')
        send=page.get_by_role('button',name='차트 20개 보내기',exact=True);expect(send).to_be_enabled(timeout=30000);send.click();expect(page.locator('.toast')).to_contain_text('20',timeout=15000)
        saved=None
        for _ in range(30):
            saved=next((item for item in page.request.get(url+'/api/dashboards').json() if item['id']==board['id']),None)
            if saved and len(saved['widgets'])==99:break
            page.wait_for_timeout(200)
        assert saved and len(saved['widgets'])==99,'Batch charts were not durably saved'
        added=saved['widgets'][79:];assert len({item['config']['x'] for item in added})==20
        assert all(item['config']['y']=='feature_01' and item['placed'] is False for item in added)
        expect(send).to_be_disabled(timeout=5000)
        assert page.locator('.config-panel').get_by_role('status').filter(has_text='100').count()>=1
        plus=page.locator('.batch-chart-card button[aria-label^="대시보드로 보내기"]').first;expect(plus).to_be_enabled()
        plus.click();full=None
        for _ in range(30):
            full=next((item for item in page.request.get(url+'/api/dashboards').json() if item['id']==board['id']),None)
            if full and len(full['widgets'])==100:break
            page.wait_for_timeout(200)
        assert full and len(full['widgets'])==100,'Single-card add did not use the last dashboard slot'
        expect(plus).to_be_disabled(timeout=5000)
        page.reload();expect(page.get_by_label('차트 유형 검색',exact=True)).to_be_visible(timeout=30000)
        page.get_by_label('차트 유형 검색',exact=True).fill('scatter');page.locator('.chart-gallery-grid button[data-chart-kind="scatter"]').click()
        select_value(page.get_by_label('X축 · 분류 / 수치 / 시간 변수',exact=True),'feature_00');select_value(page.get_by_label('Y축 · 측정값 / 좌표',exact=True),'feature_01')
        page.get_by_role('button',name='다중 차트',exact=True).click();selector=page.locator('.config-panel .feature-selector');selector.get_by_role('button',name='전체 선택',exact=True).click()
        expect(page.get_by_label('행당 차트 수',exact=True)).to_have_value('3');expect(page.locator('.batch-chart-card')).to_have_count(20);assert columns()==3,'Layout preference did not persist across reload'
        page.set_viewport_size({'width':390,'height':844});page.evaluate('window.scrollTo(0,0)');select_value(page.get_by_label('행당 차트 수',exact=True),'4');page.wait_for_timeout(250)
        assert columns()==1,'Mobile layout must stay one column even when four is selected'
        mobile_card=page.locator('.batch-chart-card').first
        mobile_viewport=mobile_card.locator('.batch-chart-viewport').bounding_box()
        assert abs(mobile_viewport['width']/mobile_viewport['height']-1.5)<0.025,mobile_viewport
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        # The viewport change retriggers lazy chart rendering. Capture the
        # settled visible card, not its transient loading placeholder.
        expect(mobile_card.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
        page.screenshot(path=str(output/'batch-mobile.png'))
        assert not errors,errors
        (output/'batch-result.json').write_text(json.dumps({'status':'passed','selected':20,'time_column_included':True,'grid_columns':[1,2,3,4],'aspect_measurements':aspect_measurements,'mobile_forces_single_column':True,'initial_unique_visible_x':initial,'final_unique_x':final_unique,'request_count_with_single_chart_setup':request_total,'saved_widgets':len(added),'capacity_guarded_at_99_existing':True,'page_errors':errors},indent=2))
        browser.close();print(f'PASS: 3:2 preview and canvas at columns 1–4; aspect changes made no chart requests; lazy {initial}/20 →{final_unique}/20, save/capacity checks pass')

if __name__=='__main__':
    harness.run_browser=run_browser
    harness.main()
