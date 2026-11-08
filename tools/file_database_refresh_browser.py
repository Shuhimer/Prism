"""Run against a disposable local server; creates a connection and managed dataset."""
import argparse,sqlite3,time,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--output',required=True);args=p.parse_args()
with tempfile.TemporaryDirectory() as folder,sync_playwright() as pw:
 path=Path(folder)/'sales.sqlite';alias='file_update_'+str(int(time.time()))
 with sqlite3.connect(path) as conn:conn.execute('CREATE TABLE sales(id INTEGER,amount DOUBLE)');conn.execute('INSERT INTO sales VALUES(1,100)')
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1500,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',theme='light')
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 response=page.request.post(args.url+'/api/admin/connections/files',multipart={'alias':alias,'kind':'sqlite','file':{'name':path.name,'mimeType':'application/octet-stream','buffer':path.read_bytes()}});assert response.ok,response.text()
 response=page.request.post(args.url+'/api/managed-sources',data={'connection':alias,'name':'파일 갱신 검증 매출','sql':'SELECT * FROM main.sales'});assert response.ok,response.text();identifier=response.json()['id']
 assert page.request.post(args.url+f'/api/managed-sources/{identifier}/refresh',data={}).ok
 def ready(rows):
  deadline=time.monotonic()+30
  while time.monotonic()<deadline:
   r=page.request.get(args.url+'/api/datasets/'+identifier)
   if r.ok and r.json()['rows']==rows:return
   page.wait_for_timeout(200)
  raise AssertionError('Dataset did not refresh')
 ready(1)
 with sqlite3.connect(path) as conn:conn.executemany('INSERT INTO sales VALUES(?,?)',[(2,200),(3,300)])
 page.goto(args.url+'?view=work');page.get_by_role('button',name='설정 열기',exact=True).click();dialog=page.get_by_role('dialog',name='설정',exact=True)
 dialog.get_by_role('button',name='데이터 연결',exact=True).click();dialog.get_by_role('listitem').filter(has_text=alias).click()
 dialog.get_by_label('데이터베이스 파일',exact=False).set_input_files(str(path))
 output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(output))
 dialog.get_by_role('button',name='저장',exact=True).click();expect(dialog.get_by_text('연결을 저장했습니다. 데이터 관리에서 사용할 수 있습니다.',exact=True)).to_be_visible()
 ready(3)
 # Saving resets the native file input, so selecting the same file again works.
 expect(dialog.get_by_label('데이터베이스 파일',exact=False)).to_have_value('')
 with sqlite3.connect(path) as conn:conn.execute('INSERT INTO sales VALUES(4,400)')
 dialog.get_by_label('데이터베이스 파일',exact=False).set_input_files(str(path))
 dialog.get_by_role('button',name='저장',exact=True).click()
 ready(4)
 expect(dialog.get_by_label('데이터베이스 파일',exact=False)).to_have_value('')
 assert not errors,errors
 browser.close();print('PASS: UI replacement upload, same dataset ID refreshed from 1 to 3 to 4 rows')
