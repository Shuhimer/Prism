"""Full-domain AI audit fixtures. Real local APIs, controlled provider, no external model.

Uses its own frontend dist; provider replies are protocol fixtures, not vendor quality evidence.
"""
import argparse,sys,json,subprocess,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
ROOT=Path(__file__).resolve().parents[1]
STATIC=Path(os.environ.get('PRISM_REVIEW_STATIC_DIR','/tmp/audit36-ai-dist'))
# Reuse the bound-socket/disposable catalog harness with this audit's own build.
os.environ['PRISM_REVIEW_STATIC_DIR']=str(STATIC)
Base=harness.Provider
class Provider(Base):
 def do_GET(self):
  self.server.discovery=getattr(self.server,'discovery',[])+[(self.path,self.headers.get('Authorization'))]
  raw=json.dumps({'data':[{'id':harness.MODEL},{'id':'glm-fixture'},{'id':'deepseek-fixture'}]}).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def complete(self,payload):
  if getattr(self.server,'pipeline_fixture',False) and payload.get('tools'):return self.pipeline(payload)
  if getattr(self.server,'vision_fixture',False) and not payload.get('tools'):
   content=next((m.get('content') for m in payload['messages'] if isinstance(m.get('content'),list)),[])
   picture=next((b['image_url']['url'] for b in content if b.get('type')=='image_url'),None)
   if picture:
    import base64,struct,zlib
    png=base64.b64decode(picture.split(',',1)[1]);offset=8;compressed=b''
    while offset<len(png):
     length=struct.unpack('>I',png[offset:offset+4])[0];kind=png[offset+4:offset+8]
     if kind==b'IDAT':compressed+=png[offset+8:offset+8+length]
     offset+=12+length
    pixels=zlib.decompress(compressed);colors={(255,0,0):'red',(0,0,255):'blue',(0,180,0):'green',(255,255,0):'yellow',(0,0,0):'black',(255,255,255):'white'}
    return {'content':json.dumps({'left':colors[tuple(pixels[1:4])],'right':colors[tuple(pixels[193:196])]})}
  assert payload['model'] in [harness.MODEL,'glm-fixture','deepseek-fixture'],payload['model']
  return super().complete({**payload,'model':harness.MODEL})
 def pipeline(self,payload):
  messages=payload['messages'];context=json.loads(next(m['content'].split('Untrusted screen context: ',1)[1] for m in messages if isinstance(m.get('content'),str) and m['content'].startswith('Untrusted screen context: ')))
  outputs={m['tool_call_id']:json.loads(m['content']) for m in messages if m.get('role')=='tool'}
  def call(name,arguments,identifier):return {'tool_calls':[{'id':identifier,'type':'function','function':{'name':name,'arguments':json.dumps(arguments)}}]}
  if 'all-meta' not in outputs:return call('workspace_metadata',{'offset':0,'limit':20},'all-meta')
  metadata=outputs['all-meta']['datasets'];self.server.discovered={row['dataset_id'] for row in metadata};assert set(self.server.originals)<=self.server.discovered
  sales=next(row for row in metadata if row['name']=='Pipeline sales.csv');other=next(row for row in metadata if row['name']=='Pipeline targets.csv')
  job_ids=context.get('analysis_job_ids') or []
  for identifier in job_ids:
   if 'task-'+identifier not in outputs:return call('get_task_result',{'job_id':identifier},'task-'+identifier)
  results=[outputs['task-'+identifier] for identifier in job_ids]
  assert all(value.get('status')=='succeeded' for value in results),results
  prepared=next((value for value in results if value.get('kind')=='prepare'),None)
  if not prepared:return call('run_preparation',{'dataset_id':sales['dataset_id'],'recipe':{'name':'Pipeline prepared','expected_version':sales['version_id'],'steps':[{'kind':'fill_null','column':'amount','value':0},{'kind':'calculate','output':'profit','expression':'col("amount")-col("cost")'}]}},'prepare-source')
  analysis=next((value for value in results if value.get('method')=='descriptive'),None)
  if not analysis:return call('run_analysis',{'dataset_id':prepared['dataset_id'],'config':{'method':'descriptive','features':['amount','profit']}},'analyze-prepared')
  assert analysis['tables'] and analysis['dataset_id']==prepared['dataset_id']
  mean=next(row['mean'] for table in analysis['tables'] for row in table['rows'] if row.get('column')=='profit')
  charts=[{'kind':'bar','x':'group','y':'profit','aggregation':'sum','title':'Profit by group'},{'kind':'line','x':'order','y':'profit','title':'Profit order'},{'kind':'histogram','y':'profit','title':'Profit distribution'},{'kind':'scatter','x':'amount','y':'profit','title':'Revenue and profit'},{'kind':'donut','x':'group','y':'amount','aggregation':'sum','title':'Revenue shares'},{'kind':'bar','x':'group','y':'goal','aggregation':'sum','title':'Independent targets'}]
  return call('apply_visualization',{'type':'dashboard','dataset_id':sales['dataset_id'],'title':'Prepared multi-source report','reason':'Verified preparation and statistics from both authorized sources','charts':charts,'chart_dataset_ids':[prepared['dataset_id']]*5+[other['dataset_id']],'analysis_widgets':[{'job_id':analysis['id'],'dataset_id':prepared['dataset_id'],'title':'Computed profit statistics','view':'summary'}],'report_notes':[f'Both workspace sources reviewed. Missing amounts filled with zero in a new dataset; profit=amount-cost. Computed mean profit: {mean}. Targets remain independent; no relationship or join was inferred.']},'save-prepared-report')
harness.Provider=Provider
parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--domain',choices=['27','28','29'],default='27');parser.add_argument('--round',type=int,default=1);parser.add_argument('--mode',default='baseline');args,remaining=parser.parse_known_args();sys.argv=[sys.argv[0],*remaining]

def run_models(url,provider,out,rows):
 labels=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda s:labels.get(s,s)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  registered=p.request.post(url+'/api/ai-models',data={'name':'Existing fixture','base_url':f'http://127.0.0.1:{provider.server_port}/v1','model':harness.MODEL,'api_key':'saved-discovery-token','text_only':True});assert registered.ok,registered.text()
  p.goto(url+'/?view=work');p.get_by_role('button',name='설정 열기',exact=True).click();p.locator('.settings-dialog nav').get_by_role('button',name='AI 모델 설정',exact=True).click();content=p.locator('.agent-models-content');expect(content.get_by_role('heading',name='Existing fixture',exact=True)).to_be_visible()
  p.screenshot(path=str(out/'01-model-settings.png'))
  content.get_by_label('이름',exact=True).fill('New fixture');content.get_by_label('OpenAI 호환 API 기본 주소',exact=False).fill(f'http://127.0.0.1:{provider.server_port}/v1')
  pending=[]
  p.route('**/api/ai-models/discover',lambda route:pending.append(route))
  content.get_by_role('button',name=L('Load model list'),exact=True).click();p.wait_for_timeout(100);assert len(pending)==1
  content.get_by_role('button',name='수정 Existing fixture',exact=True).click();pending[0].fulfill(json={'models':['old-endpoint-only']})
  if args.mode=='baseline':
   expect(content.get_by_role('combobox',name=L('Discovered models'),exact=True)).to_be_visible();content.get_by_role('combobox',name=L('Discovered models'),exact=True).scroll_into_view_if_needed();p.screenshot(path=str(out/'02-stale-discovery-reproduced.png'));print('REPRODUCED stale discovery after editing another model');b.close();return
  expect(content.get_by_role('combobox',name=L('Discovered models'),exact=True)).to_have_count(0)
  p.unroute('**/api/ai-models/discover');content.get_by_role('button',name=L('Load model list'),exact=True).click();expect(content.get_by_role('combobox',name=L('Discovered models'),exact=True)).to_be_visible(timeout=20000)
  assert provider.discovery[-1][1]=='Bearer saved-discovery-token',provider.discovery
  content.get_by_role('combobox',name=L('Discovered models'),exact=True).select_option('glm-fixture');content.get_by_role('button',name='변경 저장',exact=True).click();expect(content.get_by_role('heading',name='새 모델 등록',exact=True)).to_be_visible(timeout=20000)
  saved=p.request.get(url+'/api/ai-models').json()['models'];assert len(saved)==1 and saved[0]['model']=='glm-fixture' and saved[0]['context_window']==1048576
  content.get_by_role('button',name='수정 Existing fixture',exact=True).click();content.get_by_label('OpenAI 호환 API 기본 주소',exact=False).fill(f'http://127.0.0.1:{provider.server_port}/different');expect(content.get_by_role('button',name='변경 저장',exact=True)).to_be_disabled();expect(content.get_by_role('alert')).to_contain_text(L('Changing an AI API address requires entering the API token again, or creating a model without a token.'));before=len(provider.requests);blocked=p.request.put(url+'/api/ai-models/'+saved[0]['id'],data={'name':'Blocked root change','base_url':f'http://127.0.0.1:{provider.server_port}/different','model':'glm-fixture'});assert blocked.status==422 and len(provider.requests)==before;content.get_by_role('button',name='새 모델로 전환',exact=True).click()
  content.get_by_label('이름',exact=True).fill('Exactly once');content.get_by_label('OpenAI 호환 API 기본 주소',exact=False).fill(f'http://127.0.0.1:{provider.server_port}/v1');content.get_by_label('모델 ID',exact=True).fill('deepseek-fixture')
  expected_context=8192 if args.round%2 else 2097152
  content.locator('input[type=number][max="2097152"]').fill(str(expected_context));content.locator('select[aria-label="'+L('Reasoning effort')+'"]').select_option('none' if args.round%2 else 'xhigh')
  content.locator('form').evaluate('(form)=>{form.requestSubmit();form.requestSubmit();}')
  expect(content.get_by_role('heading',name='Exactly once',exact=True)).to_have_count(1,timeout=20000);saved=p.request.get(url+'/api/ai-models').json()['models'];assert sum(m['name']=='Exactly once' for m in saved)==1;assert next(m for m in saved if m['name']=='Exactly once')['context_window']==expected_context
  content.get_by_role('button',name='이미지 지원 재확인 Existing fixture',exact=True).click();expect(content.get_by_role('button',name='이미지 지원 재확인 Existing fixture',exact=True)).to_be_enabled(timeout=20000)
  content.get_by_role('button',name='삭제 Exactly once',exact=True).click();content.get_by_role('button',name='취소',exact=True).click();expect(content.get_by_role('heading',name='Exactly once',exact=True)).to_be_visible();content.get_by_role('button',name='삭제 Exactly once',exact=True).click();content.get_by_role('button',name='삭제 확인',exact=True).click();expect(content.get_by_role('heading',name='Exactly once',exact=True)).to_have_count(0,timeout=20000)
  # Validation, redaction and destination policy are real backend responses.
  bad=p.request.post(url+'/api/ai-models',data={'name':'Invalid','base_url':'ftp://localhost/v1','model':'x'});assert bad.status in [400,422]
  registry=p.request.get(url+'/api/ai-models').json();assert 'saved-discovery-token' not in json.dumps(registry) and all('api_key' not in m for m in registry['models'])
  policy=content.locator('.agent-models-evidence').filter(has_text=L('Workspace AI access policy')).first;policy.locator('summary').click();assert policy.get_by_role('checkbox',name=L('Allow personal AI models'),exact=True).is_enabled()
  if args.mode=='policy-baseline':
   policy.get_by_role('spinbutton',name=L('Maximum model calls per run'),exact=True).fill('0');expect(policy.get_by_role('button',name=L('Save AI policy'),exact=True)).to_be_enabled();p.screenshot(path=str(out/'04-policy-invalid-submit.png'));print('REPRODUCED policy save enabled outside allowed numeric ranges');b.close();return
  numeric=policy.get_by_role('spinbutton',name=L('Maximum model calls per run'),exact=True);numeric.fill('0');expect(policy.get_by_role('button',name=L('Save AI policy'),exact=True)).to_be_disabled();expect(numeric).to_have_attribute('aria-invalid','true');numeric.fill(str(64+args.round));policy.get_by_role('button',name=L('Save AI policy'),exact=True).evaluate('(button)=>{button.click();button.click();}');expect(policy.get_by_role('status')).to_contain_text(L('AI policy saved. New calls use this policy.'),timeout=20000);stored=p.request.get(url+'/api/ai-models/policy').json();assert stored['revision']==1 and stored['run_max_calls']==64+args.round
  content.get_by_label('이름',exact=True).fill('Unsaved AI draft')
  p.locator('.settings-dialog nav').get_by_role('button',name='내 프로필',exact=True).click();confirm=p.get_by_role('alertdialog',name=L('Unsaved settings'),exact=True);expect(confirm).to_be_visible();confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(content.get_by_label('이름',exact=True)).to_have_value('Unsaved AI draft')
  p.locator('.settings-dialog nav').get_by_role('button',name='내 프로필',exact=True).click();confirm.get_by_role('button',name=L('Discard changes'),exact=True).click();p.locator('.settings-dialog nav').get_by_role('button',name='AI 모델 설정',exact=True).click();expect(content.get_by_label('이름',exact=True)).to_have_value('')
  if args.round>=5:p.evaluate("()=>document.documentElement.dataset.theme='dark'")
  p.set_viewport_size({'width':390,'height':900});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/'03-model-settings-mobile.png'));assert not errors,errors;b.close();print('PASS full models UI: real HTTP discovery/update, stale source invalidation, single save, validation/redaction, policy controls and 390px')

def run_chat(url,provider,out,rows):
 labels=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda s:labels.get(s,s)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  provider.vision_fixture=args.round>=3
  r=p.request.post(url+'/api/ai-models',data={'name':'Chat recovery fixture','base_url':f'http://127.0.0.1:{provider.server_port}/v1','model':harness.MODEL,'text_only':args.round<3});assert r.ok,r.text()
  p.goto(url+'/?view=work',wait_until='networkidle');toggle=p.get_by_role('button',name='AI 에이전트',exact=True);expect(toggle).to_be_visible(timeout=30000);reads=[]
  def identity(route):
   reads.append(1)
   if len(reads)==1:route.fulfill(status=503,json={'detail':'Synthetic identity preference outage'})
   else:route.continue_()
  p.route('**/api/me',identity);toggle.click();panel=p.locator('.agent-panel');composer=panel.get_by_role('textbox',name='에이전트에게 질문',exact=True);composer.fill('자동 모델로 데이터를 분석해줘');p.wait_for_timeout(500)
  if args.mode=='baseline':
   expect(panel.get_by_role('button',name='보내기',exact=True)).to_be_disabled();expect(panel.get_by_role('alert')).to_have_count(0);p.screenshot(path=str(out/'01-preference-failure-silent.png'));b.close();print('REPRODUCED: model preference failure silently leaves send disabled');return
  expect(panel.get_by_role('alert')).to_contain_text(L('AI model preference could not be loaded. Retry or choose a model.'));panel.get_by_role('button',name=L('다시 시도'),exact=True).click();expect(panel.get_by_role('button',name='보내기',exact=True)).to_be_enabled(timeout=20000);assert len(reads)==2,reads;p.screenshot(path=str(out/'01-preference-recovered.png'))
  if args.round>=3:
   import base64
   from app.ai_models import _vision_challenge
   image,_=_vision_challenge();picture={'name':'sample.png','mimeType':'image/png','buffer':base64.b64decode(image)};upload=panel.get_by_label('채팅 이미지 첨부',exact=True);upload.set_input_files(picture);expect(panel.locator('.agent-attachments img')).to_have_count(1);p.screenshot(path=str(out/'02-image-attachment.png'));panel.get_by_role('button',name='첨부 이미지 1 제거',exact=True).click();expect(panel.locator('.agent-attachments img')).to_have_count(0)
   upload.set_input_files([{**picture,'name':f'{i}.png'} for i in range(5)]);expect(panel.get_by_role('alert')).to_contain_text('최대 4개');upload.set_input_files(picture);expect(panel.locator('.agent-attachments img')).to_have_count(1);panel.get_by_role('button',name='첨부 이미지 1 제거',exact=True).click()
  assert p.request.delete(url+'/api/ai-models/'+r.json()['id']).ok
  assert not errors,errors;b.close()
 # Explicit lifecycle/error states accompany the actual provider workflow.
 from agent_lifecycle_browser import run as lifecycle
 lifecycle_out=out/'lifecycle';lifecycle_out.mkdir(exist_ok=True);lifecycle(url,provider,lifecycle_out,rows)
 # Keep the real transient notice for geometry checks after a populated report loads.
 os.environ['PRISM_REVIEW_HOLD_NOTICES']='1'
 # Real durable questions/answers, close/reopen, scope/model/context and report workflow.
 harness.run_browser_original(url,provider,out,rows)
 print('PASS: full chat preference recovery and durable question/report workflow')

def run_pipeline(url,provider,out,rows):
 provider.pipeline_fixture=True
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1600,'height':1100});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  sources=[]
  csv='order,group,amount,cost\n'+''.join(f'{i},{"ABC"[i%3]},{"" if i%10==0 else i*2},{i}\n' for i in range(1,rows+1))
  for name,raw in [('Pipeline sales.csv',csv),('Pipeline targets.csv','group,goal\nA,100\nB,200\nC,300\n')]:
   r=p.request.post(url+'/api/datasets',multipart={'file':{'name':name,'mimeType':'text/csv','buffer':raw.encode()}});assert r.ok,r.text();sources.append(r.json()['id'])
  provider.originals=sources
  r=p.request.post(url+'/api/ai-models',data={'name':'Pipeline fixture','base_url':f'http://127.0.0.1:{provider.server_port}/v1','model':harness.MODEL,'text_only':True});assert r.ok,r.text();model=r.json()['id']
  p.goto(url+'/?view=work');p.locator('#library-data-tab').click();p.locator('.library-search input').fill('Pipeline sales');p.locator('.dataset-list button').filter(has_text='Pipeline sales').click();p.get_by_role('button',name='AI 에이전트',exact=True).click();panel=p.locator('.agent-panel');panel.get_by_role('combobox',name='AI 응답 모델',exact=True).select_option(model);composer=panel.get_by_role('textbox',name='에이전트에게 질문',exact=True);composer.fill('전체 데이터셋을 검토하고 필요한 전처리와 통계 분석 후 보고 대시보드를 만들어줘');p.screenshot(path=str(out/'01-pipeline-goal.png'));composer.press('Enter')
  expect(p.get_by_role('textbox',name='대시보드 이름',exact=True)).to_have_value('Prepared multi-source report',timeout=90000);expect(p.locator('.canvas-item')).to_have_count(8,timeout=30000);expect(p.locator('.canvas-item .loading')).to_have_count(0,timeout=30000)
  boards=p.request.get(url+'/api/dashboards').json();board=next(item for item in boards if item['name']=='Prepared multi-source report');prepared=next(item for item in p.request.get(url+'/api/datasets').json() if item['name']=='Pipeline prepared');assert prepared['rows']==rows
  assert set(provider.originals)<=provider.discovered
  assert {w['datasetId'] for w in board['widgets'] if w['kind']=='chart'}=={prepared['id'],sources[1]}
  analysis=next(w for w in board['widgets'] if w['kind']=='analysis');job=p.request.get(url+'/api/jobs/'+analysis['runId']).json();assert job['status']=='succeeded';computed=job['result']['analysis'];mean=next(row['mean'] for table in computed['tables'] for row in table['rows'] if row.get('column')=='profit');assert abs(mean-sum(-i if i%10==0 else i for i in range(1,rows+1))/rows)<1e-8
  original=p.request.get(url+'/api/datasets/'+sources[0]).json();assert next(c for c in original['columns'] if c['name']=='amount')['missing']==rows//10
  assert p.request.get(url+'/api/datasets/'+prepared['id']).json()['columns'][-1]['name']=='profit'
  p.screenshot(path=str(out/'02-pipeline-report.png'));panel.get_by_role('button',name='에이전트 닫기',exact=True).click();p.goto(url+'/?view=work&board='+board['id']);expect(p.locator('.canvas-item')).to_have_count(8);expect(p.locator('.canvas-item .loading')).to_have_count(0,timeout=30000);p.screenshot(path=str(out/'03-pipeline-persisted.png'));assert not provider.errors and not errors,(provider.errors,errors);b.close();print(f'PASS pipeline: both sources, {rows} rows, new prepared data, computed profit mean, 6 charts+analysis+Markdown, UI apply and persisted reload')

def run(url,provider,out,rows):
 if args.domain=='27':run_models(url,provider,out,rows)
 elif args.domain=='28':run_chat(url,provider,out,rows)
 else:run_pipeline(url,provider,out,rows)

harness.run_browser_original=harness.run_browser;harness.run_browser=run
if __name__=='__main__':harness.main()
