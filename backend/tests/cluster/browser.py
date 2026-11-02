"""Run via test_cluster.py with an ephemeral, locally signed token (not real credentials)."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
BASE='http://127.0.0.1:18080'
TOKEN=os.environ['PRISM_TEST_TOKEN']
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1600,'height':1100},accept_downloads=True)
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+TOKEN}))
    page=context.new_page();page.set_default_timeout(30000);errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.add_init_script("localStorage.setItem('prism.boards.v1', JSON.stringify([{id:'old-account',name:'DO NOT IMPORT',widgets:[]}]))")
    page.goto(BASE,wait_until='networkidle')
    expect(page.locator('.private-label')).to_contain_text('서버 저장 완료')
    expect(page.locator('.board-list')).not_to_contain_text('DO NOT IMPORT')
    page.get_by_role('button',name='샘플로 시작하기',exact=True).click()
    page.locator('.chart-preview canvas').first.wait_for()
    page.get_by_role('button',name='대시보드에 추가',exact=True).click()
    page.get_by_label('Y축 · 수치 변수',exact=True).select_option('cost')
    page.locator('.chart-preview canvas').first.wait_for()
    page.get_by_role('button',name='대시보드에 추가',exact=True).click()
    page.locator('nav').get_by_role('button',name='대시보드').click()
    expect(page.locator('.dashboard-widget')).to_have_count(2)
    expect(page.locator('.dashboard-widget canvas')).to_have_count(2)
    page.get_by_label('대시보드 이름',exact=True).fill('팀 공유 분석 대시보드')
    expect(page.locator('.private-label')).to_contain_text('서버 저장 완료')
    page.wait_for_timeout(1000)
    page.locator('.dashboard-widget').first.get_by_role('combobox').select_option('0')
    expect(page.locator('.dashboard-widget').nth(1).locator('.chart-caption')).to_contain_text('60 / 240행')
    page.reload(wait_until='networkidle')
    page.locator('nav').get_by_role('button',name='대시보드').click()
    expect(page.get_by_label('대시보드 이름',exact=True)).to_have_value('팀 공유 분석 대시보드')
    expect(page.locator('.dashboard-widget canvas')).to_have_count(2)
    # Another user edits the same revision; the browser must preserve its draft.
    headers={'Authorization':'Bearer '+TOKEN}
    board=page.request.get(BASE+'/api/dashboards',headers=headers).json()[0]
    response=page.request.put(BASE+'/api/dashboards/'+board['id'],headers=headers,data={**board,'name':'다른 사용자의 변경'})
    assert response.status==200
    page.get_by_label('대시보드 이름',exact=True).fill('충돌 후 보존되는 내 편집')
    expect(page.locator('.error-banner')).to_contain_text('다른 사용자가')
    expect(page.get_by_label('대시보드 이름',exact=True)).to_have_value('충돌 후 보존되는 내 편집')
    page.get_by_role('button',name='내보내기',exact=True).click()
    with page.expect_download(timeout=45000) as download:
        page.get_by_role('button',name='PARQUET',exact=True).click()
    file=Path(os.environ['PRISM_TEST_ARTIFACTS'])/'prism-cluster-export.parquet';download.value.save_as(file)
    assert file.read_bytes()[:4]==b'PAR1'
    page.screenshot(path=str(file.parent/'prism-cluster-dashboard.png'),full_page=True)
    page.locator('nav').get_by_role('button',name='데이터 모델링',exact=True).click()
    page.get_by_role('button',name='서버 가져오기',exact=True).click()
    page.get_by_placeholder('sales/2026 또는 facts.parquet').fill('facts.csv')
    page.get_by_role('button',name='서버 파일 가져오기',exact=True).click()
    expect(page.locator('.modeler-preview .badge')).to_contain_text('생성 완료')
    expect(page.locator('.modeler-preview')).to_contain_text('2행')
    assert not errors,errors
    print('Cluster browser: async charts, crossfilter, shared save/reload, stale revision draft and export passed.')
    browser.close()
