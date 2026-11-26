"""Disposable real app with injected lifecycle responses; never contacts an external model."""
import json
from collections import Counter
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness

def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda error:errors.append(str(error)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False)
  assert p.request.patch(url+'/api/me',data={key:me[key] for key in ['display_name','preferences','revision']}).ok
  p.route('**/api/agent/status',lambda route:route.fulfill(json={'enabled':True,'model':'lifecycle-fixture'}))
  p.route('**/api/agent/prompts',lambda route:route.fulfill(json={'prompts':[]}))
  reads=Counter();submitted=[];answers=[];cancelled=[]
  source={'message':'진행 중 작업 열기','context':{'page':'builder','text':''},'user_answers':[]}
  plan={'id':'prior-plan','phase':'plan','summary':'이전 단계의 검증 결과를 유지하고 있습니다.','steps':['자료 확인','분석 이어가기']}
  def reply(**fields):return {'message':'','proposals':[],'tools':[],'model':'lifecycle-fixture',**fields}
  def run_value(identifier,state,value,request=None):return {'id':identifier,'state':state,'request':request or source,'reply':value}
  def history(route):
   if route.request.method=='GET':
    route.fulfill(json={'runs':[run_value('live-1','paused' if reads['live-1']>=3 else 'running',{}),run_value('reopened-1','running',{})]});return
   body=route.request.post_data_json['request'];submitted.append(body['message'])
   if body['message']=='질문해줘':
    route.fulfill(json=run_value('question-1','waiting_user',reply(question={'id':'q','question':'분석 범위를 선택하세요.','options':['전체 데이터'],'reason':''}),body))
   elif body['message']=='실행 중 취소 검사':route.fulfill(json=run_value('cancel-1','running',reply(progress=[plan]),body))
   elif body['message']=='백그라운드 제출 확인':route.fulfill(json=run_value('background-1','completed',reply(service_changes=['sql.test'],service_jobs=[{'id':'background-job','kind':'connector_query_preview','status':'queued'}]),body))
   else:route.fulfill(json=run_value('new-1','running',reply(progress=[plan]),body))
  p.route('**/api/agent/runs',history)
  def read(route):
   identifier=route.request.url.rsplit('/',1)[-1];reads[identifier]+=1
   if identifier=='live-1':
    if reads[identifier]==2:route.fulfill(status=503,json={'detail':'transient observation failure'});return
    route.fulfill(json=run_value(identifier,'paused' if reads[identifier]>=3 else 'running',reply(message='자료 확인 결과를 보존했습니다.' if reads[identifier]>=3 else '',progress=[plan])))
   elif identifier=='reopened-1':route.fulfill(json=run_value(identifier,'running',reply(progress=[plan])))
   else:route.fulfill(json=run_value(identifier,'completed',reply(message='한 번만 실행한 응답입니다.')))
  p.route('**/api/agent/runs/live-1',read);p.route('**/api/agent/runs/new-1',read);p.route('**/api/agent/runs/reopened-1',read)
  def cancel(route):
   identifier=route.request.url.split('/')[-2];cancelled.append(identifier)
   if identifier=='reopened-1' and cancelled.count(identifier)==1:route.fulfill(status=503,json={'detail':'Stop failed'});return
   route.fulfill(json={'id':identifier,'state':'cancelled'})
  p.route('**/api/agent/runs/*/cancel',cancel)
  def answer(route):answers.append(route.request.post_data_json);route.fulfill(status=409,json={'detail':'No pending question'})
  p.route('**/api/agent/runs/*/answer',answer)
  p.goto(url+'/?view=work',wait_until='networkidle');p.get_by_role('button',name='AI 에이전트',exact=True).click()
  panel=p.locator('.agent-panel');composer=panel.get_by_role('textbox',name='에이전트에게 질문',exact=True)
  panel.locator('.agent-task-history>summary').click()
  panel.locator('[data-run-id="live-1"]').get_by_role('button',name='진행 보기',exact=True).click()
  expect(panel.get_by_text(plan['summary'],exact=True)).to_be_visible()
  p.screenshot(path=str(out/'01-live-restoration.png'))
  expect(panel.get_by_text('작업이 일시 중단되었습니다. 완료된 결과는 보존됩니다.',exact=True)).to_be_visible(timeout=15000)
  expect(panel.get_by_text('자료 확인 결과를 보존했습니다.',exact=True)).to_be_visible()
  expect(panel.locator('.agent-turn-error')).to_have_count(0)
  assert reads['live-1']==3
  panel.locator('[data-run-id="reopened-1"]').get_by_role('button',name='진행 보기',exact=True).click()
  stop=panel.locator('form').get_by_role('button',name='작업 중단',exact=True)
  expect(stop).to_be_enabled();stop.click()
  expect(panel.get_by_text('Stop failed',exact=True)).to_be_visible();expect(stop).to_be_enabled()
  assert cancelled==['reopened-1']
  stop.click();expect(panel.get_by_text('작업이 취소되었습니다. 완료된 결과는 보존됩니다.',exact=True)).to_be_visible()
  expect(panel.locator('form').get_by_role('button',name='보내기',exact=True)).to_be_visible()
  assert cancelled==['reopened-1','reopened-1']
  panel.locator('.agent-task-history>summary').click()
  p.screenshot(path=str(out/'02-paused-evidence.png'))
  composer.fill('중복 전송 검사')
  composer.evaluate("e=>{for(let i=0;i<2;i++)e.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));}")
  expect(panel.get_by_text('한 번만 실행한 응답입니다.',exact=True)).to_be_visible()
  assert submitted.count('중복 전송 검사')==1
  composer.fill('질문해줘');composer.press('Enter')
  expect(panel.get_by_text('분석 범위를 선택하세요.',exact=True)).to_be_visible()
  panel.get_by_role('button',name='질문 취소',exact=True).click()
  expect(panel.locator('.agent-question-options')).to_have_count(0)
  assert cancelled==['reopened-1','reopened-1','question-1']
  composer.fill('실행 중 취소 검사')
  with p.expect_response(lambda response:response.url.endswith('/api/agent/runs') and response.request.method=='POST'):composer.press('Enter')
  expect(panel.locator('.agent-thinking')).to_be_visible()
  panel.get_by_role('button',name='작업 중단',exact=True).click()
  expect(panel.get_by_text('작업이 취소되었습니다. 완료된 결과는 보존됩니다.',exact=True)).to_be_visible()
  assert cancelled==['reopened-1','reopened-1','question-1','cancel-1'] and not answers
  composer.fill('백그라운드 제출 확인');composer.press('Enter')
  expect(panel.get_by_text('백그라운드 작업을 제출했습니다.',exact=True)).to_be_visible()
  expect(panel.get_by_text('요청한 앱 작업을 반영했습니다.',exact=True)).to_have_count(0)
  panel.get_by_text('제출한 백그라운드 작업',exact=True).click()
  expect(panel.get_by_text('background-job',exact=True)).to_be_visible()
  p.screenshot(path=str(out/'03-submission-receipt.png'))
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'history_live_progress':True,'read_retry':True,'paused_evidence_retained':True,'duplicate_submissions':submitted.count('중복 전송 검사'),'question_cancel_does_not_answer_again':not answers,'cancelled_runs':cancelled,'background_submission_distinct':True,'browser_errors':errors},indent=2)+'\n')
  browser.close()
 print('PASS: restored progress, transient read retry, paused evidence, atomic submission, question cancellation, live cancellation, background job receipt')

harness.run_browser=run
if __name__=='__main__':harness.main()
