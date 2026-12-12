"""Verify quiet dashboard chrome without losing linked exploration or saved titles.
Run against a disposable local server seeded by dashboard_toolbar_browser.py.
"""
import argparse, copy, os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_dashboard import wait_for_report_charts
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/dashboard-content');args=parser.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1600,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 board=next(board for board in page.request.get(args.url+'/api/dashboards').json() if board['id']=='toolbar-qa');original_widgets=copy.deepcopy(board['widgets']);next(widget for widget in board['widgets'] if widget['id']=='w1')['layout']['w']=520
 saved=page.request.put(args.url+'/api/dashboards/toolbar-qa',data={'name':board['name'],'widgets':board['widgets'],'revision':board['revision']});assert saved.ok,saved.text()
 page.goto(args.url+'?board=toolbar-qa')
 expect(page.locator('.canvas-item')).to_have_count(9)
 expect(page.locator('.chart-canvas').first).to_be_visible(timeout=20000)
 # Bring all nine objects into view before counting lazily mounted headings.
 page.get_by_role('button',name='전체 위젯 맞춤',exact=True).click()
 expect(page.locator('.widget-heading h3')).to_have_count(8)
 expect(page.locator('.widget-selector')).to_have_count(0)
 expect(page.locator('.dashboard-widget .chart-caption')).to_have_count(0)
 expect(page.locator('.dashboard-widget').get_by_label('차트 렌더러',exact=True)).to_have_count(0)
 first=page.locator('[data-widget-id="w0"]');first.hover()
 first.get_by_role('button',name='항목 선택',exact=True).click()
 selector=first.get_by_role('combobox');expect(selector).to_be_visible()
 selector.select_option(index=1);expect(page.locator('.dashboard-links')).to_be_visible()
 page.get_by_role('button',name='전체 초기화',exact=True).click()
 first.get_by_role('button',name='항목 선택',exact=True).click()
 item=page.locator('.canvas-item').first
 item.locator('.canvas-item-bar').click()
 x_before=item.evaluate('(el)=>parseFloat(el.style.left)');y_before=item.evaluate('(el)=>parseFloat(el.style.top)')
 item.focus();page.keyboard.press('ArrowRight');page.keyboard.press('Shift+ArrowDown')
 expect(page.locator('.canvas-geometry')).to_contain_text('방향키를 누르면 10픽셀')
 assert item.evaluate('(el)=>parseFloat(el.style.left)')==x_before+10
 assert item.evaluate('(el)=>parseFloat(el.style.top)')==y_before+1
 align=page.locator('.canvas-align-tools');expect(align).to_be_visible()
 align.locator('summary').click()
 page.screenshot(path=str(out/'canvas-alignment.png'))
 toggle=page.get_by_role('checkbox',name='위젯 제목 표시',exact=True)
 expect(toggle).to_be_checked();toggle.uncheck()
 expect(first.get_by_role('heading',name='월별 매출 추이',exact=True)).to_have_count(0)
 page.wait_for_timeout(1800)
 stored=next(board for board in page.request.get(args.url+'/api/dashboards').json() if board['id']=='toolbar-qa');placed=next(widget for widget in stored['widgets'] if widget['id']=='w0')['layout']
 assert placed['x']==x_before+10 and placed['y']==y_before+1 and placed['w']==390,placed
 page.reload()
 expect(page.locator('[data-widget-id="w0"]').get_by_role('heading',name='월별 매출 추이',exact=True)).to_have_count(0)
 page.locator('.canvas-item').first.locator('.canvas-item-bar').click()
 page.get_by_role('checkbox',name='위젯 제목 표시',exact=True).check()
 item=page.locator('.canvas-item').filter(has=page.locator('[data-widget-id="w0"]'))
 align=page.locator('.canvas-align-tools');align.locator('summary').click()
 align.get_by_label('기준 위젯',exact=True).select_option(label='지역별 매출')
 align.get_by_role('button',name='오른쪽 맞춤',exact=True).click()
 reference=page.locator('.canvas-item').filter(has=page.locator('[data-widget-id="w1"]'))
 aligned_right=item.evaluate('(el)=>parseFloat(el.style.left)+parseFloat(el.style.width)');reference_right=reference.evaluate('(el)=>parseFloat(el.style.left)+parseFloat(el.style.width)')
 assert aligned_right==reference_right,(aligned_right,reference_right)
 align.get_by_role('button',name='너비 맞추기',exact=True).click()
 assert item.evaluate('(el)=>parseFloat(el.style.width)')==520
 page.wait_for_timeout(1800)
 stored=next(board for board in page.request.get(args.url+'/api/dashboards').json() if board['id']=='toolbar-qa');placed=next(widget for widget in stored['widgets'] if widget['id']=='w0')['layout']
 assert placed['x']==534 and placed['w']==520,placed
 page.get_by_label('너비',exact=True).fill('390')
 page.locator('.canvas-geometry').get_by_role('button',name='적용',exact=True).click()
 expect(item).to_have_css('width','390px')
 align.get_by_role('button',name='위치 맞바꾸기',exact=True).click()
 assert item.evaluate('(el)=>parseFloat(el.style.left)')==404
 assert reference.evaluate('(el)=>parseFloat(el.style.left)')==534
 page.screenshot(path=str(out/'canvas-swap.png'))
 page.wait_for_timeout(1800)
 swapped=next(board for board in page.request.get(args.url+'/api/dashboards').json() if board['id']=='toolbar-qa');layouts={widget['id']:widget['layout'] for widget in swapped['widgets'] if widget['id'] in {'w0','w1'}}
 assert (layouts['w0']['x'],layouts['w0']['y'],layouts['w0']['w'],layouts['w0']['z'])==(404,0,390,1),layouts
 assert (layouts['w1']['x'],layouts['w1']['y'],layouts['w1']['w'],layouts['w1']['z'])==(534,1,520,2),layouts
 reset=page.request.put(args.url+'/api/dashboards/toolbar-qa',data={'name':swapped['name'],'widgets':original_widgets,'revision':swapped['revision']});assert reset.ok,reset.text()
 page.reload()
 page.goto(args.url+'?view=report&board=toolbar-qa')
 expect(page.locator('.chart-canvas').first).to_be_visible(timeout=20000)
 # Bring all nine objects into view before counting lazily mounted headings.
 page.get_by_role('button',name='한 화면 맞춤',exact=True).click()
 expect(page.locator('.widget-heading h3')).to_have_count(8)
 layout=page.locator('.report-heading').get_by_role('group',name='보고 화면')
 expect(layout.get_by_role('button',name='캔버스',exact=True)).to_have_attribute('aria-pressed','true')
 # A home report provides linked exploration and has no mounted agent conversation.
 expect(page.locator('.dashboard-widget button[aria-label$="AI에게 질문"]')).to_have_count(0)
 expect(page.locator('.canvas-controls .dashboard-filter-hint')).to_be_visible()
 layout.get_by_role('button',name='읽기 보기',exact=True).click()
 expect(page.locator('.report-reading')).to_be_visible()
 expect(page.locator('.report-context-row .dashboard-filter-hint')).to_be_visible()
 layout.get_by_role('button',name='캔버스',exact=True).click()
 expect(page.locator('.canvas-stage')).to_be_visible()
 expect(page.get_by_role('button',name='한 화면 맞춤',exact=True)).to_have_attribute('aria-pressed','true')
 expect(page.locator('.dashboard-table-widget')).to_be_visible()
 page.wait_for_timeout(1600)
 for theme in ['light','dark']:
  page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
  page.mouse.move(0,0);page.wait_for_timeout(350)
  page.screenshot(path=str(out/f'report-{theme}.png'))
 table=page.locator('.dashboard-table-widget');table.scroll_into_view_if_needed()
 expect(table.locator('table')).to_be_visible()
 expect(table.locator('.virtual-table-navigation')).to_have_count(0)
 table.hover();table.get_by_role('button',name='행 이동',exact=True).click()
 expect(table.locator('.virtual-table-navigation')).to_be_visible()
 table.get_by_role('button',name='행 이동',exact=True).click()
 table.get_by_role('button',name='region 필터',exact=True).click()
 expect(page.get_by_role('dialog')).to_be_visible();page.get_by_role('dialog').get_by_role('button',name='닫기',exact=True).focus();page.keyboard.press('Escape');expect(page.get_by_role('dialog')).to_have_count(0)
 table.locator('td.selectable-cell').first.click()
 expect(page.locator('.dashboard-links')).to_be_visible()
 wait_for_report_charts(page,8)
 page.wait_for_timeout(600)
 page.mouse.move(0,0)
 page.screenshot(path=str(out/'table-linked.png'))
 assert not errors,errors
 browser.close()
 print('PASS: title defaults, toggle/save/reload, report titles, hidden repetitive chrome, chart selection, table header filter and linked cell selection')
