"""Full remote SQL build round, backed by a disposable real PostgreSQL database."""
import json,time
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from uuid import uuid4
import psycopg
from psycopg import sql
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item

ROOT=Path(__file__).resolve().parents[1]
def run_builds(url,out,round_number,probe=False):
 config=json.loads((ROOT/'.cluster-local/env.json').read_text());admin_url=config['PRISM_DATABASE_URL'];database='audit36_'+uuid4().hex;parsed=urlsplit(admin_url);source_url=urlunsplit(parsed._replace(path='/'+database))
 with psycopg.connect(admin_url,autocommit=True) as admin:admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database)))
 try:
  with psycopg.connect(source_url) as source:
   source.execute('CREATE TABLE facts(id INTEGER PRIMARY KEY,region TEXT,value DOUBLE PRECISION)');source.cursor().executemany('INSERT INTO facts VALUES(%s,%s,%s)',[(i,['East','West'][i%2],float(i*round_number)) for i in range(1,51)])
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1500,'height':1050},locale='ko-KR');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   def get(path):
    response=page.request.get(url+'/api'+path);assert response.ok,response.status;return response.json()
   def post(path,body):
    response=page.request.post(url+'/api'+path,data=body)
    if not response.ok:
     detail=response.json().get('detail');summary=[{'location':e.get('loc'),'message':e.get('msg')} for e in detail] if isinstance(detail,list) else str(detail).replace(source_url,'[source]').replace(source_url.replace('postgresql://','postgresql+psycopg://',1),'[source]');raise AssertionError((response.status,summary))
    return response.json()
   def wait(job):
    for _ in range(600):
     state=get('/jobs/'+job['id'])
     if state['status'] in ['succeeded','failed','cancelled']:return state
     page.wait_for_timeout(50)
    raise AssertionError('build did not finish')
   connection=post('/admin/connections',{'alias':'scheduled_source','kind':'postgres','settings':{'tables':['public.facts']},'secrets':{'dsn':source_url},'timeout_seconds':60})
   state=post('/managed-sources',{'connection':'scheduled_source','table':'public.facts','name':'Scheduled SQL review','refresh_interval_seconds':None});identifier=state['id'];assert wait(post('/managed-sources/'+identifier+'/refresh',{}))['status']=='succeeded'
   before=get('/managed-sources/'+identifier);version=before['current_version_id'];assert get('/datasets/'+identifier)['rows']==50
   # Every round: source update -> complete publication and chart reads the current version.
   with psycopg.connect(source_url) as source:source.execute('UPDATE facts SET value=value+100 WHERE id=1')
   page.goto(url+'/?view=work');navigation_item(page,'데이터 관리').click();page.locator(f'.management-asset[data-dataset-id="{identifier}"]').click();page.get_by_text('갱신 상태 및 이력',exact=True).click();panel=page.locator('.management-refresh .managed-source');expect(panel).to_be_visible();panel.get_by_text('자동 갱신 설정 · 갱신 이력',exact=True).click()
   refresh=panel.get_by_role('button',name='지금 갱신',exact=True);refresh.click();expect(refresh).to_be_enabled(timeout=30000)
   current=get('/managed-sources/'+identifier);assert current['current_version_id']!=version
   rows=page.request.post(url+'/api/datasets/'+identifier+'/query',data={'columns':['id','value'],'sort':[{'column':'id','direction':'asc'}],'limit':1}).json();assert rows['rows'][0]['value']==round_number+100,rows
   interval=panel.get_by_role('spinbutton',name='자동 갱신 간격 (분)',exact=True);save=panel.get_by_role('button',name='간격 저장',exact=True);interval.fill('0');page.screenshot(path=str(out/'01-invalid-schedule.png'));observed={'invalid_save_enabled':save.is_enabled(),'max':interval.get_attribute('max')};(out/'schedule-observed.json').write_text(json.dumps(observed,indent=2)+'\n')
   if not probe:expect(save).to_be_disabled()
   interval.fill('1')
   with page.expect_response(lambda r:r.request.method=='PATCH' and r.url.endswith('/api/managed-sources/'+identifier)) as changed:save.click()
   assert changed.value.ok
   if not probe:expect(save).to_be_disabled(timeout=30000)
   assert get('/managed-sources/'+identifier)['refresh_interval_seconds']==60
   if not probe:
    interval.fill('1.5');expect(save).to_be_disabled();interval.fill('43201');expect(save).to_be_disabled()
    interval.fill('43200')
    with page.expect_response(lambda r:r.request.method=='PATCH' and r.url.endswith('/api/managed-sources/'+identifier)) as monthly:save.click()
    assert monthly.value.ok;expect(save).to_be_disabled(timeout=30000);assert get('/managed-sources/'+identifier)['refresh_interval_seconds']==2592000
    # Successful mutation followed by failed list synchronization must not resubmit.
    def fail_list(route):route.fulfill(status=503,json={'detail':'Temporary dataset list error'})
    page.route('**/api/datasets',fail_list);interval.fill('2')
    with page.expect_response(lambda r:r.request.method=='PATCH' and r.url.endswith('/api/managed-sources/'+identifier)) as committed:save.click()
    assert committed.value.ok;expect(save).to_be_disabled(timeout=30000);expect(panel.get_by_role('button',name='새로고침',exact=True)).to_be_visible();assert get('/managed-sources/'+identifier)['refresh_interval_seconds']==120;page.screenshot(path=str(out/'03-saved-sync-recovery.png'));page.unroute('**/api/datasets',fail_list);panel.get_by_role('button',name='새로고침',exact=True).click();expect(panel.get_by_role('button',name='새로고침',exact=True)).to_have_count(0,timeout=30000)
   # Normal lifecycle, invalid API and snapshots continue across failed extraction.
   assert page.request.patch(url+'/api/managed-sources/'+identifier,data={'refresh_interval_seconds':59}).status==422
   old=get('/managed-sources/'+identifier)['current_version_id']
   with psycopg.connect(source_url) as source:source.execute('ALTER TABLE facts ADD COLUMN unexpected TEXT')
   failed=wait(post('/managed-sources/'+identifier+'/refresh',{}));assert failed['status']=='failed';detail=get('/managed-sources/'+identifier);assert detail['current_version_id']==old and detail['status']=='failed'
   assert get('/datasets/'+identifier)['rows']==50
   with psycopg.connect(source_url) as source:source.execute('ALTER TABLE facts DROP COLUMN unexpected')
   assert wait(post('/managed-sources/'+identifier+'/refresh',{}))['status']=='succeeded'
   assert page.request.patch(url+'/api/managed-sources/'+identifier,data={'refresh_interval_seconds':None}).ok
   assert get('/managed-sources/'+identifier)['refresh_interval_seconds'] is None
   # Different round hypotheses augment, never replace, the full lifecycle above.
   if round_number==2:
    assert page.request.patch(url+'/api/managed-sources/'+identifier,data={'refresh_interval_seconds':2592000}).ok
    assert get('/managed-sources/'+identifier)['next_due_at']
   elif round_number==3:
    other=post('/workspaces',{'name':'Denied workspace'})['id'];assert page.request.get(url+'/api/managed-sources/'+identifier+'?__workspace='+other).status in [403,404]
   else:
    page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
   page.reload();navigation_item(page,'데이터 관리').click();page.locator(f'.management-asset[data-dataset-id="{identifier}"]').click();page.get_by_text('갱신 상태 및 이력',exact=True).click();page.screenshot(path=str(out/'02-build-result.png'))
   assert not errors,errors;browser.close()
  print('PASS domain32 full remote build lifecycle and round',round_number)
 finally:
  with psycopg.connect(admin_url,autocommit=True) as admin:admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(database)))
