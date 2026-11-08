"""Fresh, domain-scoped browser audits with isolated API and build output.

Never targets a supplied service URL. Every invocation creates disposable data.
"""
import argparse,contextlib,os,socket,subprocess,sys,tempfile,time,sqlite3,json
from pathlib import Path
import httpx
from cryptography.fernet import Fernet
ROOT=Path(__file__).resolve().parents[1]

@contextlib.contextmanager
def server(out):
 with tempfile.TemporaryDirectory(prefix='prism-audit36-data-') as folder:
  listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen();url=f'http://127.0.0.1:{listener.getsockname()[1]}'
  env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':folder,'PRISM_STATIC_DIR':'/tmp/audit36-data-dist','PRISM_CONNECTOR_ENCRYPTION_KEY':Fernet.generate_key().decode(),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost'}
  for key in ['PRISM_AI_API_KEY','PRISM_AI_MODEL','PRISM_AI_BASE_URL']:env.pop(key,None)
  with (out/'api.log').open('w') as log:
   process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(listener.fileno())],env=env,pass_fds=(listener.fileno(),),stdout=log,stderr=subprocess.STDOUT);listener.close()
   try:
    with httpx.Client(trust_env=False) as api:
     for _ in range(300):
      if process.poll() is not None:raise RuntimeError('Disposable API stopped')
      try:
       if api.get(url+'/api/ready').status_code==200:break
      except httpx.HTTPError:pass
      time.sleep(.1)
     else:raise RuntimeError('API readiness timeout')
    yield url
   finally:
    process.terminate()
    try:process.wait(timeout=10)
    except subprocess.TimeoutExpired:process.kill();process.wait()

def seed(url,round_number):
 with httpx.Client(base_url=url,trust_env=False,timeout=120) as api:
  profile=api.get('/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top');api.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
  raw='id,amount,label\n'+''.join(f'{i},{i*1.5 if i%7 else ""},Group {i%3}\n' for i in range(1,40+round_number))
  response=api.post('/api/datasets',files={'file':('Audit source.csv',raw.encode())});response.raise_for_status();dataset=response.json()
  with sqlite3.connect(':memory:') as db:
   db.execute('CREATE TABLE sales(id INTEGER,amount DOUBLE)');db.executemany('INSERT INTO sales VALUES(?,?)',[(i,i*2) for i in range(100+round_number)]);data=db.serialize()
  response=api.post('/api/admin/connections/files',files={'file':('audit.sqlite',data)},data={'alias':'audit_sqlite','kind':'sqlite'});response.raise_for_status()
  return dataset

def tool(name,url,out,extra=()):
 env={**os.environ,'PRISM_CHROMIUM_PATH':'/usr/bin/chromium'}
 with (out/(name+'.log')).open('w') as log:subprocess.run([sys.executable,str(ROOT/'tools'/f'{name}.py'),'--url',url,*extra],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)

def correction(url,out,source):
 from playwright.sync_api import sync_playwright,expect
 from browser_navigation import navigation_item
 from browser_inputs import select_value
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1500,'height':1050});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url+'/?view=work');navigation_item(page,'데이터 관리').click();page.locator('.management-asset').filter(has_text='Audit source.csv').click();page.get_by_role('button',name='자료형 보정',exact=True).click();page.get_by_role('button',name='자료형 직접 변경',exact=True).click();dialog=page.get_by_role('dialog',name='자료형 직접 변경',exact=True)
  page.screenshot(path=str(out/'01-correction-before.png'))
  select_value(dialog.get_by_role('combobox',name='컬럼',exact=True),'amount');select_value(dialog.get_by_role('combobox',name='변환 자료형',exact=True),'string');dialog.get_by_role('button',name='자료형 변경 미리보기',exact=True).click();expect(dialog.get_by_role('grid')).to_be_visible(timeout=30000);page.screenshot(path=str(out/'02-correction-preview.png'))
  dialog.get_by_role('textbox',name='새 데이터셋 이름',exact=True).fill('Corrected audit source')
  failed=[];submitted=[];page.on('request',lambda r:submitted.append(r.url) if r.method=='POST' and '/prepare?' in r.url and 'preview=false' in r.url else None)
  def fail_list(route):
   failed.append(True);route.fulfill(status=500,json={'detail':'fixture list refresh failure'})
  route_pattern='**/api/datasets' if source['rows']!=42 else __import__('re').compile(r'/api/datasets/(?!'+source['id']+r'$)[a-z0-9]+$')
  page.route(route_pattern,fail_list)
  dialog.get_by_role('button',name='보정 데이터셋 저장',exact=True).click();expect(dialog.get_by_role('alert')).to_contain_text('fixture list refresh failure',timeout=30000);page.screenshot(path=str(out/'03-correction-created-refresh-failure.png'))
  # Saving succeeded; recovering the result must not produce another derived dataset.
  page.unroute(route_pattern,fail_list)
  expect(dialog.get_by_role('combobox',name='컬럼',exact=True)).to_be_disabled();expect(dialog.get_by_role('textbox',name='새 데이터셋 이름',exact=True)).to_be_disabled()
  expect(dialog.get_by_role('button',name='생성 데이터셋 확인',exact=True)).to_be_enabled();dialog.get_by_role('button',name='생성 데이터셋 확인',exact=True).click();expect(dialog).to_have_count(0,timeout=30000)
  rows=page.request.get(url+'/api/datasets').json();outputs=[d for d in rows if d['name']=='Corrected audit source'];assert len(outputs)==1,outputs;derived=outputs[0];assert derived['lineage']['parents'][0]['id']==source['id'];assert next(c for c in page.request.get(url+'/api/datasets/'+source['id']).json()['columns'] if c['name']=='amount')['numeric']
  assert len(submitted)==1,submitted
  assert not errors,errors;browser.close()

def connection_guard(url,out):
 from playwright.sync_api import sync_playwright,expect
 labels=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});p.goto(url+'/?view=work');p.get_by_role('button',name='설정 열기',exact=True).click();d=p.get_by_role('dialog',name='설정',exact=True);d.locator('nav').get_by_role('button',name='데이터 연결',exact=True).click();d.get_by_role('listitem').filter(has_text='review_file').click();timeout=d.get_by_role('spinbutton',name=L('Timeout (seconds)'),exact=True);timeout.fill('61')
  for invalid in ['0','3601','1.5']:
   timeout.fill(invalid);expect(d.locator('.connection-actions').get_by_role('button',name='저장',exact=True)).to_be_disabled()
  timeout.fill('61')
  if (out/'source.sqlite').exists():d.get_by_label('데이터베이스 파일',exact=False).set_input_files(str(out/'source.sqlite'))
  d.get_by_role('button',name='연결 추가',exact=True).click();expect(d.locator('.settings-confirm')).to_be_visible();d.locator('.settings-confirm').get_by_role('button',name='취소',exact=True).click();expect(timeout).to_have_value('61')
  d.get_by_role('button',name='설정 닫기',exact=True).click();confirm=p.get_by_role('alertdialog',name=L('Unsaved settings'),exact=True);expect(confirm).to_be_visible();p.screenshot(path=str(out/'06-unsaved-close.png'));confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(timeout).to_have_value('61')
  d.locator('nav').get_by_role('button',name='내 프로필',exact=True).click();expect(confirm).to_be_visible();confirm.get_by_role('button',name=L('Discard changes'),exact=True).click();expect(d.get_by_role('textbox',name='표시 이름',exact=True)).to_be_visible();d.locator('nav').get_by_role('button',name='데이터 연결',exact=True).click();d.get_by_role('listitem').filter(has_text='review_file').click();expect(timeout).to_have_value('60');expect(d.get_by_label('데이터베이스 파일',exact=False)).to_have_value('');timeout.fill('62');d.get_by_role('button',name='설정 닫기',exact=True).click();confirm.get_by_role('button',name=L('Discard changes'),exact=True).click();expect(d).to_have_count(0);assert p.request.get(url+'/api/admin/connections').json()['connections'][0]['timeout_seconds']==60
  def fail_catalog(route):route.fulfill(status=500,json={'detail':'fixture catalog unavailable'})
  p.route('**/api/admin/connections',fail_catalog);p.get_by_role('button',name='설정 열기',exact=True).click();d.locator('nav').get_by_role('button',name='데이터 연결',exact=True).click();region=d.locator('.connection-settings');expect(region.get_by_role('alert')).to_contain_text('fixture catalog unavailable');p.screenshot(path=str(out/'07-catalog-error.png'));p.unroute('**/api/admin/connections',fail_catalog);region.get_by_role('button',name='새로고침',exact=True).click();expect(region.get_by_role('listitem')).to_have_count(2,timeout=30000);expect(region.get_by_role('alert')).to_have_count(0);p.screenshot(path=str(out/'08-catalog-recovered.png'));b.close()

def sql_revision(url,out):
 from playwright.sync_api import sync_playwright,expect
 from browser_navigation import navigation_item
 from browser_inputs import select_value
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});p.goto(url+'/?view=work');navigation_item(p,'데이터 관리').click();p.get_by_role('button',name='가져오기 / 연결',exact=True).click();select_value(p.get_by_role('combobox',name='등록된 연결',exact=True),'audit_sqlite');p.get_by_role('button',name='SQL 테스트',exact=True).click();review=p.get_by_role('button',name='등록 내용 확인',exact=True);expect(review).to_be_enabled(timeout=30000);p.screenshot(path=str(out/'01-tested-before-other-admin.png'))
  with sqlite3.connect(':memory:') as db:db.execute('CREATE TABLE sales(id INTEGER,amount DOUBLE)');db.executemany('INSERT INTO sales VALUES(?,?)',[(101,10001),(102,10002)]);raw=db.serialize()
  response=p.request.post(url+'/api/admin/connections/files',multipart={'alias':'audit_sqlite','kind':'sqlite','revision':'1','file':{'name':'replaced.sqlite','mimeType':'application/octet-stream','buffer':raw}});assert response.ok,response.text()
  # This simulates another administrator: no local connections-changed event.
  expect(review).to_be_enabled();review.click();confirmation=p.get_by_role('dialog',name='등록 내용 확인',exact=True)
  with p.expect_response(lambda r:r.url.endswith('/api/managed-sources') and r.request.method=='POST') as created:confirmation.get_by_role('button',name='확정하여 등록',exact=True).click()
  assert created.value.status==409,(created.value.status,created.value.text());expect(confirmation.get_by_role('alert')).to_be_visible();expect(confirmation.get_by_role('button',name='새로고침',exact=True)).to_be_enabled();expect(confirmation.get_by_role('button',name='확정하여 등록',exact=True)).to_be_disabled();p.screenshot(path=str(out/'02-stale-connection-confirmation.png'));assert p.request.get(url+'/api/managed-sources').json()==[]
  confirmation.get_by_role('button',name='새로고침',exact=True).click();expect(confirmation).to_have_count(0);expect(review).to_be_disabled();p.get_by_role('button',name='SQL 테스트',exact=True).click();expect(review).to_be_enabled(timeout=30000);review.click();confirmation.get_by_role('button',name='확정하여 등록',exact=True).click();expect(p.get_by_role('button',name='생성 데이터셋 확인',exact=True)).to_be_visible(timeout=30000);p.screenshot(path=str(out/'03-connection-retested-created.png'));sources=p.request.get(url+'/api/managed-sources').json();assert len(sources)==1 and 'expected_connection_revision' not in sources[0] and sources[0]['refresh_interval_seconds'] is None;identifier=sources[0]['id'];assert p.request.get(url+'/api/datasets/'+identifier).json()['rows']==2;b.close()

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--domain',choices=['02','03','04','05','06'],required=True);parser.add_argument('--round',type=int,required=True);parser.add_argument('--correction-only',action='store_true');parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
 with server(args.output) as url:
  source=seed(url,args.round) if args.domain!='03' else None
  if args.domain=='02':
   if not args.correction_only:tool('data_management_design_browser',url,args.output,['--output',str(args.output)]);tool('dataset_delete_browser',url,args.output)
   correction(url,args.output,source)
  elif args.domain=='03':
   import connection_review_browser as review
   review.run(url,None,args.output,20);connection_guard(url,args.output)
  elif args.domain=='04':
   sql_revision(url,args.output)
   subprocess.run([sys.executable,str(ROOT/'tools/sql_registration_browser.py'),'--static-dir','/tmp/audit36-data-dist','--output',str(args.output/'jdbc')],check=True)
  elif args.domain=='05':
   import exploration_review_browser as review
   review.run(url,None,args.output,20)
  elif args.domain=='06':
   tool('table_interactions_acceptance',url,args.output,['--output',str(args.output/'table')]);tool('header_brush_acceptance',url,args.output,['--output',str(args.output/'header')])
 print(json.dumps({'domain':args.domain,'round':args.round,'passed':True,'output':str(args.output)}))
if __name__=='__main__':main()
