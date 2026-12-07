"""External recipient UI; ephemeral fixture tokens stay in process environment."""
import shutil
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_support import activate_widgets

BASE = 'http://127.0.0.1:18080'
GUEST_TOKEN = os.environ['PRISM_TEST_GUEST_TOKEN']
OWNER_TOKEN = os.environ['PRISM_TEST_OWNER_TOKEN']
GRANT = os.environ['PRISM_TEST_SHARED_ID']
BOARD = os.environ['PRISM_TEST_SOURCE_BOARD']
DATASET = os.environ['PRISM_TEST_SOURCE_DATASET']

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'), headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(locale='ko-KR',viewport={'width': 1600, 'height': 1100})
    context.route(BASE + '/**', lambda route: route.continue_(headers={**route.request.headers, 'authorization': 'Bearer ' + GUEST_TOKEN}))
    page = context.new_page()
    page.set_default_timeout(30000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    guest_headers = {'Authorization': 'Bearer ' + GUEST_TOKEN}
    assert page.request.get(BASE + '/api/datasets', headers=guest_headers).json() == []
    assert page.request.get(BASE + '/api/datasets/' + DATASET, headers=guest_headers).status == 404
    assert page.request.get(BASE + '/api/datasets/' + DATASET + '/export', headers=guest_headers).status == 404
    page.add_init_script('''window.sharedResults=[];const fetchOriginal=window.fetch;window.fetch=async(...args)=>{const r=await fetchOriginal(...args);r.clone().json().then(b=>{const v=b.result?.value||b;if(Number.isFinite(v.source_rows))window.sharedResults.push(v);}).catch(()=>{});return r;};''')
    page.goto(BASE + '/?shared=' + GRANT, wait_until='networkidle')
    expect(page.get_by_label('대시보드 이름', exact=True)).to_have_value('외부 공유 브라우저')
    expect(page.get_by_label('대시보드 이름', exact=True)).to_have_attribute('readonly', '')
    expect(activate_widgets(page, 2)).to_have_count(2)
    expect(page.locator('.dashboard-widget canvas:not([aria-hidden="true"])')).to_have_count(2)
    expect(page.locator('.dataset-list .dataset-item')).to_have_count(0)
    for label in ('차트 편집', '차트 삭제', '차트 너비 변경', '차트 앞으로 이동', '차트 뒤로 이동'):
        expect(page.get_by_role('button', name=label, exact=True)).to_have_count(0)
    expect(page.get_by_role('button', name='공유 설정', exact=True)).to_have_count(0)
    expect(page.get_by_role('button', name='차트 만들기', exact=True)).to_have_count(0)
    # Selection hits only scoped shared widget routes; no raw dataset grant exists.
    page.locator('.dashboard-widget').first.get_by_role('button',name='항목 선택',exact=True).click()
    page.locator('.dashboard-widget').first.get_by_role('combobox').select_option('0')
    page.wait_for_function('window.sharedResults.some(v=>v.source_rows===2)')
    page.reload(wait_until='networkidle')
    activate_widgets(page, 2)
    expect(page.locator('.dashboard-widget canvas:not([aria-hidden="true"])')).to_have_count(2)
    page.wait_for_function('window.sharedResults.some(v=>v.source_rows===4)')
    revoked = page.request.delete(BASE + '/api/dashboards/' + BOARD + '/guests/' + GRANT, headers={'Authorization': 'Bearer ' + OWNER_TOKEN})
    assert revoked.status == 200
    page.locator('.dashboard-widget').first.get_by_role('button',name='항목 선택',exact=True).click()
    with page.expect_response(lambda response: '/api/shared-dashboards/' + GRANT + '/widgets/' in response.url and response.request.method == 'POST') as blocked:
        page.locator('.dashboard-widget').first.get_by_role('combobox').select_option('0')
    assert blocked.value.status == 404
    expect(page.locator('.dashboard-widget').nth(1).get_by_role('alert')).to_contain_text('회수')
    assert page.request.get(BASE + '/api/shared-dashboards/' + GRANT, headers=guest_headers).status == 404
    assert page.request.get(BASE + '/api/datasets/' + DATASET, headers=guest_headers).status == 404
    artifact = Path(os.environ['PRISM_TEST_ARTIFACTS']) / 'prism-external-share-revoked.png'
    page.screenshot(path=str(artifact), full_page=True)
    assert not errors, errors
    print('External browser: empty recipient workspace, scoped charts, linked filters, read-only controls and revocation passed.')
    browser.close()
