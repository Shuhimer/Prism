"""Explorer type correction and GUI step conveniences, on a disposable API."""
from browser_navigation import navigation_item
import argparse,os,shutil
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 source=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Type correction.csv','mimeType':'text/csv','buffer':b'day,amount,key\n20261015135204,10,001\n20261016140205,20,002\n'}}).json()
 page.goto(args.url.rstrip('/')+'/?view=work');navigation_item(page,'데이터 관리').click()
 page.get_by_role('button',name='자료형 보정',exact=True).click()
 expect(page.get_by_role('button',name='자동 자료형 보정',exact=True)).to_be_visible()
 page.get_by_role('button',name='자료형 직접 변경',exact=True).click();dialog=page.get_by_role('dialog',name='자료형 직접 변경',exact=True)
 expect(dialog.get_by_role('button',name='자료형 변경 미리보기',exact=True)).to_be_disabled()
 select_value(dialog.get_by_label('컬럼',exact=True),'day');select_value(dialog.get_by_label('변환 자료형',exact=True),'datetime')
 dialog.get_by_label('새 데이터셋 이름',exact=True).fill('Corrected timestamps')
 dialog.get_by_role('button',name='자료형 변경 미리보기',exact=True).click()
 expect(dialog.get_by_role('grid',name='자료형 변경 결과',exact=True)).to_contain_text('Datetime',timeout=30000)
 for width in [1440,390]:
  page.set_viewport_size({'width':width,'height':1000});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  rect=dialog.bounding_box();assert rect['x']>=0 and rect['x']+rect['width']<=width+1
 page.set_viewport_size({'width':1440,'height':1000});page.screenshot(path='/tmp/explorer-types.png')
 dialog.get_by_role('button',name='보정 데이터셋 저장',exact=True).click();expect(dialog).to_have_count(0,timeout=30000)
 rows=page.request.get(args.url+'/api/datasets').json();created=next(d for d in rows if d['name']=='Corrected timestamps')
 detail=page.request.get(args.url+'/api/datasets/'+created['id']).json();assert next(c for c in detail['columns'] if c['name']=='day')['dtype']=='TIMESTAMP'
 assert next(c for c in page.request.get(args.url+'/api/datasets/'+source['id']).json()['columns'] if c['name']=='day')['dtype']!='TIMESTAMP'
 page.locator('.management-detail').get_by_role('button',name='Type correction.csv',exact=True).click();page.get_by_role('button',name='자료형 보정',exact=True).click()
 page.get_by_role('button',name='자동 자료형 보정',exact=True).click();dialog=page.get_by_role('dialog',name='자동 자료형 보정',exact=True)
 dialog.get_by_role('button',name='자료형 변경 미리보기',exact=True).click();expect(dialog.get_by_role('grid',name='자료형 변경 결과',exact=True)).to_contain_text('key',timeout=30000)
 dialog.get_by_label('새 데이터셋 이름',exact=True).fill('Auto corrected');dialog.get_by_role('button',name='보정 데이터셋 저장',exact=True).click();expect(dialog).to_have_count(0,timeout=30000)
 navigation_item(page,'데이터 연결·준비').click()
 node_menu=page.locator('.prepare-node-menu');assert node_menu.get_attribute('open') is None;node_menu.locator('summary').click();expect(node_menu.get_by_role('button',name='Join 추가',exact=True)).to_be_visible();node_menu.locator('summary').click()
 quick=page.get_by_label('빠른 작업 추가',exact=True);quick.get_by_role('button',name='계산 컬럼',exact=True).click()
 expect(page.get_by_role('button',name='선택 노드까지 미리보기',exact=True)).to_be_disabled()
 select_value(page.get_by_label('왼쪽 컬럼',exact=True),'amount');select_value(page.get_by_label('오른쪽 입력',exact=True),'constant')
 page.get_by_label('상수 값',exact=True).fill('2');page.get_by_role('button',name='수식 적용',exact=True).click()
 page.get_by_label('결과 컬럼 이름',exact=False).first.fill('adjusted')
 page.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click();expect(page.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_contain_text('adjusted',timeout=30000)
 page.get_by_role('button',name='단계 복제',exact=True).click();expect(page.locator('.prepare-steps>li')).to_have_count(2)
 page.get_by_role('button',name='2단계 삭제',exact=True).click()
 page.locator('.prepare-step-details>summary').click();expect(page.get_by_label('1단계 작업',exact=True)).not_to_be_visible()
 page.locator('.prepare-step-details>summary').click()
 for width in [1440,780,390]:
  page.set_viewport_size({'width':width,'height':1000});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 page.set_viewport_size({'width':1440,'height':1000});page.locator('.dag-inspector').scroll_into_view_if_needed();page.screenshot(path='/tmp/preparation-convenience.png')
 quick.get_by_role('button',name='전체 문자 컬럼 자동 보정',exact=True).click();expect(page.locator('.prepare-steps>li')).to_have_count(2)
 quick.get_by_role('button',name='자료형 변환',exact=True).click();expect(page.locator('.prepare-steps>li')).to_have_count(3)
 expect(page.get_by_label('2단계 작업',exact=True)).to_have_attribute('data-value','infer_all')
 assert not errors,errors
 browser.close();print('PASS: explorer auto/manual type preview/save and preserved source; GUI constant formula, validation, duplicate/collapse and three widths')
