"""Emulate missing native randomUUID on the existing HTTP fixture, retaining CSPRNG."""
import shutil
import os
import re
from playwright.sync_api import sync_playwright, expect

BASE = 'http://127.0.0.1:18080'
TOKEN = os.environ['PRISM_TEST_TOKEN']
UUID4 = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'), headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(locale='ko-KR',viewport={'width': 1600, 'height': 1100})
    context.route(BASE + '/**', lambda route: route.continue_(headers={**route.request.headers, 'authorization': 'Bearer ' + TOKEN}))
    context.add_init_script('''
        Object.defineProperty(crypto, 'randomUUID', {value: undefined, configurable: true});
        const secureBytes = crypto.getRandomValues.bind(crypto);
        window.__uuidSecureCalls = 0;
        Object.defineProperty(crypto, 'getRandomValues', {configurable: true, value: function(bytes) {
            window.__uuidSecureCalls++;
            return secureBytes(bytes);
        }});
    ''')
    page = context.new_page(); page.set_default_timeout(45000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(BASE, wait_until='networkidle')
    assert page.evaluate('typeof crypto.randomUUID') == 'undefined'
    assert page.evaluate('typeof crypto.getRandomValues') == 'function'
    page.locator('.chart-preview canvas').first.wait_for()
    assert page.evaluate('window.__uuidSecureCalls') >= 1  # useBoards initial blank
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as created:
        page.get_by_role('button', name='새 대시보드', exact=True).click()
    assert created.value.status == 200
    board = created.value.json()
    assert UUID4.fullmatch(board['id'])
    page.locator('nav').get_by_role('button', name='차트 빌더', exact=True).click()
    page.locator('.chart-preview canvas').first.wait_for()
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as chart_saved:
        page.get_by_role('button', name='대시보드로 보내기', exact=True).click()
    assert chart_saved.value.status == 200
    first_widget = chart_saved.value.json()['widgets'][0]['id']
    assert UUID4.fullmatch(first_widget)
    if page.locator('.analysis-navigation').get_attribute('open') is None:page.locator('.analysis-navigation summary').click()
    page.locator('nav').get_by_role('button', name='기술통계·분포', exact=True).click()
    page.get_by_role('button', name='분석 실행', exact=True).click()
    expect(page.locator('.analysis-results .badge')).to_have_text('완료')
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as analysis_saved:
        page.get_by_role('button', name='대시보드로 보내기', exact=True).click()
    assert analysis_saved.value.status == 200
    widgets = analysis_saved.value.json()['widgets']
    assert len(widgets) == 2 and all(UUID4.fullmatch(widget['id']) for widget in widgets)
    assert len({widget['id'] for widget in widgets} | {board['id']}) == 3
    page.locator('nav').get_by_role('button', name='대시보드').click()
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT' and all(w.get('placed') is not False for w in r.request.post_data_json.get('widgets', []))) as placement:
        for card in page.locator('.shelf-card').all():
            if card.get_by_role('button',name='배치',exact=True).count(): card.get_by_role('button',name='배치',exact=True).click()
    assert placement.value.status == 200
    expect(page.locator('.dashboard-widget')).to_have_count(2)
    expect(page.locator('.private-label')).to_contain_text('서버 저장 완료')
    page.wait_for_function("new URLSearchParams(location.search).has('board')")
    page.reload(wait_until='networkidle')
    expect(page.locator('.dashboard-widget')).to_have_count(2)
    assert page.evaluate('typeof crypto.randomUUID') == 'undefined'
    page.locator('nav').get_by_role('button', name='데이터 연결·준비', exact=True).click()
    page.get_by_role('button', name='가상 피벗', exact=True).click()
    page.get_by_role('button', name='필터 추가', exact=True).click()
    expect(page.locator('.pivot-filter')).to_have_count(1)
    page.get_by_role('button', name='필터 추가', exact=True).click()
    expect(page.locator('.pivot-filter')).to_have_count(2)
    page.locator('.pivot-filter').first.get_by_role('button', name='필터 삭제', exact=True).click()
    expect(page.locator('.pivot-filter')).to_have_count(1)
    # Distinct filter IDs must preserve the remaining row through removal.
    page.locator('.pivot-filter').get_by_role('combobox', name='필터 1 열', exact=True).select_option('category')
    page.locator('.pivot-filter').get_by_role('textbox', name='선택 값 · 한 줄에 하나', exact=True).fill('Analytics')
    expect(page.locator('.pivot-filter').get_by_role('textbox', name='선택 값 · 한 줄에 하나', exact=True)).to_have_value('Analytics')
    page.get_by_role('combobox', name='피벗 열 (측정 항목 이름)', exact=True).select_option('category')
    page.get_by_role('combobox', name='집계할 값 열', exact=True).select_option('revenue')
    page.get_by_role('group', name='피벗 행 기준', exact=True).get_by_role('checkbox', name='region', exact=True).check()
    page.get_by_role('button', name='가상 피벗 생성', exact=True).click()
    expect(page.locator('.modeler-preview .badge')).to_contain_text('생성 완료')
    assert page.evaluate('window.__uuidSecureCalls') >= 3  # new app blank + two filters
    assert not errors, errors
    print('UUID HTTP fixture: native API omitted; secure fallback created/restored boards, chart/analysis widgets and a filtered modeler pivot.')
    browser.close()
