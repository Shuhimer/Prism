"""Type immediately in the real column combobox; no separate search-field click."""
from browser_navigation import navigation_item
import argparse,os,shutil
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    columns=[f'column_{i:03d}' for i in range(350)]+['매출금액']
    csv=','.join(columns)+'\n'+'\n'.join(','.join(str(i+j) for j in range(len(columns))) for i in range(12))
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Column search QA.csv','mimeType':'text/csv','buffer':csv.encode()}})
    assert response.ok,response.text()
    page.goto(args.url.rstrip('/')+'/?view=work');page.locator('#library-data-tab').click();page.locator('.library-search input').fill('Column search QA');page.locator('.dataset-list button').filter(has_text='Column search QA').first.click()
    navigation_item(page,'차트 빌더').click()
    control=page.get_by_role('combobox',name='범주',exact=True)
    expect(control).to_be_visible();control.click();page.keyboard.type('349')
    expect(page.locator('.search-select-popup').get_by_role('option')).to_have_count(1)
    page.keyboard.press('Enter');expect(control).to_have_attribute('data-value','column_349');expect(control).to_have_attribute('aria-expanded','false')
    control.click();page.keyboard.type('missing-column');expect(page.get_by_text('검색 결과 없음',exact=True)).to_be_visible()
    page.keyboard.press('Escape');expect(control).to_have_attribute('data-value','column_349')
    # Browser composition events plus committed Korean text: Enter during composition must not select.
    control.click();control.dispatch_event('compositionstart');page.keyboard.insert_text('매출');control.press('Enter')
    expect(control).to_have_attribute('aria-expanded','true');control.dispatch_event('compositionend');control.press('Enter')
    expect(control).to_have_attribute('data-value','매출금액')
    control.click();page.keyboard.type('column_34');page.keyboard.press('ArrowDown');page.keyboard.press('Enter');expect(control).to_have_attribute('data-value','column_341')
    control.click();page.keyboard.type('349');page.keyboard.press('Tab');expect(control).to_have_attribute('data-value','column_341');expect(control).to_have_attribute('aria-expanded','false')
    for theme,width in [('light',1440),('dark',1440),('light',390)]:
        page.evaluate('(v)=>document.documentElement.dataset.theme=v',theme);page.set_viewport_size({'width':width,'height':900})
        control.scroll_into_view_if_needed();control.click();page.keyboard.type('349')
        option=page.get_by_role('option',name='# column_349',exact=True);expect(option).to_be_visible();expect(option).to_be_in_viewport()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        option.click();expect(control).to_have_attribute('data-value','column_349')
    page.set_viewport_size({'width':1440,'height':1050})
    navigation_item(page,'데이터 탐색').click()
    page.locator('.chart-draft-dialog').get_by_role('button',name='변경사항 버리기',exact=True).click()
    page.get_by_role('button',name='필터 및 정렬',exact=True).click()
    dialog=page.get_by_role('dialog')
    dialog.get_by_role('combobox',name='필터 컬럼',exact=True).click()
    page.keyboard.type('349');page.keyboard.press('Escape')
    expect(dialog).to_be_visible();expect(dialog.get_by_role('combobox',name='필터 컬럼',exact=True)).to_have_attribute('aria-expanded','false')
    page.keyboard.press('Escape');expect(dialog).not_to_be_visible()
    navigation_item(page,'기술통계·분포').click()
    group=page.get_by_role('group',name='요약할 컬럼',exact=True);group.focus();page.keyboard.type('349')
    expect(page.get_by_role('searchbox',name='요약할 컬럼 검색',exact=True)).to_have_value('349')
    expect(group.get_by_role('checkbox')).to_have_count(1)
    assert not errors,errors
    browser.close();print('PASS: 351-column direct typing, Korean composition guard, arrows/Enter/Escape/Tab, selection preservation, light/dark/mobile popup and multi-feature list typing')
