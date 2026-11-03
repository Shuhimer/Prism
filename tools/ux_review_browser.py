"""Read-only UI audit plus disposable wide-table fixture. Use only a temporary local API."""
import argparse,json,os,shutil,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18086');args=parser.parse_args()
labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/en.json').read_text())
L=lambda key:labels.get(key,key)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050},locale='en-US');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(args.url);page.wait_for_timeout(1200)
    def go(key):
        nav=page.locator('.sidebar nav').get_by_role('button',name=L(key),exact=True)
        if not page.locator('.sidebar').is_visible():page.get_by_role('button',name=L('메뉴 열기'),exact=True).click()
        if key in ['Descriptive statistics & distributions','Clustering & dimension reduction'] and page.locator('.analysis-navigation').get_attribute('open') is None:page.locator('.analysis-navigation summary').click()
        nav.click();page.wait_for_timeout(450)
    for width in [1440,780,390]:
        page.set_viewport_size({'width':width,'height':1050})
        for key,name in [('차트 빌더','builder'),('Descriptive statistics & distributions','statistics'),('Clustering & dimension reduction','mining'),('데이터 탐색','data'),('데이터 연결·준비','modeler'),('대시보드','dashboard')]:
            go(key)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
            if width==1440:
                for theme in ['light','dark']:
                    page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
                    page.wait_for_timeout(100);page.screenshot(path=f'/tmp/prism-ux-{name}-{theme}.png',full_page=True)
    page.set_viewport_size({'width':1440,'height':1050})
    page.get_by_role('button',name=L('설정 열기'),exact=True).click()
    dialog=page.get_by_role('dialog');expect(dialog).to_be_visible()
    # Every personal/admin settings section must remain reachable without page overflow.
    tab_names=page.locator('.settings-dialog nav button').all_text_contents()
    for name in tab_names:
        if not page.locator('.settings-dialog').count():
            page.keyboard.press('Escape')
            page.get_by_role('button',name=L('설정 열기'),exact=True).click()
        page.locator('.settings-dialog nav').get_by_role('button',name=name,exact=True).click();page.wait_for_timeout(150)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    page.keyboard.press('Escape');expect(page.get_by_role('dialog')).not_to_be_visible()
    # Search/filter a column outside the current window; the backend must use all rows.
    name='UX-wide-'+str(time.time_ns())+'.csv'
    csv=','.join(f'c{i}' for i in range(325))+'\n'+''.join(','.join([str(i)]*325)+'\n' for i in range(80))
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':name,'mimeType':'text/csv','buffer':csv.encode()}});assert response.ok,response.text()
    page.reload();go('데이터 탐색');page.locator('.dataset-list').get_by_role('button').filter(has_text=name).click()
    viewport=page.locator('.dataset-viewport');expect(viewport.get_by_role('grid')).to_have_attribute('aria-colcount','326',timeout=15000)
    trigger=viewport.get_by_role('button',name=L('Filter and sort'),exact=True);trigger.click()
    dialog=page.get_by_role('dialog',name=L('Filter and sort'),exact=True)
    dialog.get_by_role('searchbox',name=L('{0} 검색').replace('{0}',L('Filter column')),exact=True).fill('c324')
    dialog.get_by_label(L('Filter column'),exact=True).select_option('c324')
    dialog.get_by_label(L('Filter condition'),exact=True).select_option('gt')
    dialog.get_by_label(L('Filter value'),exact=True).fill('70')
    dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
    expect(viewport.get_by_role('grid')).to_have_attribute('aria-rowcount','10',timeout=15000)
    dialog.get_by_label(L('Sort column'),exact=True).select_option('c324')
    dialog.get_by_label(L('Sort direction'),exact=True).select_option('desc')
    expect(viewport.locator('tbody tr').first.locator('td').first).to_have_text('79',timeout=15000)
    page.keyboard.press('Escape');expect(dialog).not_to_be_visible();expect(trigger).to_be_focused()
    assert viewport.get_by_role('gridcell').count()<300
    # Schema is a complete local result; it must have the same table operations.
    page.get_by_role('button',name=L('컬럼 정보'),exact=True).click()
    expect(page.locator('main .virtual-table-container')).to_have_count(1)
    table=page.locator('main .virtual-table-container').first
    schema_filter=table.get_by_role('button',name=L('Filter {0}').replace('{0}',L('컬럼 이름')),exact=True)
    schema_filter.click()
    dialog=page.get_by_role('dialog',name=L('Filter and sort'),exact=True)
    expect(dialog.get_by_label(L('Filter column'),exact=True)).to_have_value('컬럼 이름')
    expect(dialog.get_by_label(L('Filter value'),exact=True)).to_be_focused()
    dialog.get_by_label(L('Filter condition'),exact=True).select_option('eq')
    dialog.get_by_label(L('Filter value'),exact=True).fill('c324')
    dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
    expect(table.get_by_role('grid')).to_have_attribute('aria-rowcount','2')
    page.keyboard.press('Escape')
    # Data meaning uses a consistent disclosure and a keyboard-operable form.
    page.locator('.dataset-semantics>summary').click()
    expect(page.get_by_label(L('Observation unit'),exact=True)).to_be_visible()
    page.screenshot(path='/tmp/prism-ux-data-context.png',full_page=True)
    assert not errors,errors
    browser.close()
    print('PASS: six screens at 1440/780/390px; light/dark; all settings tabs; 325-column server filters/sort; local result filtering; keyboard focus and dialog close')
