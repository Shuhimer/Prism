"""Function-node drag/drop, modal rollback and actual DAG execution on a disposable API."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect,Error
from browser_navigation import navigation_item
from browser_inputs import open_node_properties, select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--theme',choices=['light','dark'],default='dark');args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 me=page.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,navigation_position='top',theme=args.theme)
 assert page.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
 response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'워크플로우 주문 데이터.csv','mimeType':'text/csv','buffer':('amount,region\n'+''.join(f'{i*10},Seoul\n' for i in range(1,241))).encode()}})
 assert response.ok,response.text();source=response.json()
 page.goto(args.url+'/?view=work');navigation_item(page,'데이터 전처리').click()
 select_value(page.get_by_label('전처리 원본 데이터셋',exact=True),source['id'])
 palette=page.get_by_role('complementary',name='전처리 노드')
 expect(page.get_by_text('첫 전처리를 연결해 보세요',exact=True)).to_be_visible()
 expect(palette.get_by_role('searchbox')).to_have_count(0)
 display=page.locator('.dag-panel > header').get_by_role('combobox',name='노드 표시 방식')
 expect(display).to_have_value('grid')
 for mode in ['icons','grid','list']:
  display.select_option(mode)
  expect(palette.get_by_role('button',name='계산 컬럼',exact=True)).to_be_visible()
  assert palette.get_by_role('button',name='계산 컬럼',exact=True).get_attribute('title')
  if mode=='icons':
   expect(palette.locator('.preparation-palette-heading')).to_have_count(0)
   assert palette.bounding_box()['width'] <= 64
  else:
   expect(palette.locator('.preparation-palette-heading')).to_be_visible()
  if mode=='grid':
   group=palette.locator('.preparation-node-group').first
   def tracks():return group.evaluate("el=>getComputedStyle(el).gridTemplateColumns.split(' ').length")
   wide=tracks()
   page.set_viewport_size({'width':1180,'height':1100})
   assert tracks()<wide
   page.set_viewport_size({'width':1440,'height':1100})
 page.get_by_role('button',name='AI 전처리 추천',exact=True).click()
 chat=page.get_by_role('complementary',name='AI 에이전트',exact=True)
 modes=chat.get_by_role('combobox',name='에이전트 표시 방식')
 expect(page.locator('.app-shell > .agent-host-slot[data-mode=dock]')).to_be_visible()
 modes.select_option('float')
 expect(page.locator('.app-shell > .agent-host-slot[data-mode=float]')).to_be_visible()
 with page.expect_popup() as opened:modes.select_option('window')
 popup=opened.value
 try:popup.get_by_role('button',name='에이전트 닫기',exact=True).click()
 except Error:
  if not popup.is_closed():raise
 assert popup.is_closed()
 expect(page.locator('.app-shell > .agent-host-slot')).to_have_count(0)
 page.get_by_role('button',name='AI 전처리 추천',exact=True).click()
 chat.get_by_role('button',name='에이전트 닫기',exact=True).click()
 expect(chat).to_have_count(0)
 palette.get_by_role('button',name='중앙값으로 결측값 채우기',exact=True).click()
 median_dialog=page.get_by_role('dialog',name='노드 설정',exact=True)
 expect(median_dialog).to_contain_text('중앙값으로 결측값 채우기')
 median_dialog.get_by_role('button',name='취소',exact=True).click()
 palette.get_by_role('button',name='계산 컬럼',exact=True).drag_to(page.locator('.dag-canvas'),target_position={'x':350,'y':150})
 dialog=page.get_by_role('dialog',name='노드 설정',exact=True);expect(dialog).to_be_visible()
 expect(dialog.get_by_role('button',name='설정 적용',exact=True)).to_be_disabled()
 dialog.get_by_role('button',name='취소',exact=True).click();expect(page.locator('.dag-card.gui')).to_have_count(0)
 palette.get_by_role('button',name='계산 컬럼',exact=True).drag_to(page.locator('.dag-canvas'),target_position={'x':350,'y':150})
 dialog.get_by_label('결과 컬럼 이름 ',exact=True).fill('adjusted')
 dialog.get_by_role('textbox',name='계산 수식 · 직접 편집 가능',exact=True).fill('col("amount") * 2')
 open_node_properties(dialog);dialog.get_by_label('출력 데이터셋 이름 (비우면 중간 노드)',exact=True).fill('주문 금액 보정')
 for width in [1440,780,390]:
  page.set_viewport_size({'width':width,'height':1100});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
 page.set_viewport_size({'width':1440,'height':1100})
 Path('docs/images/guide').mkdir(parents=True,exist_ok=True)
 page.screenshot(path='docs/images/guide/'+('60-preparation-node-settings.png' if args.theme=='dark' else '62-preparation-node-settings-light.png'))
 dialog.get_by_role('button',name='설정 적용',exact=True).click();expect(dialog).not_to_be_visible()
 page.locator('.dag-card.gui').dblclick();open_node_properties(dialog);dialog.get_by_label('선택한 노드 이름',exact=True).fill('Discarded')
 page.keyboard.press('Escape');expect(page.locator('.dag-card.gui')).to_contain_text('계산 컬럼')
 # Keyboard/click insertion uses the selected node as its input.
 palette.get_by_role('button',name='행 필터',exact=True).click()
 dialog.get_by_role('textbox',name='필터 조건 · 직접 편집 가능',exact=True).fill('col("adjusted") > 2000')
 open_node_properties(dialog);dialog.get_by_label('출력 데이터셋 이름 (비우면 중간 노드)',exact=True).fill('고액 주문')
 dialog.get_by_role('button',name='설정 적용',exact=True).click()
 page.get_by_role('button',name='자동 정렬',exact=True).click();page.wait_for_timeout(400)
 page.locator('.preparation-palette-groups').evaluate('(el)=>el.scrollTop=0')
 page.locator('.dag-panel').screenshot(path='docs/images/guide/'+('59-preparation-function-nodes.png' if args.theme=='dark' else '61-preparation-function-nodes-light.png'))
 page.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click()
 expect(page.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_contain_text('adjusted',timeout=30000)
 page.get_by_role('button',name='모든 출력 데이터셋 생성',exact=True).click()
 expect(page.locator('.dag-created')).to_have_count(2,timeout=30000)
 rows=page.request.get(args.url+'/api/datasets').json()
 output=next(d for d in rows if d['name']=='고액 주문' and d['rows']==140)
 navigation_item(page,'데이터 관리').click()
 page.locator(f'.management-asset[data-dataset-id="{output["id"]}"]').click()
 page.get_by_role('button',name='전처리 워크플로 편집',exact=True).click()
 expect(page.locator('.dag-card.gui.selected')).to_contain_text('행 필터')
 page.get_by_role('button',name='노드 설정',exact=True).click()
 expect(dialog.get_by_role('textbox',name='필터 조건 · 직접 편집 가능')).to_have_value('col("adjusted") > 2000')
 assert not errors,errors
 browser.close();print('PASS: drag/drop, create/edit cancel, modal validation, three widths, preview and two actual outputs (240/140 rows).')
