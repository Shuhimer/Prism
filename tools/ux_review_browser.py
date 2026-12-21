from browser_navigation import navigation_item
from browser_inputs import select_value
"""Read-only UI audit plus disposable wide-table fixture. Use only a temporary local API."""
import argparse,json,os,shutil,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18086');args=parser.parse_args()
labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/en.json').read_text())
L=lambda key:labels.get(key,key)
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050},locale='en-US');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(args.url.rstrip('/')+'/?view=work')
    expect(page.locator('#main-content')).to_be_visible(timeout=15000)
    def go(key):
        nav=navigation_item(page,L(key))
        nav.click();expect(page.locator('#workspace-navigation-popup')).to_have_count(0)
    def check_icons():
        for button in page.locator('.action-icon:visible').all():
            name=button.get_attribute('aria-label')
            assert name and button.get_attribute('title')==name
            assert not button.inner_text().strip()
            box=button.bounding_box();assert box['width']>=32 and box['height']>=32
    for width in [1440,780,390]:
        page.set_viewport_size({'width':width,'height':1050})
        for key,name in [('차트 빌더','builder'),('Descriptive statistics & distributions','statistics'),('Clustering & dimension reduction','mining'),('데이터 탐색','data'),('데이터 연결·준비','modeler'),('대시보드','dashboard')]:
            go(key)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
            if name=='builder':
                expect(page.locator('main .overview')).to_have_count(0)
                expect(page.locator('.page-intro .help-tip-trigger')).to_have_attribute('aria-expanded','false')
                expect(page.locator('.data-preview [role="grid"]')).to_have_count(0)
                preview=page.locator('.data-preview').get_by_role('button',name=L('펼치기'),exact=False)
                preview.click();expect(page.locator('.data-preview [role="grid"]')).to_be_visible(timeout=15000)
                page.locator('.data-preview').get_by_role('button',name=L('접기'),exact=False).click()
                if width==1440:
                    page.evaluate('window.scrollTo(0,0)')
                    # The initial dataset may open either a single preview or the batch preview.
                    preview=page.locator('.builder-main > .chart-preview, .builder-main > .batch-chart-section')
                    expect(preview).to_be_visible()
                    assert preview.bounding_box()['y']<500
            if name=='dashboard':
                menu=page.get_by_role('button',name=L('Add dashboard object'),exact=True);expect(menu).to_be_visible()
                menu.click();expect(page.get_by_role('menuitem',name=L('텍스트'),exact=True)).to_be_visible();page.keyboard.press('Escape')

            if width==1440 and name=='modeler':
                # New workflows start from the source node; output naming is covered by preparation_review_browser.
                page.get_by_role('button',name=L('자동 정렬'),exact=True).click()
                expect(page.locator('.react-flow__node')).not_to_have_count(0)
                for node in page.locator('.react-flow__node').all():expect(node).to_be_visible()
            if name=='modeler':
                expand=page.get_by_role('button',name=L('Expand graph'),exact=True)
                expand.focus();expand.press('Enter')
                collapse=page.get_by_role('button',name=L('Collapse graph'),exact=True)
                expect(collapse).to_have_attribute('aria-expanded','true')
                collapse.press('Space');expect(expand).to_have_attribute('aria-expanded','false')
                page.get_by_role('button',name=L('전체 보기'),exact=True).click()
            check_icons()
            if name=='mining':
                # Model persistence lives in the collapsed optional model settings.
                settings=page.locator('details.analysis-optional-settings:has(.analysis-persist-option)')
                expect(settings).to_be_visible(timeout=15000)
                if settings.get_attribute('open') is None:settings.locator('> summary').click()
                checkbox=page.get_by_role('checkbox',name=L('모델 보관 · 전체 행 결과 데이터셋 만들기'),exact=True)
                expect(checkbox).to_be_visible()
                box=checkbox.bounding_box();assert 16<=box['width']<=20 and 16<=box['height']<=20,(width,box)
                assert checkbox.locator('xpath=..').evaluate('(n)=>parseFloat(getComputedStyle(n).fontSize)>=12')
            if width==1440 and name in ['builder','statistics','mining']:
                panel=page.locator('.config-panel:visible')
                before=page.locator('.sidebar').bounding_box()
                page.evaluate("window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})")
                after=page.locator('.sidebar').bounding_box()
                assert abs(before['y']-after['y'])<1 and after['height']<=1051
                # Settings follow the single page scroll (context.css); the panel is not a nested scroller.
                assert panel.evaluate('(n)=>getComputedStyle(n).overflowY==="visible" && n.scrollHeight<=n.clientHeight+1')
                save=panel.locator('.save-chart button.primary')
                if save.count():
                    save.scroll_into_view_if_needed();expect(save).to_be_in_viewport()
                page.evaluate('window.scrollTo(0,0)')
            if width==1440:
                for theme in ['light','dark']:
                    page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
                    expect(page.locator('html')).to_have_attribute('data-theme',theme)
                    page.screenshot(path=f'/tmp/prism-ux-{name}-{theme}.png',full_page=False,animations='disabled')
    # Every analysis family and every data-preparation mode, including narrow layouts.
    for width in [1440,780,390]:
        page.set_viewport_size({'width':width,'height':800})
        go('데이터 연결·준비')
        for name in ['전처리','결합 (Join)','가상 피벗']:
            page.locator('.modeler .segmented').get_by_role('button',name=L(name),exact=True).click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
        # Connections and server file imports open from data management in a drawer.
        go('데이터 관리')
        page.get_by_role('button',name=L('Import / Connect'),exact=True).click()
        drawer=page.get_by_role('dialog',name=L('Import / Connect'),exact=True)
        for name in ['데이터 연결','Advanced file import']:
            drawer.locator('.modeler .segmented').get_by_role('button',name=L(name),exact=True).click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
        drawer.get_by_role('button',name=L('Close data registration'),exact=True).click();expect(drawer).to_have_count(0)
        page.locator('.hierarchical-navigation > button').nth(2).click()
        names=page.locator('#workspace-navigation-popup button').evaluate_all('(nodes)=>nodes.map(n=>n.querySelector("span")?.textContent||n.textContent)')
        for name in names:
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
    page.set_viewport_size({'width':1440,'height':1050})
    page.get_by_role('button',name=L('AI 에이전트'),exact=True).click()
    agent=page.get_by_role('complementary',name=L('AI 에이전트'),exact=True)
    expect(agent.locator('.agent-settings')).to_have_count(0)
    context=agent.locator('.agent-context summary')
    if context.count():context.click()
    for width in [1440,390]:
        page.set_viewport_size({'width':width,'height':700})
        agent.evaluate('(n)=>n.scrollTop=n.scrollHeight')
        box=agent.bounding_box();assert box['y']>=0 and box['y']+box['height']<=701 and box['x']>=0,(width,box)
        expect(agent.get_by_role('button',name=L('에이전트 닫기'),exact=True)).to_be_in_viewport()
        if agent.locator('form').count():expect(agent.locator('form button.primary')).to_be_in_viewport()
    agent.get_by_role('button',name=L('에이전트 닫기'),exact=True).click()
    page.set_viewport_size({'width':1440,'height':1050})
    page.get_by_role('button',name=L('설정 열기'),exact=True).click()
    dialog=page.get_by_role('dialog');expect(dialog).to_be_visible()
    # Settings tabs stay in one dialog at every breakpoint (no escape/reopen workaround).
    # Tabs render after the settings shell; collect them only once they exist.
    expect(page.locator('.settings-dialog nav button').first).to_be_visible()
    tab_names=page.locator('.settings-dialog nav button').all_text_contents()
    assert len(tab_names)>=5,tab_names
    for width in [1440,780,390]:
        page.set_viewport_size({'width':width,'height':700})
        for name in tab_names:
            button=page.locator('.settings-dialog nav').get_by_role('button',name=name,exact=True)
            menu=page.locator('.settings-dialog nav').get_by_role('combobox',name=L('설정 메뉴'),exact=True)
            if button.is_visible():
                button.click()
                expect(button).to_have_attribute('aria-current','page')
            else:
                # Narrow layouts replace the tab list with a searchable menu.
                menu.click();page.get_by_role('option',name=name,exact=True).click()
                expect(menu).to_have_value(name)
            expect(page.locator('.settings-dialog')).to_be_visible()
            expect(page.get_by_role('dialog')).to_have_count(1)
            expect(page.get_by_role('button',name=L('설정 닫기'),exact=True)).to_be_in_viewport()
            check_icons()
            content=page.locator('.settings-content')
            assert content.evaluate('(n)=>n.scrollWidth<=n.clientWidth+1'),(width,name,'content overflow')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
            content.evaluate('(n)=>n.scrollTop=n.scrollHeight')
            expect(page.get_by_role('button',name=L('설정 닫기'),exact=True)).to_be_in_viewport()
            if name==L('AI 모델 설정'):
                expect(content.locator('.agent-models-form')).to_be_visible()
                if width==1440:assert content.locator('.agent-models-form').bounding_box()['width']>=content.bounding_box()['width']*.85
                model_name=content.get_by_label(L('이름'),exact=True);saved_name=model_name.input_value()
                model_name.fill('Unsaved model draft')
                content.evaluate('(n)=>n.scrollTop=n.scrollHeight')
                expect(content.locator('.agent-models-form button[type=submit]')).to_be_in_viewport()
                model_name.fill(saved_name)  # Restore so the next tab change does not ask to discard.
                page.screenshot(path=f'/tmp/prism-settings-models-{width}.png')
    page.set_viewport_size({'width':1440,'height':700})
    nav=page.locator('.settings-dialog nav')
    nav.get_by_role('button',name=L('내 프로필'),exact=True).click()
    display=page.get_by_label(L('표시 이름'),exact=True)
    original=display.input_value();display.fill('Draft profile')
    # Leaving a tab with unsaved edits asks first: keep stays on the draft, discard resets and continues.
    unsaved=page.get_by_role('alertdialog',name=L('Unsaved settings'),exact=True)
    nav.get_by_role('button',name=L('AI 모델 설정'),exact=True).click()
    unsaved.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(unsaved).to_have_count(0)
    expect(nav.get_by_role('button',name=L('내 프로필'),exact=True)).to_have_attribute('aria-current','page')
    expect(display).to_have_value('Draft profile')
    nav.get_by_role('button',name=L('AI 모델 설정'),exact=True).click()
    unsaved.get_by_role('button',name=L('Discard changes'),exact=True).click();expect(unsaved).to_have_count(0)
    expect(nav.get_by_role('button',name=L('AI 모델 설정'),exact=True)).to_have_attribute('aria-current','page')
    nav.get_by_role('button',name=L('내 프로필'),exact=True).click();expect(display).to_have_value(original)
    page.keyboard.press('Escape');expect(page.get_by_role('dialog')).not_to_be_visible()
    page.set_viewport_size({'width':1440,'height':1050})
    # Search/filter a column outside the current window; the backend must use all rows.
    name='UX-wide-'+str(time.time_ns())+'.csv'
    csv=','.join(f'c{i}' for i in range(325))+'\n'+''.join(','.join([str(i)]*325)+'\n' for i in range(80))
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':name,'mimeType':'text/csv','buffer':csv.encode()}},timeout=120000);assert response.ok,response.text()
    page.reload();go('데이터 탐색');page.locator('.dataset-list').get_by_role('button').filter(has_text=name).click()
    viewport=page.locator('.dataset-viewport');expect(viewport.get_by_role('grid')).to_have_attribute('aria-colcount','326',timeout=15000)
    # Both axes must reach the actual final cell without rendering the full dataset.
    scroller=viewport.locator('.virtual-table')
    assert scroller.evaluate('(n)=>n.scrollWidth>n.clientWidth && n.scrollHeight>n.clientHeight && n.offsetWidth-n.clientWidth>=12 && n.offsetHeight-n.clientHeight>=12')
    scroller.evaluate('(n)=>{n.scrollLeft=n.scrollWidth;n.scrollTop=n.scrollHeight}')
    expect(viewport.locator('tbody tr[aria-rowindex="81"] td[aria-colindex="326"]')).to_have_text('79',timeout=15000)
    assert viewport.get_by_role('gridcell').count()<300
    scroller.evaluate('(n)=>{n.scrollLeft=0;n.scrollTop=0}')
    expect(viewport.locator('tbody tr[aria-rowindex="2"] td[aria-colindex="2"]')).to_have_text('0',timeout=15000)
    trigger=viewport.get_by_role('button',name=L('Filter and sort'),exact=True);trigger.click()
    dialog=page.get_by_role('dialog',name=L('Filter and sort'),exact=True)
    dialog.get_by_label(L('Filter column'),exact=True).fill('c324')
    select_value(dialog.get_by_label(L('Filter column'),exact=True),'c324')
    select_value(dialog.get_by_label(L('Filter condition'),exact=True),'gt')
    dialog.get_by_label(L('Filter value'),exact=True).fill('70')
    dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
    expect(viewport.get_by_role('grid')).to_have_attribute('aria-rowcount','10',timeout=15000)
    select_value(dialog.get_by_label(L('Add sort column'),exact=True),'c324')
    select_value(dialog.get_by_label(L('Sort direction: {0}').replace('{0}','c324'),exact=True),'desc')
    expect(viewport.locator('tbody tr').first.locator('td').first).to_have_text('79',timeout=15000)
    page.keyboard.press('Escape');expect(dialog).not_to_be_visible();expect(trigger).to_be_focused()
    assert viewport.get_by_role('gridcell').count()<300
    # Schema is a complete local result; it must have the same table operations.
    page.get_by_role('tab',name=L('컬럼 정보'),exact=True).click()
    expect(page.locator('main .virtual-table-container')).to_have_count(1)
    table=page.locator('main .virtual-table-container').first
    schema_filter=table.get_by_role('button',name=L('Filter {0}').replace('{0}',L('Column')),exact=True)
    schema_filter.click()
    dialog=page.get_by_role('dialog',name=L('Filter and sort'),exact=True)
    expect(dialog.get_by_label(L('Filter column'),exact=True)).to_have_attribute('data-value','Column')
    expect(dialog.get_by_label(L('Filter value'),exact=True)).to_be_focused()
    select_value(dialog.get_by_label(L('Filter condition'),exact=True),'eq')
    dialog.get_by_label(L('Filter value'),exact=True).fill('c324')
    dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
    expect(table.get_by_role('grid')).to_have_attribute('aria-rowcount','2')
    page.keyboard.press('Escape')
    # Data meaning uses a consistent disclosure and a keyboard-operable form.
    page.locator('.dataset-semantics>summary').click()
    expect(page.get_by_label(L('Observation unit'),exact=True)).to_be_visible()
    page.screenshot(path='/tmp/prism-ux-data-context.png',full_page=False)
    assert not errors,errors
    browser.close()
    print('PASS: six screens at 1440/780/390px; light/dark; all settings tabs; 325-column server filters/sort; local result filtering; keyboard focus and dialog close; long-page sticky panels, AI composer and visible DAG nodes')
