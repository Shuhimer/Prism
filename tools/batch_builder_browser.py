"""Real local-API browser regression for multi-chart selection, lazy fetches and saves."""
import io, json, re, shutil
from datetime import datetime, timedelta
import polars as pl
from playwright.sync_api import sync_playwright, expect
import agent_questions_browser as harness
from browser_inputs import select_value
from browser_navigation import navigation_item

ROOT=harness.ROOT

def run_browser(url, provider, output, rows):
    del provider
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1600,'height':1100})
        errors=[]; requests=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        def record_chart_request(request):
            if '/chart' not in request.url or request.method!='POST':return
            body=request.post_data_json
            requests.extend(body['charts'] if isinstance(body,dict) and isinstance(body.get('charts'),list) else [body])
        page.on('request',record_chart_request)
        profile=page.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',navigation_position='top',auto_recommend=False)
        assert page.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
        n=max(200,rows)
        frame=pl.DataFrame({'time':[datetime(2026,1,1)+timedelta(hours=i) for i in range(n)],'event_time':[datetime(2026,1,1)+timedelta(hours=i,minutes=5) for i in range(n)],'category':['group-'+str(i%5) for i in range(n)],**{f'feature_{i:02}':[float(((i+1)*j+j*j)%31) for j in range(n)] for i in range(20)}})
        buffer=io.BytesIO();frame.write_parquet(buffer)
        response=page.request.post(url+'/api/datasets',multipart={'file':{'name':'Batch browser fixture.parquet','mimeType':'application/octet-stream','buffer':buffer.getvalue()}});assert response.ok,response.text()
        dataset=response.json()
        boards=page.request.get(url+'/api/dashboards').json()
        board=boards[0] if boards else {'id':'batch-capacity-fixture','name':'Multi-chart fixture','revision':None}
        base_widgets=[{'id':f'batch-capacity-{i}','datasetId':dataset['id'],'config':{'kind':'bar','title':f'Existing {i}','x':'time','y':'feature_00','group':'','size':'','aggregation':'sum','bins':20,'color':'#6c5ce7','filter_column':'','filter_op':'contains','filter_value':''},'wide':False,'placed':False} for i in range(79)]
        response=page.request.put(url+f"/api/dashboards/{board['id']}",data={'name':board['name'],'widgets':base_widgets,'revision':board.get('revision')});assert response.ok,response.text()
        page.goto(url+'/?view=work')
        page.locator('.navigation-top').get_by_role('button',name='시각화',exact=True).click()
        page.locator('#workspace-navigation-popup').get_by_role('button',name='차트 빌더',exact=True).click()
        navigation_item(page,'기술통계·분포').click()
        selector=page.locator('.config-panel .feature-selector')
        # Descriptive statistics may initially select every eligible column.
        clear=selector.get_by_role('button',name=json.loads((ROOT/'frontend/src/locales/ko.json').read_text())['Clear all'],exact=True)
        expect(page.get_by_role('button',name='분석 실행',exact=True)).to_be_enabled(timeout=30000)
        clear.click()
        search=selector.locator('.feature-search input');search.fill('feature_19')
        selector.get_by_role('checkbox',name='feature_19',exact=True).check();search.fill('')
        selector.get_by_role('button',name='전체 선택',exact=True).click()
        execute=page.get_by_role('button',name='분석 실행',exact=True);expect(execute).to_be_enabled(timeout=30000);execute.click()
        expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000)
        expected_columns=[column['name'] for column in dataset['columns']]
        grid=page.get_by_role('grid',name='데이터 표',exact=True)
        def row_cell(index):
            return grid.get_by_role('row').nth(index+1).get_by_role('gridcell').first
        expect(grid).to_be_visible(timeout=30000)
        for index,name in enumerate(expected_columns[:5]):expect(row_cell(index)).to_have_text(name)
        grid.screenshot(path=str(output/'descriptive-source-order.png'))
        grid.get_by_role('button',name='컬럼 기준 정렬',exact=True).click()
        expect(row_cell(0)).to_have_text('category')
        page.get_by_role('button',name='필터 및 정렬',exact=True).click()
        page.get_by_role('dialog').get_by_role('button',name='필터·정렬 초기화',exact=True).click()
        for index,name in enumerate(expected_columns[:5]):expect(row_cell(index)).to_have_text(name)
        page.keyboard.press('Escape')
        navigation_item(page,'차트 빌더').click()
        search=page.get_by_label('차트 유형 검색',exact=True);search.fill('line');page.locator('.chart-gallery-grid button[data-chart-kind="line"]').click()
        select_value(page.get_by_label('순서 컬럼',exact=True),'time')
        select_value(page.get_by_label('시간 집계',exact=True),'day')
        select_value(page.get_by_label('측정값',exact=True),'feature_01')
        expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
        requests_before_batch=len(requests)
        page.get_by_role('button',name='다중 차트',exact=True).click()
        selector=page.locator('.config-panel .feature-selector').filter(has=page.get_by_label('Y 컬럼 검색',exact=True))
        per_row=page.get_by_label('행당 차트 수',exact=True)
        columns=lambda:int(page.evaluate("getComputedStyle(document.querySelector('.batch-chart-grid')).gridTemplateColumns.trim().split(/\\s+/).length"))
        page.set_viewport_size({'width':1280,'height':720})
        failed_once=False
        chart_route=re.compile(r'/datasets/[^/]+/chart(?:\?|$)')
        def fail_second_card(route):
            nonlocal failed_once
            if not failed_once and route.request.post_data_json.get('y')=='feature_02':
                failed_once=True
                route.fulfill(status=400,json={'detail':'Temporary preview failure'})
            else:
                route.continue_()
        page.route(chart_route,fail_second_card)
        selector.get_by_role('checkbox',name='feature_02',exact=True).check()
        collapse=page.locator('.batch-settings-toggle')
        collapse.click()
        page.evaluate('window.scrollTo(0,0)')
        expect(page.locator('.builder-layout > .config-panel')).to_be_hidden()
        expect(per_row.locator('option:checked')).to_have_text(re.compile(r'2'))
        expect(page.locator('.batch-chart-card')).to_have_count(2)
        second=page.locator('.batch-chart-card').nth(1)
        expect(second.get_by_role('alert')).to_contain_text('Temporary preview failure')
        second.get_by_role('button',name='다시 시도',exact=True).click()
        expect(second.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
        expect(page.locator('.batch-chart-card').first.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
        assert columns()==2
        boxes=[card.bounding_box() for card in page.locator('.batch-chart-card').all()]
        assert all(box['y']>=0 and box['y']+box['height']<=720 for box in boxes),boxes
        page.screenshot(path=str(output/'batch-compare-1280.png'))
        expect(page.get_by_role('button',name='차트 2개 보내기',exact=True)).to_be_enabled()
        layout_requests=len(requests)
        select_value(per_row,'2')
        page.wait_for_timeout(250)
        assert len(requests)==layout_requests,'Changing the displayed column preference recomputed the comparison'
        select_value(per_row,'auto')
        collapse.click()
        expect(selector.get_by_role('checkbox',name='feature_02',exact=True)).to_be_checked()
        page.unroute(chart_route,fail_second_card)
        page.set_viewport_size({'width':1600,'height':1100})
        selector.get_by_role('button',name='전체 선택',exact=True).click()
        expect(selector.locator('.feature-toolbar')).to_contain_text('20 / 100');expect(page.locator('.batch-chart-card')).to_have_count(20)
        page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(1200)
        batch_requests=lambda:requests[requests_before_batch:]
        initial=len({request.get('y') for request in batch_requests() if request.get('y')})
        assert initial<20, f'Offscreen charts fetched early: {initial}/20'
        cards=page.locator('.batch-chart-card').all()
        for card in cards:
            card.scroll_into_view_if_needed();expect(card.locator('.chart-canvas')).to_be_visible(timeout=30000)
        final_unique=len({request.get('y') for request in batch_requests() if request.get('y')})
        assert final_unique==20,(initial,final_unique)
        last_card=cards[-1]
        before_export=len(requests)
        last_card.locator('button[aria-label^="차트 내보내기"]').click()
        with page.expect_download() as exported:
            page.get_by_role('menuitem',name='차트 결과 행 (CSV)',exact=True).click()
        assert exported.value.suggested_filename.endswith('.csv')
        assert len(exported.value.path().read_text(encoding='utf-8-sig').splitlines())>1
        assert len(requests)==before_export,'Export recomputed a loaded preview'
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
        before=len(requests);page.get_by_label('차트 제목',exact=True).fill('Batch chart suite');page.locator('.advanced-settings > summary').click();page.get_by_label('사용자 지정 색상',exact=True).fill('#245ca6');page.wait_for_timeout(700)
        assert len(requests)==before,'Title or color caused a chart query'
        page.locator('.advanced-settings > summary').click();page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(250)
        page.screenshot(path=str(output/'batch-grid-3.png'))
        page.screenshot(path=str(output/'batch-aspect-3.png'))
        select_value(per_row,'auto');page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(250)
        page.screenshot(path=str(output/'batch-light.png'))
        page.get_by_label('Y 컬럼 검색',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(output/'batch-y-mapping.png'))
        selector.screenshot(path=str(output/'batch-y-selection.png'))
        page.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))");page.wait_for_timeout(250);page.screenshot(path=str(output/'batch-dark.png'))
        select_value(per_row,'3')
        send=page.get_by_role('button',name='차트 20개 보내기',exact=True);expect(send).to_be_enabled(timeout=30000);send.click();expect(page.locator('.toast')).to_contain_text('20',timeout=15000)
        saved=None
        for _ in range(30):
            saved=next((item for item in page.request.get(url+'/api/dashboards').json() if item['id']==board['id']),None)
            if saved and len(saved['widgets'])==99:break
            page.wait_for_timeout(200)
        assert saved and len(saved['widgets'])==99,'Batch charts were not durably saved'
        added=saved['widgets'][79:];assert len({item['config']['y'] for item in added})==20
        assert all(item['config']['x']=='time' for item in added)
        assert all(item['config']['y'].startswith('feature_') and item['placed'] is False for item in added)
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
        page.reload();navigation_item(page,'차트 빌더').click()
        page.get_by_label('차트 유형 검색',exact=True).fill('line');page.locator('.chart-gallery-grid button[data-chart-kind="line"]').click()
        select_value(page.get_by_label('순서 컬럼',exact=True),'time');select_value(page.get_by_label('시간 집계',exact=True),'day');select_value(page.get_by_label('측정값',exact=True),'feature_01')
        page.get_by_role('button',name='다중 차트',exact=True).click();selector=page.locator('.config-panel .feature-selector').filter(has=page.get_by_label('Y 컬럼 검색',exact=True));selector.get_by_role('button',name='전체 선택',exact=True).click()
        expect(page.get_by_label('행당 차트 수',exact=True)).to_have_value('3');expect(page.locator('.batch-chart-card')).to_have_count(20);assert columns()==3,'Layout preference did not persist across reload'
        page.set_viewport_size({'width':390,'height':844});page.evaluate('window.scrollTo(0,0)');select_value(page.get_by_label('행당 차트 수',exact=True),'4');page.wait_for_timeout(250)
        assert columns()==1,'Mobile layout must stay one column even when four is selected'
        mobile_card=page.locator('.batch-chart-card').first
        mobile_viewport=mobile_card.locator('.batch-chart-viewport').bounding_box()
        assert abs(mobile_viewport['width']/mobile_viewport['height']-1.5)<0.025,mobile_viewport
        overflow=page.evaluate("""() => ({width:innerWidth, scrollWidth:document.documentElement.scrollWidth, elements:[...document.querySelectorAll('body *')].map(el=>({tag:el.tagName, className:typeof el.className==='string'?el.className:'', rect:el.getBoundingClientRect().toJSON()})).filter(item=>item.rect.right>innerWidth+1&&item.rect.width>0).slice(0,30)})""")
        assert overflow['scrollWidth']<=overflow['width']+1, overflow
        # The viewport change retriggers lazy chart rendering. Capture the
        # settled visible card, not its transient loading placeholder.
        expect(mobile_card.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
        page.screenshot(path=str(output/'batch-mobile.png'))
        # Point charts allow a temporal Y alongside numeric measures. Keep the
        # common time X, deselect that same time field as Y, and retain the
        # distinct event_time Y with all 20 numeric Ys.
        page.reload();navigation_item(page,'차트 빌더').click()
        page.get_by_label('차트 유형 검색',exact=True).fill('scatter');page.locator('.chart-gallery-grid button[data-chart-kind="scatter"]').click()
        select_value(page.get_by_label('가로 좌표',exact=True),'time');select_value(page.get_by_label('세로 좌표',exact=True),'feature_01')
        # A small row count can still have a long tooltip label. Only expand
        # one result so normal cards exercise reuse in the same collection.
        def expand_label(route):
            if route.request.method!='POST' or route.request.post_data_json.get('y')!='feature_19':
                route.continue_()
                return
            response=route.fetch()
            payload=response.json()
            payload['data'][0]['tooltip_label']='x'*(1024*1024+1)
            route.fulfill(response=response,json=payload)
        page.route(re.compile(r'/datasets/[^/]+/chart(?:\?|$)'),expand_label)
        scatter_start=len(requests)
        page.get_by_role('button',name='다중 차트',exact=True).click();point_selector=page.locator('.config-panel .feature-selector').filter(has=page.get_by_label('Y 컬럼 검색',exact=True))
        point_selector.get_by_role('button',name='전체 선택',exact=True).click()
        point_selector.get_by_role('checkbox',name='time',exact=True).uncheck()
        expect(page.locator('.batch-chart-card')).to_have_count(21)
        for card in page.locator('.batch-chart-card').all():
            card.scroll_into_view_if_needed();expect(card.locator('.chart-canvas')).to_be_visible(timeout=30000)
        page.evaluate('window.scrollTo(0,0)')
        page.get_by_label('Y 컬럼 검색',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(output/'batch-scatter-y-mapping.png'))
        point_selector.screenshot(path=str(output/'batch-scatter-y-selection.png'))
        scatter_requests=[r for r in requests[scatter_start:] if r.get('kind')=='scatter' and r.get('y')!='time']
        assert len({request.get('y') for request in scatter_requests if request.get('y')})==21, {'scatter':scatter_requests,'all':requests[scatter_start:]}
        assert all(request.get('x')=='time' for request in scatter_requests)
        assert {request.get('y') for request in scatter_requests}=={'event_time',*(f'feature_{i:02}' for i in range(20))}
        large_card=page.locator('.batch-chart-card').filter(has=page.locator('h3',has_text='feature_19'))
        # Screenshots of the column selector can scroll the document. Return to
        # the top before checking that the last card is outside the lazy margin.
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_function("document.querySelector('.batch-chart-card:last-child').getBoundingClientRect().top > innerHeight + 120")
        expect(large_card.locator('.chart-canvas')).to_have_count(0)
        before_return=sum(request.get('y')=='feature_19' for request in requests)
        large_card.scroll_into_view_if_needed()
        expect(large_card.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
        assert sum(request.get('y')=='feature_19' for request in requests)==before_return+1,'Oversized card was retained offscreen'
        assert not errors,errors
        (output/'batch-result.json').write_text(json.dumps({'status':'passed','descriptive_source_order_after_select_all':expected_columns,'manual_table_sort_reset_preserves_source_order':True,'selected_y':20,'shared_x':'time','scatter_temporal_y':'event_time','scatter_numeric_y_count':20,'scatter_shared_x':'time','grid_columns':[1,2,3,4],'aspect_measurements':aspect_measurements,'mobile_forces_single_column':True,'initial_unique_visible_y':initial,'final_unique_y':final_unique,'request_count_with_single_chart_setup':request_total,'saved_widgets':len(added),'capacity_guarded_at_99_existing':True,'page_errors':errors},indent=2))
        browser.close();print(f'PASS: shared time X + 20 numeric Y; point charts retain temporal Y; 3:2 preview, lazy load, save and capacity checks pass')

if __name__=='__main__':
    harness.run_browser=run_browser
    harness.main()
