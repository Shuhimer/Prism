"""Operational UI audit: real local API plus controlled job/status faults. No production jobs."""
import argparse,json,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--round',type=int,default=1);parser.add_argument('--baseline',action='store_true');parser.add_argument('--history-baseline',action='store_true');parser.add_argument('--jobs-baseline',action='store_true');args,rest=parser.parse_known_args();sys.argv=[sys.argv[0],*rest]
def run(url,provider,out,rows):
 labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text());L=lambda text:labels.get(text,text)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,default_page='modeler',theme='dark' if args.round%2==0 else 'light');assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  assert p.request.get(url+'/api/operations').status==404
  # Actual local task, result and context lifecycle.
  upload=p.request.post(url+'/api/datasets',multipart={'file':{'name':'operations.csv','mimeType':'text/csv','buffer':b'group,value\nA,1\nA,2\nB,3\nB,4\n'}});assert upload.ok,upload.text()
  identifier=upload.json()['id'];task=p.request.post(url+f'/api/datasets/{identifier}/analysis?background=true',data={'method':'descriptive','features':['value']});assert task.ok,task.text();task=task.json();until=time.monotonic()+20
  while task['status'] in ['queued','running'] and time.monotonic()<until:
   time.sleep(.1);task=p.request.get(url+'/api/jobs/'+task['id']).json()
  assert task['status']=='succeeded' and task['result']['analysis']['tables'];receipt=p.request.get(url+'/api/jobs/'+task['id']+'/context');assert receipt.ok and receipt.json()['inputs'][0]['id']==identifier
  assert p.request.get(url+'/api/jobs/unknown/context').status==404
  assert p.request.post(url+'/api/jobs/'+task['id']+'/cancel').status==409
  assert p.request.post(url+f'/api/datasets/{identifier}/analysis',data={'method':'unknown'}).status==422
  job={'id':'operation-ui','kind':'prepare','status':'running','created_at':'2026-11-08T01:00:00Z','updated_at':'2026-11-08T01:00:00Z','result':None,'error':None};attempts=[];pending=[];stage=['error']
  list_hold=[False];list_pending=[]
  def listing(r):
   if list_hold[0]:list_pending.append(r)
   else:r.fulfill(json=[job])
  p.route('**/api/jobs',listing)
  def context(r):
   attempts.append(r.request.url)
   if stage[0]=='error':stage[0]='hold';r.fulfill(status=503,json={'detail':'Job observation temporarily unavailable'});return
   if stage[0]=='hold':pending.append(r);return
   completed={**job,'kind':'agent_insight','status':'succeeded','result':{'value':{'text':'## 지역 매출\n\n| 지역 | 매출 |\n| --- | ---: |\n| 서울 | 42 |'}}}
   outcome={**job,'status':'failed','error':'Analysis fixture failed'} if stage[0]=='failed' else completed
   r.fulfill(json={'job':outcome,'inputs':[{'id':upload.json()['id'],'name':'operations.csv'}]})
  p.route('**/api/jobs/operation-ui/context',context)
  def profile(r):
   response=r.fetch();body=response.json();body['mode']='cluster';r.fulfill(response=response,json=body)
  p.route('**/api/me',profile)
  p.goto(url+'/?view=work');expect(p.get_by_role('button',name=L('Open job and result'),exact=True)).to_be_visible()
  if args.jobs_baseline or args.round>=2:
   list_hold[0]=True;refresh=p.locator('.modeler-jobs').get_by_role('button',name='새로고침',exact=True);refresh.click()
   for _ in range(100):
    if len(list_pending)>=1:break
    p.wait_for_timeout(20)
   assert len(list_pending)==1;refresh.click()
   for _ in range(100):
    if len(list_pending)>=2:break
    p.wait_for_timeout(20)
   assert len(list_pending)==2;list_pending[1].fulfill(json=[{**job,'status':'failed'}]);expect(p.locator('.job-row .badge')).to_have_text('실패');list_pending[0].fulfill(json=[{**job,'status':'queued'}]);expect(p.locator('.job-row .badge')).to_have_text('대기 중' if args.jobs_baseline else '실패');p.locator('.modeler-jobs').scroll_into_view_if_needed();p.screenshot(path=str(out/'07-jobs-refresh-order.png'))
   if args.jobs_baseline:print('REPRODUCED: older jobs refresh overwrites newer status');b.close();return
   list_hold[0]=False
  p.get_by_role('button',name=L('Open job and result'),exact=True).click();dialog=p.get_by_role('dialog',name=L('Job details'),exact=True);expect(dialog.get_by_role('alert')).to_contain_text('Job observation temporarily unavailable');dialog.get_by_role('alert').scroll_into_view_if_needed();p.screenshot(path=str(out/'01-job-observation-error.png'))
  if args.baseline:
   expect(dialog.get_by_role('button',name='다시 시도',exact=True)).to_have_count(0);print('REPRODUCED: transient observation error stops JobDetails forever without retry');b.close();return
  dialog.get_by_role('button',name='다시 시도',exact=True).click();p.wait_for_timeout(4500);assert len(pending)==1,len(pending);stage[0]='complete';pending[0].fulfill(json={'job':job,'inputs':[]});expect(dialog.get_by_role('status')).to_contain_text('완료',timeout=10000);p.screenshot(path=str(out/'02-job-recovered.png'))
  expect(dialog.get_by_role('heading',name='지역 매출',exact=True)).to_be_visible()
  expect(dialog.get_by_role('cell',name='42',exact=True)).to_be_visible()
  expect(dialog.get_by_role('heading',name='입력 데이터 및 작업 정보',exact=True)).to_be_visible()
  expect(dialog.get_by_role('button',name='operations.csv',exact=True)).to_be_visible()
  if args.round>=5:
   p.set_viewport_size({'width':390,'height':844});p.screenshot(path=str(out/'02b-job-mobile.png'));assert dialog.evaluate('(el)=>el.scrollWidth<=el.clientWidth+1');p.set_viewport_size({'width':1440,'height':1000})
  dialog.get_by_role('button',name='닫기',exact=True).click()
  if args.round>=3:
   stage[0]='hold';before=len(pending);p.get_by_role('button',name=L('Open job and result'),exact=True).click();expect(dialog).to_be_visible();p.wait_for_timeout(100);assert len(pending)==before+1;dialog.get_by_role('button',name='닫기',exact=True).click();stage[0]='complete';pending[-1].fulfill(json={'job':job,'inputs':[]});expect(dialog).to_have_count(0)
  if args.round>=4:
   stage[0]='failed';p.get_by_role('button',name=L('Open job and result'),exact=True).click();expect(dialog.get_by_role('alert')).to_contain_text('Analysis fixture failed');count=len(attempts);p.wait_for_timeout(2100);assert len(attempts)==count;dialog.get_by_role('button',name='닫기',exact=True).click()
  p.get_by_role('button',name='설정 열기',exact=True).click();nav=p.locator('.settings-dialog nav');snapshot={'jobs':{'queued':5,'running':2,'failed':1},'oldest_queued_seconds':12,'pending_outbox':1,'expired_leases':0,'alerts':[{'metric':'oldest_queued_seconds','value':12,'threshold':10}]};failed=[True]
  def ops(r):
   if failed[0]:failed[0]=False;r.fulfill(status=503,json={'detail':'Operations fixture temporarily unavailable'})
   else:r.fulfill(json=snapshot)
  p.route('**/api/operations',ops);p.route('**/api/operations/capacity',lambda r:r.fulfill(json={'scope':'workspace','reserved_units':{'interactive':2},'limits':{'interactive':3},'blocked_jobs':2}));nav.get_by_role('button',name='운영 상태',exact=True).click();content=p.locator('.settings-content');expect(content.get_by_role('alert').filter(has_text='Operations fixture temporarily unavailable')).to_be_visible();content.get_by_role('button',name='상태 새로고침',exact=True).click();expect(content.locator('.operations-summary')).to_contain_text('5');expect(content.get_by_role('alert').filter(has_text='12')).to_be_visible();capacityAlert=content.get_by_role('alert').filter(has_text='Queued jobs exceed');expect(capacityAlert).to_be_visible();assert capacityAlert.evaluate('(el)=>!el.closest("details")');expect(content.locator('details').filter(has_text='실행 용량')).to_have_attribute('open','');p.screenshot(path=str(out/'03-operations-state.png'))
  if args.round>=5:
   p.set_viewport_size({'width':390,'height':844});p.screenshot(path=str(out/'03b-operations-mobile.png'));assert content.evaluate('(el)=>el.scrollWidth<=el.clientWidth+1');p.set_viewport_size({'width':1440,'height':1000})
  nav.get_by_role('button',name='사용자 수행 이력',exact=True).click();expect(content.get_by_role('heading',name='사용자 수행 이력')).to_be_visible();expect(content.locator('.audit-event').first).to_be_visible();search=content.get_by_label('계정 ID로 필터',exact=True)
  if args.history_baseline:
   search.press('n');expect(search).to_be_disabled();p.screenshot(path=str(out/'06-history-typing-blocked.png'));print('REPRODUCED: activity search disables after each keystroke during debounce/request');b.close();return
  search.press_sequentially('no-such-subject',delay=40);expect(search).to_have_value('no-such-subject');expect(content.get_by_text('조회할 수행 이력이 없습니다.',exact=True)).to_be_visible();content.get_by_label('계정 ID로 필터',exact=True).fill('');expect(content.locator('.audit-event').first).to_be_visible()
  history_failure=[True]
  def history(r):
   if history_failure[0] and 'subject=fixture-failure' in r.request.url:history_failure[0]=False;r.fulfill(status=503,json={'detail':'Activity fixture unavailable'})
   else:r.continue_()
  p.route('**/api/admin/activity?*',history);search.fill('fixture-failure');expect(content.get_by_role('alert')).to_contain_text('Activity fixture unavailable');expect(content.locator('.audit-event')).to_have_count(0);content.get_by_role('button',name='다시 시도',exact=True).click();expect(content.get_by_text('조회할 수행 이력이 없습니다.',exact=True)).to_be_visible();search.fill('');expect(content.locator('.audit-event').first).to_be_visible();p.screenshot(path=str(out/'04-activity-real-api.png'));nav.get_by_role('button',name='운영 상태',exact=True).click();expect(content.locator('.operations-summary')).to_be_visible(timeout=30000);p.set_viewport_size({'width':390,'height':844});p.screenshot(path=str(out/'05-operations-mobile.png'));assert content.evaluate('(el)=>el.scrollWidth<=el.clientWidth+1');p.set_viewport_size({'width':1440,'height':1000});content.get_by_role('button',name='최근 서버 작업',exact=True).click();expect(p.locator('.modeler-jobs h2')).to_have_text('최근 서버 작업',timeout=30000);assert not errors,errors;b.close();print('PASS operations: JobDetails transient retry+single in-flight poll+terminal recovery; operation error/reload+workspace metrics and recent-jobs navigation; real local activity filtering, responsive layout')
harness.run_browser=run
if __name__=='__main__':harness.main()
