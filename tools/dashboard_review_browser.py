"""Disposable real-API dashboard interactions and PNG regression checks.

Seeds nine widgets via the existing toolbar acceptance, then tests geometry,
draft autosave, linked edits and an export held behind a real chart request.
"""
import io,json,subprocess,sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness


def run(url,provider,out,rows):
 subprocess.run([sys.executable,str(harness.ROOT/'tools/dashboard_toolbar_browser.py'),'--url',url],check=True)
 subprocess.run([sys.executable,str(harness.ROOT/'tools/dashboard_content_browser.py'),'--url',url,'--output',str(out/'content')],check=True)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  p=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];posts=[];writes=[]
  p.on('pageerror',lambda error:errors.append(str(error)))
  passive_warnings=[];p.on('console',lambda message:passive_warnings.append(message.text) if 'passive event listener' in message.text.lower() else None)
  p.on('request',lambda request:posts.append(request.post_data_json) if request.url.endswith('/chart') and request.method=='POST' else None)
  p.on('request',lambda request:writes.append(request.post_data_json) if request.url.endswith('/api/dashboards/toolbar-qa') and request.method=='PUT' else None)
  board_url=url+'/api/dashboards/toolbar-qa'
  def stored():return next(board for board in p.request.get(url+'/api/dashboards').json() if board['id']=='toolbar-qa')
  def settle():
   # This check expects every widget, including those below the viewport. Wake the
   # deferred data wrappers just as a full-board export does before counting charts.
   p.wait_for_function('''() => {
     const report = document.querySelector('#dashboard-export');
     if (!report) return false;
     report.querySelectorAll('[data-chart-deferred="true"]').forEach(node => node.dispatchEvent(new Event('prism-render-chart')));
     return report.querySelectorAll('.chart-canvas').length === 8;
   }''',timeout=30000)
   expect(p.locator('#dashboard-export .loading')).to_have_count(0,timeout=30000)
   expect(p.locator('#dashboard-export [aria-busy="true"]:not([data-chart-deferred="true"])')).to_have_count(0,timeout=30000)
   expect(p.locator('#dashboard-export .chart-canvas[data-chart-ready="false"]:not([data-chart-deferred="true"])')).to_have_count(0,timeout=30000)
   expect(p.locator('#dashboard-export [role=alert]')).to_have_count(0)
  def wait_saved(predicate):
   for _ in range(100):
    if predicate(stored()):return
    p.wait_for_timeout(100)
   raise AssertionError('Expected server-side board change was not saved')
  p.goto(url+'/?board=toolbar-qa');expect(p.locator('.canvas-item')).to_have_count(9);settle()
  # Empty in-progress names never reach the autosave API.
  name=p.get_by_role('textbox',name='대시보드 이름',exact=True);original=name.input_value();before=len(writes)
  name.fill('');expect(name).to_have_attribute('aria-invalid','true');p.wait_for_timeout(650)
  assert len(writes)==before and stored()['name']==original
  name.press('Escape');expect(name).to_have_value(original)
  name.fill('대시보드 동작 검증');name.press('Enter');wait_saved(lambda board:board['name']=='대시보드 동작 검증')
  # Cancelled pointer gestures retain coordinates and do not shift the hit target.
  item=p.locator('.canvas-item').filter(has=p.locator('[data-widget-id="w0"]'))
  stage=p.locator('.canvas-stage');bar=item.locator('.canvas-item-bar');before_layout=stored()['widgets'][0]['layout'];stage_y=stage.bounding_box()['y']
  box=bar.bounding_box();x=box['x']+12;y=box['y']+box['height']/2
  p.mouse.move(x,y);p.mouse.down();p.wait_for_timeout(100)
  assert abs(stage.bounding_box()['y']-stage_y)<1,'Selecting on pointerdown shifted the canvas'
  p.mouse.move(x+55,y+40,steps=4);p.keyboard.press('Escape');p.mouse.up();p.wait_for_timeout(650)
  assert stored()['widgets'][0]['layout']==before_layout
  box=bar.bounding_box();p.mouse.move(box['x']+12,box['y']+10);p.mouse.down();p.mouse.move(box['x']+45,box['y']+35,steps=3)
  stage.dispatch_event('pointercancel',{'pointerId':1});p.mouse.up();p.wait_for_timeout(650)
  assert stored()['widgets'][0]['layout']==before_layout
  # Focused widget arrows work, while child inputs keep their own keyboard behavior.
  item.focus();item.press('ArrowRight');wait_saved(lambda board:board['widgets'][0]['layout']['x']==before_layout['x']+10)
  item.press('Shift+ArrowLeft');wait_saved(lambda board:board['widgets'][0]['layout']['x']==before_layout['x']+9)
  p.get_by_label('X 위치',exact=True).fill(str(before_layout['x']));p.get_by_role('button',name='적용',exact=True).click();wait_saved(lambda board:board['widgets'][0]['layout']['x']==before_layout['x'])
  p.get_by_role('button',name='선택 해제',exact=True).click()
  # Canvas zoom owns Ctrl+wheel; browser zoom must not receive the same gesture.
  p.evaluate("document.addEventListener('wheel',event=>window.dashboardWheel={ctrl:event.ctrlKey,prevented:event.defaultPrevented})")
  area=stage.bounding_box();p.mouse.move(area['x']+3,area['y']+3);p.keyboard.down('Control');p.mouse.wheel(0,-120);p.keyboard.up('Control');p.wait_for_timeout(100)
  assert p.evaluate('window.dashboardWheel')=={'ctrl':True,'prevented':True}
  assert not passive_warnings,passive_warnings
  p.get_by_role('button',name='가로폭 맞춤',exact=True).click()

  # A new empty image is a persisted shelf draft, never an invalid placed image.
  p.locator('.dashboard-toolbar-actions').get_by_role('button',name='객체 추가',exact=True).click();p.get_by_role('menuitem',name='이미지',exact=True).click()
  dialog=p.get_by_role('dialog',name='캔버스 위젯 편집',exact=True)
  wait_saved(lambda board:any(widget.get('kind')=='image' and widget.get('content')=='' and widget.get('placed') is False for widget in board['widgets']))
  dialog.get_by_role('button',name='취소',exact=True).click()
  shelf=p.locator('.shelf-card').filter(has=p.get_by_text('image',exact=True))
  expect(shelf.get_by_role('button',name='배치',exact=True)).to_be_disabled()
  assert shelf.get_attribute('draggable')=='false'
  shelf.get_by_role('button',name='image 편집',exact=True).click()
  image=io.BytesIO();Image.new('RGB',(120,60),(24,94,166)).save(image,format='PNG')
  dialog.locator('input[type=file]').set_input_files({'name':'dashboard-test.png','mimeType':'image/png','buffer':image.getvalue()})
  expect(dialog.locator('img')).to_be_visible();dialog.get_by_role('button',name='저장',exact=True).click()
  expect(shelf.get_by_role('button',name='배치',exact=True)).to_be_enabled()
  image_id=next(widget['id'] for widget in stored()['widgets'] if widget.get('kind')=='image')
  shelf.get_by_role('button',name='배치',exact=True).click();wait_saved(lambda board:any(widget['id']==image_id and widget.get('placed') is True for widget in board['widgets']))
  # Remove the test object and retain the populated report fixture.
  shelf.get_by_role('button',name='image 삭제',exact=True).click();wait_saved(lambda board:len(board['widgets'])==9)
  # Create, edit, place and reload a real Markdown widget so text rendering
  # and persisted authoring are reviewed alongside the chart/table fixture.
  p.locator('.dashboard-toolbar-actions').get_by_role('button',name='객체 추가',exact=True).click()
  p.get_by_role('menuitem',name='Markdown',exact=True).click()
  markdown_dialog=p.get_by_role('dialog',name='캔버스 위젯 편집',exact=True)
  p.route('**/report-preview-image.png',lambda route:route.fulfill(content_type='image/png',body=image.getvalue()))
  markdown_body='# Round two notes\n\n- Review **verified**\n- Filters retained\n\n| Region | Sales |\n| --- | ---: |\n| Seoul | 42 |\n\n![Map](/report-preview-image.png)\n\n<mark>Notes</mark>'
  markdown_dialog.locator('textarea').fill(markdown_body)
  markdown_dialog.get_by_role('button',name='저장',exact=True).click()
  wait_saved(lambda board:any(widget.get('kind')=='markdown' and widget.get('content')==markdown_body and widget.get('placed') is False for widget in board['widgets']))
  markdown_widget=next(widget for widget in stored()['widgets'] if widget.get('kind')=='markdown')
  markdown_shelf=p.locator('.shelf-card').first
  markdown_shelf.get_by_role('button',name='배치',exact=True).click()
  wait_saved(lambda board:any(widget['id']==markdown_widget['id'] and widget.get('placed') is True for widget in board['widgets']))
  markdown_canvas=p.locator('.canvas-item').filter(has=p.get_by_role('heading',name='Round two notes',exact=True))
  expect(markdown_canvas).to_be_visible()
  expect(markdown_canvas.get_by_role('cell',name='42')).to_be_visible()
  expect(markdown_canvas.get_by_role('img',name='Map')).to_be_visible()
  expect(markdown_canvas).to_contain_text('<mark>Notes</mark>')
  expect(markdown_canvas.locator('mark')).to_have_count(0)
  markdown_canvas.locator('.canvas-content-widget').get_by_role('button',name='위젯 편집',exact=True).click()
  markdown_dialog.locator('textarea').fill('# Round two notes\n\n- **Edited and saved**')
  markdown_dialog.get_by_role('button',name='저장',exact=True).click()
  wait_saved(lambda board:any(widget['id']==markdown_widget['id'] and widget.get('content')=='# Round two notes\n\n- **Edited and saved**' for widget in board['widgets']))
  p.reload();markdown_canvas=p.locator('.canvas-item').filter(has=p.get_by_role('heading',name='Round two notes',exact=True));expect(markdown_canvas).to_be_visible()
  p.set_viewport_size({'width':780,'height':900});p.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))")
  markdown_canvas.scroll_into_view_if_needed();p.wait_for_timeout(200)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  p.screenshot(path=str(out/'r02-dark-medium-markdown.png'))
  markdown_canvas.locator('.canvas-content-widget').get_by_role('button',name='위젯 삭제',exact=True).click()
  wait_saved(lambda board:len(board['widgets'])==9)
  p.set_viewport_size({'width':1600,'height':1100});p.evaluate("document.documentElement.dataset.theme='light';window.dispatchEvent(new Event('prism-theme-change'))")
  p.get_by_role('button',name='가로폭 맞춤',exact=True).click();p.evaluate('window.scrollTo(0,0)')
  table=p.locator('.dashboard-table-widget[data-widget-id="w8"]')
  table.get_by_role('button',name='표 편집',exact=True).click()
  table_dialog=p.get_by_role('dialog',name='테이블 위젯 편집',exact=True)
  table_dialog.get_by_label('표 제목',exact=True).fill('실적 상세 · Round 4')
  table_dialog.get_by_role('button',name='저장',exact=True).click()
  wait_saved(lambda board:any(widget['id']=='w8' and widget['config']['title']=='실적 상세 · Round 4' for widget in board['widgets']))
  p.reload();expect(p.locator('.canvas-item')).to_have_count(9);settle()
  table=p.locator('.dashboard-table-widget[data-widget-id="w8"]')
  expect(table).to_have_attribute('aria-label','실적 상세 · Round 4')
  p.screenshot(path=str(out/'r04-table-edited-reloaded.png'))
  # Styling edits preserve source selection and issue zero new chart calculations.
  card=p.locator('.dashboard-widget[data-widget-id="w1"]');card.get_by_role('button',name='항목 선택',exact=True).click()
  card.get_by_role('combobox').select_option(index=1);expect(p.locator('.filter-chip')).to_have_count(1);settle()
  card.get_by_role('button',name='차트 편집',exact=True).click();chart_dialog=p.get_by_role('dialog',name='차트 편집',exact=True)
  expect(chart_dialog.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  before=len(posts);chart_dialog.get_by_label('차트 제목',exact=True).fill('지역 매출 · 제목 변경')
  chart_dialog.get_by_role('button',name='저장',exact=True).click();p.wait_for_timeout(700)
  assert len(posts)==before,'Title-only edit recomputed dashboard data'
  expect(p.locator('.filter-chip')).to_have_count(1)
  # A new data mapping hides the old result. PNG must wait for the delayed chart.
  held=[];blocking=[False]
  def chart_route(route):
   body=route.request.post_data_json
   if blocking[0] and body.get('x')=='region' and body.get('y')=='cost':held.append(route)
   else:route.continue_()
  p.route('**/api/datasets/*/chart',chart_route)
  card.get_by_role('button',name='차트 편집',exact=True).click();expect(chart_dialog.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  from browser_inputs import select_value
  labels=json.loads((harness.ROOT/'frontend/src/locales/ko.json').read_text())
  select_value(chart_dialog.get_by_role('combobox',name='측정값',exact=True),'cost')
  expect(chart_dialog.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  blocking[0]=True;chart_dialog.get_by_role('button',name='저장',exact=True).click()
  expect(card.locator('.loading')).to_be_visible();expect(card.locator('.chart-canvas')).to_have_count(0)
  for _ in range(100):
   if held:break
   p.wait_for_timeout(50)
  assert held
  p.wait_for_timeout(250)
  downloads=[];p.on('download',lambda download:downloads.append(download))
  p.get_by_role('button',name='내보내기',exact=True).click();p.get_by_role('button',name='대시보드 PNG',exact=True).click()
  p.wait_for_timeout(300);assert not downloads,'PNG captured an unfinished chart'
  expect(p.locator('#dashboard-export .dashboard-links:not(.filtering)')).not_to_be_visible()
  assert p.locator('#dashboard-export .table-column-filter').first.evaluate('(node)=>getComputedStyle(node).visibility')=='hidden'
  assert p.locator('#dashboard-export .virtual-table').first.evaluate('(node)=>getComputedStyle(node).scrollbarWidth')=='none'
  expect(p.locator('#dashboard-export .widget-heading-hidden')).not_to_be_visible()
  blocking[0]=False
  for route in held:route.fulfill(response=route.fetch())
  for _ in range(300):
   if downloads:break
   p.wait_for_timeout(100)
  assert len(downloads)==1
  path=out/'dashboard.png';downloads[0].save_as(path)
  png=Image.open(path);assert png.width>1000 and png.height>1000
  expect(p.locator('[data-png-export]')).to_have_count(0);expect(p.locator('.exporting')).to_have_count(0)
  # Save limit is checked by add and duplicate controls, including shelf objects.
  cap_widgets=[{'id':f'cap-{i}','kind':'text','config':{'title':f'Object {i}'},'content':f'Object {i}','placed':i==0} for i in range(100)]
  assert p.request.put(url+'/api/dashboards/cap-review',data={'name':'Cap review','widgets':cap_widgets}).ok
  p.goto(url+'/?board=cap-review');expect(p.locator('.canvas-item')).to_have_count(1)
  expect(p.get_by_role('button',name='객체 추가',exact=True)).to_be_disabled()
  p.locator('.canvas-item').focus()
  p.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
  p.locator('.canvas-item').press('Shift+F10')
  expect(p.get_by_role('menuitem',name=labels.get('Duplicate widget','Duplicate widget'),exact=True)).to_be_disabled();p.keyboard.press('Escape')
  # A filtered bulk action can place 11 of 99 drafts without moving the existing widget.
  shelf=p.locator('.object-shelf');shelf.get_by_role('searchbox').fill('Object 2')
  place_group=shelf.get_by_role('button',name='위젯 11개 자동 배치',exact=True)
  place_group.focus();place_group.press('Enter')
  expect(p.locator('.canvas-item')).to_have_count(12)
  undo=shelf.get_by_role('button',name='자동 배치 되돌리기',exact=True)
  expect(undo).to_be_focused();undo.press('Enter')
  expect(p.locator('.canvas-item')).to_have_count(1);expect(place_group).to_be_focused()
  # Report projection and responsive captures use the populated nine-widget board.
  p.goto(url+'/?board=toolbar-qa');settle();before_projection=len(posts);p.get_by_role('button',name='보고 보기',exact=True).click();settle()
  for theme in ['light','dark']:
   p.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
   for width in [1600,780,390]:
    p.set_viewport_size({'width':width,'height':1100});settle();p.wait_for_timeout(200)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(theme,width)
    expect(p.locator('.canvas-item-bar')).to_have_count(0)
    p.screenshot(path=str(out/f'report-{theme}-{width}.png'))
  assert len(posts)==before_projection,'Report/reading projection refetched chart data'
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'widgets':9,'rows':2400,'empty_name_writes':0,'cancelled_drags_saved':False,'keyboard_step':[10,1],'image_draft_saved':True,'presentation_recomputations':0,'selection_retained':True,'export_waited_for_chart':True,'png_controls_hidden':True,'projection_chart_requests':0,'ctrl_wheel_prevented':True,'png_size':png.size,'limit_checked':100,'screenshots':6,'page_errors':errors},indent=2)+'\n')
  browser.close()
 print('PASS: names, gesture cancellation, keyboard geometry, image drafts, linked styling, stale results, delayed PNG, limits and six report captures')

if __name__=='__main__':
 harness.run_browser=run
 harness.main()
