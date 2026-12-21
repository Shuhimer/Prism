"""Authenticated workbench, chart save, linked selection, restore and export."""
import os,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_support import activate_widgets,navigation_item,seed_demo
from browser_inputs import select_value
expect.set_options(timeout=30000)
BASE='http://127.0.0.1:18080';TOKEN=os.environ['PRISM_TEST_TOKEN']
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(locale='ko-KR',viewport={'width':1600,'height':1100},accept_downloads=True)
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+TOKEN}))
    seed_demo(context,BASE)
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.add_init_script("localStorage.setItem('prism.boards.v1',JSON.stringify([{id:'old-account',name:'DO NOT IMPORT',widgets:[]}]))")
    try:
        page.goto(BASE+'/?view=work',wait_until='networkidle')
        assert all(b['name']!='DO NOT IMPORT' for b in context.request.get(BASE+'/api/dashboards',headers={'Authorization':'Bearer '+TOKEN}).json())
        # The workspace opens on data management; charts start in the chart builder.
        navigation_item(page,'차트 빌더').click()
        page.locator('.chart-preview canvas').first.wait_for()
        send = page.get_by_role('button', name='대시보드로 보내기', exact=True)
        for count, column in enumerate(('revenue', 'cost'), start=1):
            select_value(page.get_by_label('측정값',exact=True),column)
            # The send operation persists asynchronously. Await both the server
            # receipt and the end of the UI save before switching screens.
            with page.expect_response(lambda r: '/api/dashboards/' in r.url
                                      and r.request.method == 'PUT'
                                      and len(r.request.post_data_json.get('widgets', [])) == count) as saved:
                send.click()
            assert saved.value.ok, saved.value.status
            assert len(saved.value.json()['widgets']) == count
            expect(send).to_be_enabled()
        navigation_item(page,'대시보드 빌더').click()
        shelf = page.locator('button[aria-controls="dashboard-object-shelf"]')
        expect(shelf).to_be_visible()
        expect(shelf.locator('.dashboard-toolbar-count')).to_have_text('2')
        if shelf.get_attribute('aria-expanded') == 'false':
            shelf.click()
        expect(page.locator('#dashboard-object-shelf')).to_be_visible()
        # Wait for both sent widgets; each placement removes one place action.
        place=page.locator('.shelf-card').get_by_role('button',name='배치',exact=True)
        for remaining in (2,1):
            expect(place).to_have_count(remaining)
            place.first.click()
        expect(page.locator('.dashboard-widget')).to_have_count(2)
        expect(page.locator('.dashboard-widget canvas:not([aria-hidden="true"])')).to_have_count(2)
        page.get_by_role('button',name='전체 위젯 맞춤',exact=True).click()
        first=page.locator('.dashboard-widget').first
        first.get_by_role('button',name='항목 선택',exact=True).click()
        first.get_by_role('combobox').select_option('0')
        expect(page.get_by_role('button',name='전체 초기화',exact=True)).to_be_visible()
        page.get_by_role('button',name='전체 초기화',exact=True).click()
        with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT' and r.request.post_data_json.get('name')=='실제 클러스터 브라우저') as renamed:
            page.get_by_label('대시보드 이름',exact=True).fill('실제 클러스터 브라우저')
            page.get_by_label('대시보드 이름',exact=True).press('Enter')
        assert renamed.value.status==200
        # Persistence is proven by the PUT above and the reload below; the left-rail sync label is hidden in top navigation.
        page.reload(wait_until='networkidle')
        expect(page.get_by_label('대시보드 이름',exact=True)).to_have_value('실제 클러스터 브라우저')
        expect(activate_widgets(page,2)).to_have_count(2)
        page.get_by_role('button',name='내보내기',exact=True).click()
        with page.expect_download(timeout=45000) as download:
            page.get_by_role('button',name='PARQUET',exact=True).click()
        target=Path(os.environ['PRISM_TEST_ARTIFACTS'])/'prism-cluster-export.parquet';download.value.save_as(target)
        assert target.read_bytes()[:4]==b'PAR1'
        page.screenshot(path=str(target.parent/'prism-cluster-dashboard.png'),full_page=True)
        assert not errors,errors
        browser.close()
    except Exception:
        target=Path(os.environ['PRISM_TEST_ARTIFACTS']);target.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(target/'cluster-browser-failure.png'),full_page=True)
        (target/'cluster-browser-failure.txt').write_text(page.locator('body').aria_snapshot())
        raise
