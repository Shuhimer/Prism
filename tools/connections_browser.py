"""Admin connection lifecycle, live import discovery and workspace UI acceptance on a disposable server."""
import argparse, json, shutil, sqlite3, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/connections-ui');args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
fixture=tempfile.TemporaryDirectory(prefix='prism-connection-review-')
source=Path(fixture.name)/'demo-source.sqlite3'
with sqlite3.connect(source) as connection:
 connection.execute('CREATE TABLE orders(month TEXT,region TEXT,revenue REAL,orders INTEGER)')
 connection.executemany('INSERT INTO orders VALUES (?,?,?,?)',[(f'2026-{i%12+1:02d}-01',['Seoul','Tokyo','Berlin','Madrid'][i%4],1000+i%300*15,1+i%30) for i in range(4800)])
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1600,'height':1080});validations=[];query_tests=[];errors=[]
 def record_request(request):
  if '/analysis/validate' in request.url:validations.append(request.post_data_json)
  if '/connectors/query/test' in request.url:query_tests.append(request.post_data_json)
 page.on('request',record_request);page.on('pageerror',lambda e:errors.append(str(e)))
 def prefs(**values):
  profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(values)
  response=page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']});assert response.ok,response.text()
 def snap(name):
  if not page.get_by_role('dialog').count():
   page.evaluate("() => {window.scrollTo(0,0);document.querySelector('main')?.scrollTo(0,0);document.querySelector('.workspace-body')?.scrollTo(0,0);}")
  page.screenshot(path=str(out/name))
 prefs(language='ko',theme='light',navigation_position='left',show_library=True)
 # Idempotent reruns remove only the dedicated QA connection.
 rows=page.request.get(args.url+'/api/admin/connections').json()['connections']
 for row in rows:
  if row['alias']=='qa_sales':assert page.request.delete(args.url+'/api/admin/connections/qa_sales',data={'revision':row['revision']}).ok
 page.goto(args.url+'?view=work');navigation_item(page,'데이터 관리').click()
 page.get_by_role('button',name='설정 열기',exact=True).click()
 page.get_by_role('dialog',name='설정',exact=True).get_by_role('button',name='데이터 연결',exact=True).click()
 dialog=page.get_by_role('dialog',name='설정',exact=True)
 dialog.get_by_role('button',name='연결 추가',exact=True).click()
 dialog.get_by_role('textbox',name='연결 이름',exact=True).fill('qa_sales')
 select=dialog.get_by_role('combobox',name='연결 유형',exact=True);select_value(select,'sqlite')
 expect(dialog.get_by_role('button',name='저장',exact=True)).to_be_disabled()
 expect(dialog.get_by_label('연결 URI',exact=False)).to_have_count(0)
 dialog.get_by_label('데이터베이스 파일',exact=False).set_input_files(str(source))
 dialog.get_by_label('제한 시간 (초)',exact=True).fill('90')
 dialog.get_by_role('button',name='저장',exact=True).click()
 expect(dialog.get_by_text('연결을 저장했습니다. 데이터 관리에서 사용할 수 있습니다.',exact=True)).to_be_visible()
 expect(dialog.get_by_label('허용 테이블 / 리소스',exact=False)).to_have_value('main.orders')
 dialog.get_by_role('button',name='연결 테스트',exact=True).click()
 expect(dialog.get_by_role('status').filter(has_text='연결 테스트 통과')).to_be_visible(timeout=30000)
 snap('connections-light.png')
 # Opening registration after saving discovers the new connection without reloading.
 dialog.get_by_role('button',name='설정 닫기',exact=True).click()
 page.get_by_role('button',name='가져오기 / 연결',exact=True).click()
 select_value(page.get_by_role('combobox',name='등록된 연결',exact=True),'qa_sales')
 timeout=page.get_by_role('dialog',name='가져오기 / 연결',exact=True).get_by_role('spinbutton',name='제한 시간 (초)',exact=True)
 expect(timeout).to_have_value('')
 expect(timeout).to_have_attribute('placeholder','90')
 page.get_by_label('결과 데이터셋 이름',exact=True).fill('SQLite 매출 4800행')
 page.get_by_role('textbox',name='SQL',exact=True).fill('SELECT * FROM main.orders WHERE month >= :dt')
 page.get_by_role('combobox',name='값 기준',exact=True).select_option('literal')
 page.get_by_role('textbox',name='값',exact=True).fill('2026-01-01')
 expect(page.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_disabled()
 page.get_by_role('button',name='SQL 테스트',exact=True).click()
 expect(page.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_enabled(timeout=30000)
 assert query_tests and query_tests[-1]['timeout_seconds']==90,query_tests
 page.set_viewport_size({'width':1600,'height':1400});snap('connections-sql-preview.png');page.set_viewport_size({'width':1600,'height':1080})
 timeout.fill('42')
 page.get_by_role('textbox',name='값',exact=True).fill('2026-02-01')
 expect(page.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_disabled()
 page.get_by_role('textbox',name='값',exact=True).fill('2026-01-01')
 page.get_by_role('button',name='SQL 테스트',exact=True).click()
 expect(page.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_enabled(timeout=30000)
 assert query_tests[-1]['timeout_seconds']==42,query_tests
 page.get_by_role('checkbox',name='갱신 가능한 SQL 데이터셋으로 등록',exact=True).uncheck()
 page.get_by_role('button',name='등록 내용 확인',exact=True).click()
 page.get_by_role('dialog',name='등록 내용 확인',exact=True).get_by_role('button',name='확정하여 등록',exact=True).click()
 expect(page.locator('.modeler-preview')).to_contain_text('4,800행',timeout=30000)
 dataset=page.request.get(args.url+'/api/datasets').json()
 imported=next(row for row in dataset if row['name']=='SQLite 매출 4800행' and row['rows']==4800)
 snap('connections-import.png')
 page.get_by_role('button',name='데이터 등록 닫기',exact=True).click()
 page.get_by_role('button',name='입력창 닫기',exact=True).click()
 for name,file in [('데이터 전처리','preparation-light.png'),('차트 빌더','builder-light.png'),('회귀·분류','analysis-light.png'),('데이터 탐색','exploration-light.png'),('데이터 관계 모델','relationships-light.png')]:
  navigation_item(page,name).click();page.wait_for_timeout(800);snap(file)
  if name=='회귀·분류':
   assert validations and validations[-1]['target'] not in validations[-1]['features'],validations[-1:]
 # Preview both themes using the imported SQL data on a fresh review server.
 board_id='connection-review-'+imported['id']
 charts=[('bar','region','revenue'),('line','month','revenue'),('donut','region','orders'),('scatter','orders','revenue'),('area','month','orders'),('histogram','revenue','revenue')]
 widgets=[dict(id=f'sql-{i}',kind='chart',datasetId=imported['id'],placed=True,
               config=dict(kind=kind,x=x,y=y,aggregation='sum'),layout=dict(x=i%3*440,y=i//3*330,w=425,h=315,z=i+1))
          for i,(kind,x,y) in enumerate(charts)]
 board=page.request.put(args.url+'/api/dashboards/'+board_id,data={'name':'SQLite 매출 보고','widgets':widgets})
 assert board.ok,board.text()
 page.goto(args.url+'?view=work&board='+board_id);expect(page.locator('.chart-canvas')).to_have_count(6);page.wait_for_timeout(600);snap('dashboard-light.png')
 prefs(theme='dark',navigation_position='top');page.reload();expect(page.locator('.chart-canvas')).to_have_count(6);page.wait_for_timeout(500);snap('dashboard-dark.png')
 page.get_by_role('button',name='설정 열기',exact=True).click();dialog.get_by_role('button',name='데이터 연결',exact=True).click();dialog.get_by_role('listitem').filter(has_text='qa_sales').click();snap('connections-dark.png')
 # Check every connector form can render; no credentials are entered for external systems.
 for kind in page.request.get(args.url+'/api/admin/connections').json()['types']:
  dialog.get_by_role('button',name='연결 추가',exact=True).click()
  field=dialog.get_by_role('combobox',name='연결 유형',exact=True);select_value(field,kind['kind'])
  assert dialog.locator('.connection-fields').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
  uri=next((f for f in kind['fields'] if f['key']=='dsn'),None)
  if uri:
   control=dialog.get_by_label('연결 URI',exact=False);expect(control).to_have_attribute('placeholder',uri['placeholder']);expect(control).to_have_value('')
  if kind['kind']=='oracle':snap('connections-oracle-uri.png')
  # Discard intentionally modified new form before the next type.
  dialog.get_by_role('button',name='연결 추가',exact=True).click()
  discard=dialog.get_by_role('button',name='변경사항 버리기',exact=True)
  if discard.is_visible():discard.click()
 page.set_viewport_size({'width':390,'height':844});snap('connections-mobile.png')
 assert dialog.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
 close=dialog.get_by_role('button',name='설정 닫기',exact=True)
 assert close.evaluate('(e)=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}')
 page.set_viewport_size({'width':1600,'height':1080})
 dialog.get_by_role('listitem').filter(has_text='qa_sales').click()
 dialog.get_by_role('checkbox',name='사용',exact=True).uncheck();dialog.get_by_role('button',name='저장',exact=True).click()
 expect(dialog.get_by_text('연결을 저장했습니다. 데이터 관리에서 사용할 수 있습니다.',exact=True)).to_be_visible()
 assert not any(row['name']=='qa_sales' for row in page.request.get(args.url+'/api/connectors').json())
 dialog.get_by_role('checkbox',name='사용',exact=True).check();dialog.get_by_role('button',name='저장',exact=True).click()
 expect(dialog.get_by_text('연결을 저장했습니다. 데이터 관리에서 사용할 수 있습니다.',exact=True)).to_be_visible()
 dialog.get_by_role('button',name='연결 삭제',exact=True).click();dialog.get_by_role('button',name='취소',exact=True).click()
 expect(dialog.get_by_role('button',name='연결 테스트',exact=True)).to_be_enabled()
 dialog.get_by_role('button',name='연결 삭제',exact=True).click();dialog.locator('.settings-confirm').get_by_role('button',name='연결 삭제',exact=True).click()
 expect(dialog.get_by_text('연결을 삭제했습니다.',exact=True)).to_be_visible()
 assert not errors,errors
 browser.close()
print(json.dumps({'passed':True,'types':21,'rows':4800,'screenshots':str(out)},ensure_ascii=False))
