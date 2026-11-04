"""Run via test_cluster.py with an ephemeral, locally signed token (not real credentials)."""
import shutil
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
expect.set_options(timeout=30000)
BASE='http://127.0.0.1:18080'
TOKEN=os.environ['PRISM_TEST_TOKEN']
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(locale='ko-KR',viewport={'width':1600,'height':1100},accept_downloads=True)
    context.grant_permissions(['clipboard-read','clipboard-write'],origin=BASE)
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+TOKEN}))
    page=context.new_page();page.set_default_timeout(30000);errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.add_init_script("localStorage.setItem('prism.boards.v1', JSON.stringify([{id:'old-account',name:'DO NOT IMPORT',widgets:[]}]))")
    page.goto(BASE,wait_until='networkidle')
    expect(page.locator('.private-label')).to_contain_text('서버 저장 완료')
    expect(page.locator('.board-list')).not_to_contain_text('DO NOT IMPORT')
    page.get_by_role('button',name='샘플로 시작하기',exact=True).click()
    page.locator('.chart-preview canvas').first.wait_for()
    page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
    page.get_by_label('Y축 · 측정값 / 좌표',exact=True).select_option('cost')
    page.locator('.chart-preview canvas').first.wait_for()
    page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
    page.locator('nav').get_by_role('button',name='대시보드').click()
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT' and all(w.get('placed') is not False for w in r.request.post_data_json.get('widgets', []))) as placement:
        for card in page.locator('.shelf-card').all():
            if card.get_by_role('button',name='배치',exact=True).count(): card.get_by_role('button',name='배치',exact=True).click()
    assert placement.value.status == 200
    expect(page.locator('.dashboard-widget')).to_have_count(2)
    expect(page.locator('.dashboard-widget canvas:not([aria-hidden="true"])')).to_have_count(2)
    page.get_by_label('대시보드 이름',exact=True).fill('팀 공유 분석 대시보드')
    expect(page.locator('.private-label')).to_contain_text('서버 저장 완료')
    page.wait_for_timeout(1000)
    page.locator('.dashboard-widget').first.get_by_role('combobox').select_option('0')
    expect(page.locator('.dashboard-widget').nth(1).locator('.chart-caption')).to_contain_text('60 / 240행')
    page.reload(wait_until='networkidle')
    page.locator('nav').get_by_role('button',name='대시보드').click()
    expect(page.get_by_label('대시보드 이름',exact=True)).to_have_value('팀 공유 분석 대시보드')
    expect(page.locator('.dashboard-widget canvas:not([aria-hidden="true"])')).to_have_count(2)
    # Statistics become durable dashboard widgets, then restore without recomputation.
    if page.locator('.analysis-navigation').get_attribute('open') is None:page.locator('.analysis-navigation summary').click()
    page.locator('nav').get_by_role('button',name='기술통계·분포',exact=True).click()
    page.get_by_role('button',name='분석 실행',exact=True).click()
    expect(page.locator('.analysis-results .badge')).to_have_text('완료')
    expect(page.get_by_label('저장된 분석 실행').locator('option')).to_have_count(2)
    run_id=page.get_by_label('저장된 분석 실행').locator('option').nth(1).get_attribute('value')
    assert run_id
    page.get_by_label('대시보드 결과 종류').select_option('summary')
    with page.expect_response(lambda response: '/api/dashboards/' in response.url and response.request.method=='PUT') as save:
        page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
    assert save.value.status==200
    page.locator('nav').get_by_role('button',name='대시보드').click()
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT' and all(w.get('placed') is not False for w in r.request.post_data_json.get('widgets', []))) as placement:
        for card in page.locator('.shelf-card').all():
            if card.get_by_role('button',name='배치',exact=True).count(): card.get_by_role('button',name='배치',exact=True).click()
    assert placement.value.status == 200
    expect(page.locator('.dashboard-widget')).to_have_count(3)
    expect(page.locator('.dashboard-widget').nth(2)).to_contain_text('기술 통계 · 요약')
    expect(page.locator('.dashboard-widget').nth(2)).to_contain_text('분석 스냅샷')
    expect(page.locator('.dashboard-widget').nth(2).locator('table')).to_have_count(1)
    original_url=page.url
    page.reload(wait_until='networkidle')
    expect(page.locator('.dashboard-widget')).to_have_count(3)
    expect(page.locator('.dashboard-widget').nth(2)).to_contain_text('240행 사용')
    if page.locator('.analysis-navigation').get_attribute('open') is None:page.locator('.analysis-navigation summary').click()
    page.locator('nav').get_by_role('button',name='기술통계·분포',exact=True).click()
    expect(page.get_by_label('저장된 분석 실행').locator('option')).to_have_count(2)
    with page.expect_response(lambda response: response.url.endswith('/api/analysis-runs/'+run_id)) as restored:
        page.get_by_label('저장된 분석 실행').select_option(run_id)
    assert restored.value.status==200
    expect(page.locator('.analysis-results .badge')).to_have_text('완료')
    expect(page.get_by_label('분석 결과 테이블')).to_have_value('0')
    page.locator('nav').get_by_role('button',name='대시보드').click()
    # Persist a model, inspect all-row outputs, and run new-data inference via UI.
    if page.locator('.analysis-navigation').get_attribute('open') is None:page.locator('.analysis-navigation summary').click()
    page.locator('nav').get_by_role('button',name='군집·차원 축소',exact=True).click()
    page.get_by_role('checkbox',name='모델 보관 · 전체 행 결과 데이터셋 만들기').check()
    expect(page.get_by_role('checkbox',name='모델 보관 · 전체 행 결과 데이터셋 만들기')).to_be_checked()
    page.get_by_role('button',name='분석 실행',exact=True).click()
    expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=45000)
    page.get_by_role('button',name='전체 행 결과를 차트로 열기',exact=True).click()
    page.locator('.chart-preview canvas').first.wait_for()
    expect(page.locator('.overview-source')).to_contain_text('전체 행 결과')
    page.locator('nav').get_by_role('button',name='데이터 연결·준비',exact=True).click()
    library=page.get_by_role('region',name='저장된 모델')
    expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_enabled()
    library.get_by_role('button',name='새 데이터로 추론',exact=True).click()
    page.locator('.chart-preview canvas').first.wait_for(timeout=45000)
    expect(page.locator('.overview-source')).to_contain_text('추론 결과')
    page.goto(original_url,wait_until='networkidle')
    expect(page.locator('.dashboard-widget')).to_have_count(3)
    # Newly saved boards expose owner sharing controls and an authenticated URL.
    with page.expect_response(lambda response: '/api/dashboards/' in response.url and response.request.method=='PUT') as created:
        page.locator('.board-toolbar').get_by_role('button',name='새 대시보드',exact=True).click()
    assert created.value.status==200
    expect(page.get_by_role('button',name='공유 설정',exact=True)).to_be_visible()
    page.get_by_role('button',name='공유 설정',exact=True).click()
    sharing=page.get_by_role('region',name='대시보드 공유 설정',exact=True)
    expect(sharing.get_by_role('combobox',name='공유 범위',exact=True)).to_have_value('restricted')
    share_url=sharing.get_by_role('textbox',name='로그인이 필요한 보드 주소',exact=True).input_value()
    assert share_url.startswith(BASE+'/?board=')
    sharing.get_by_role('button',name='주소 복사',exact=True).click()
    expect(sharing.get_by_role('button',name='주소 복사 완료',exact=True)).to_be_visible()
    sharing.get_by_role('button',name='닫기',exact=True).click()
    page.goto(original_url,wait_until='networkidle')
    expect(page.locator('.dashboard-widget')).to_have_count(3)
    # Another user edits the same revision; the browser must preserve its draft.
    headers={'Authorization':'Bearer '+TOKEN}
    board=next(board for board in page.request.get(BASE+'/api/dashboards',headers=headers).json() if board['name']=='팀 공유 분석 대시보드')
    response=page.request.put(BASE+'/api/dashboards/'+board['id'],headers=headers,data={**board,'name':'다른 사용자의 변경'})
    assert response.status==200
    page.get_by_label('대시보드 이름',exact=True).fill('충돌 후 보존되는 내 편집')
    expect(page.locator('.error-banner')).to_contain_text('대시보드가 변경되었습니다.')
    expect(page.get_by_label('대시보드 이름',exact=True)).to_have_value('충돌 후 보존되는 내 편집')
    page.get_by_role('button',name='내보내기',exact=True).click()
    with page.expect_download(timeout=45000) as download:
        page.get_by_role('button',name='PARQUET',exact=True).click()
    file=Path(os.environ['PRISM_TEST_ARTIFACTS'])/'prism-cluster-export.parquet';download.value.save_as(file)
    assert file.read_bytes()[:4]==b'PAR1'
    page.screenshot(path=str(file.parent/'prism-cluster-dashboard.png'),full_page=True)
    page.locator('nav').get_by_role('button',name='데이터 연결·준비',exact=True).click()
    page.locator('.modeler .segmented').get_by_role('button',name='서버 파일 가져오기',exact=True).click()
    page.get_by_placeholder('sales/2026 또는 facts.parquet').fill('facts.csv')
    page.locator('.modeler .button.primary.full').click()
    expect(page.locator('.modeler-preview .badge')).to_contain_text('생성 완료')
    expect(page.locator('.modeler-preview')).to_contain_text('2행')
    assert not errors,errors
    print('Cluster browser: async charts, crossfilter, analysis run/widget restore, owner sharing URL, stale revision draft and export passed.')
    browser.close()
