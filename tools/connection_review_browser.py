"""Disposable connection UI, metadata invalidation and SQLite replacement review."""
import sys,sqlite3,subprocess,tempfile,shutil,atexit
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import agent_questions_browser as h
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value

def run(url,provider,out,rows):
 fixture_dir=Path(tempfile.mkdtemp(prefix='prism-review-source-'))
 atexit.register(shutil.rmtree,fixture_dir,ignore_errors=True)
 path=fixture_dir/'source.sqlite'
 with sqlite3.connect(path) as db:db.execute('CREATE TABLE orders(id INTEGER,event_date TEXT,amount DOUBLE)');db.executemany('INSERT INTO orders VALUES(?,?,?)',[(i,'2026-10-15',i*1.2) for i in range(2400)])
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1600,'height':1100},locale='ko-KR')
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  assert p.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  p.goto(url+'/?view=work');p.get_by_role('button',name='설정 열기',exact=True).click();d=p.get_by_role('dialog',name='설정',exact=True);d.get_by_role('button',name='데이터 연결',exact=True).click();d.get_by_role('button',name='연결 추가',exact=True).click();p.screenshot(path=str(out/'01-admin.png'))
  d.get_by_role('textbox',name='연결 이름',exact=True).fill('review_file');select_value(d.get_by_role('combobox',name='연결 유형',exact=True),'sqlite');d.get_by_label('데이터베이스 파일',exact=False).set_input_files(str(path));d.get_by_role('button',name='저장',exact=True).click();expect(d.get_by_role('button',name='연결 테스트',exact=True)).to_be_enabled();p.screenshot(path=str(out/'02-file.png'))
  d.get_by_role('button',name='설정 닫기',exact=True).click();navigation_item(p,'데이터 관리').click();p.get_by_role('button',name='가져오기 / 연결',exact=True).click();select_value(p.get_by_role('combobox',name='등록된 연결',exact=True),'review_file');p.get_by_role('textbox',name='결과 데이터셋 이름',exact=True).fill('Review query');p.get_by_role('textbox',name='SQL',exact=True).fill('SELECT * FROM main.orders WHERE id >= :minimum');p.screenshot(path=str(out/'03-query.png'))
  p.set_viewport_size({'width':390,'height':1000});p.screenshot(path=str(out/'04-mobile.png'))
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
  p.set_viewport_size({'width':1600,'height':1100})
  select_value(p.get_by_role('combobox',name='값 자료형',exact=True),'integer')
  p.get_by_role('textbox',name='값',exact=True).fill('1')
  p.get_by_role('button',name='SQL 테스트',exact=True).click()
  review=p.get_by_role('button',name='등록 내용 확인',exact=True);expect(review).to_be_enabled()
  # A registry revision change must discard the tested SQL, even for the same alias.
  source=sqlite3.connect(path);source.execute('INSERT INTO orders VALUES(2401,?,?)',('2026-10-16',9.0));source.commit();source.close()
  response=p.request.post(url+'/api/admin/connections/files',multipart={'alias':'review_file','kind':'sqlite','revision':'1','file':{'name':path.name,'mimeType':'application/octet-stream','buffer':path.read_bytes()}})
  assert response.ok,response.text()
  catalog=p.request.get(url+'/api/connectors').json();assert catalog[0]['revision']==2
  p.evaluate("window.dispatchEvent(new Event('prism:connections-changed'))")
  expect(review).to_be_disabled()
  expect(p.get_by_role('textbox',name='SQL',exact=True)).to_have_value('SELECT * FROM "main"."orders"')
  b.close()
 subprocess.run([sys.executable,str(ROOT/'tools/file_database_refresh_browser.py'),'--url',url,'--output',str(out/'05-file-replacement.png')],check=True)
 print('PASS: connection revision invalidates preview; file selection resets and repeated replacement refreshes dataset')
if __name__=='__main__':
 h.run_browser=run;h.main()
