"""Real UI with controlled multi-task questions and failed-observation checkpoints."""
import json
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness

def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda error:errors.append(str(error)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
  assert p.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
  # A saved task owns its model even when the current composer preference is stale.
  model_key='prism.agent.model.v1:'+json.dumps([profile['workspace'],profile['subject']],separators=(',',':'))
  p.add_init_script(script=f"sessionStorage.setItem({json.dumps(model_key)}, 'retired-composer-model');")
  p.route('**/api/agent/status',lambda route:route.fulfill(json={'enabled':True,'model':'question-fixture'}))
  p.route('**/api/agent/prompts',lambda route:route.fulfill(json={'prompts':[]}))
  answers=[];starts=[];acks=[];reads=0;recovered=False
  states={'task-a':'waiting_user','task-b':'waiting_user'}
  def reply(**extra):return {'message':'','tools':[],'proposals':[],'model':'question-fixture',**extra}
  def request(identifier):return {'message':'범위 질문 '+identifier,'context':{'page':'builder' if identifier=='task-a' else 'management','text':'{}'},'user_answers':[],'model_id':'original-'+identifier}
  def value(identifier,state,content):return {'id':identifier,'state':state,'request':request(identifier),'reply':content}
  def list_runs(route):
   if route.request.method!='GET':starts.append(route.request.post_data_json);route.fulfill(status=409,json={'detail':'Unexpected new task'});return
   items=[value(identifier,state,{}) for identifier,state in states.items()]
   items.append(value('unstable','paused' if recovered else 'running',{}))
   route.fulfill(json={'runs':items})
  p.route('**/api/agent/runs',list_runs)
  def read_question(route):
   identifier=route.request.url.rsplit('/',1)[-1];letter=identifier[-1]
   if identifier=='task-b' and states[identifier]=='running':
    route.fulfill(status=503,json={'detail':'fixture observation unavailable'});return
   route.fulfill(json=value(identifier,states[identifier],reply(question={'id':'q-'+letter,'question':letter.upper()+' 작업 범위를 선택하세요.','options':[letter.upper()+' 추천 답변'],'reason':''})))
  p.route('**/api/agent/runs/task-a',read_question);p.route('**/api/agent/runs/task-b',read_question)
  def answer(route):
   identifier=route.request.url.split('/')[-2];body=route.request.post_data_json;answers.append({'run_id':identifier,**body});states[identifier]='running' if identifier=='task-b' else 'completed'
   if identifier=='task-b':
    content=reply(question={'id':'q-b','question':'B 작업 범위를 선택하세요.','options':['B 추천 답변'],'reason':'','answered':body['answer']})
   else:
    content=reply(message=identifier+' 답변을 처리했습니다.',proposals=[{**proposal,'title':'다른 화면에서 생성한 제안'}])
   route.fulfill(json=value(identifier,states[identifier],content))
  p.route('**/api/agent/runs/*/answer',answer)
  proposal={'type':'app_action','title':'확인 전 화면 이동','reason':'Requested application navigation','dataset_id':'','charts':[],'execution':'apply','application_id':'pending-app','app_action':{'page':'management','settings':'profile'}}
  def read_unstable(route):
   nonlocal reads
   reads+=1
   if reads>1 and not recovered:route.fulfill(status=503,json={'detail':'fixture observation unavailable'});return
   route.fulfill(json=value('unstable','paused' if recovered else 'running',reply(message='마지막으로 확인한 결과를 보존합니다.',proposals=[proposal],progress=[{'id':'prior','phase':'verified','summary':'Last verified checkpoint'}])))
  p.route('**/api/agent/runs/unstable',read_unstable)
  def complete(route):acks.append(route.request.post_data_json);route.fulfill(status=409,json={'detail':'Task is stopped'})
  p.route('**/api/agent/runs/*/complete',complete)
  p.goto(url+'/?view=work',wait_until='networkidle');p.get_by_role('button',name='AI 에이전트',exact=True).click()
  panel=p.locator('.agent-panel');history=panel.locator('.agent-task-history');history.locator('summary').click()
  history.locator('[data-run-id="task-a"]').get_by_role('button',name='작업 열기',exact=True).click()
  expect(panel.locator('[data-question-id="q-a"]').get_by_text('A 작업 범위를 선택하세요.',exact=True)).to_be_visible()
  history.locator('[data-run-id="task-b"]').get_by_role('button',name='작업 열기',exact=True).click()
  expect(panel.locator('[data-question-id="q-b"]').get_by_text('B 작업 범위를 선택하세요.',exact=True)).to_be_visible()
  history.locator('summary').click()
  composer=panel.locator('#agent-message')
  composer.fill('B 초안 보존')
  question_a=panel.locator('[data-question-id="q-a"]')
  question_a.get_by_role('button',name='직접 답변',exact=True).click()
  expect(composer).to_be_focused()
  expect(composer).to_have_attribute('aria-describedby','agent-answer-target')
  expect(composer).to_have_value('')
  expect(panel.locator('#agent-answer-target')).to_have_text('A 작업 범위를 선택하세요.')
  p.screenshot(path=str(out/'01-older-question-active.png'))
  composer.fill('A 직접 답변')
  expect(panel.get_by_role('button',name='보내기',exact=True)).to_be_enabled()
  composer.press('Enter')
  expect(panel.get_by_text('task-a 답변을 처리했습니다.',exact=True)).to_be_visible()
  expect(panel.get_by_text('다른 화면에서 생성한 제안',exact=True)).to_be_visible()
  expect(panel.get_by_text('요청 후 화면이 변경되었거나 자동 적용할 수 없습니다.',exact=False)).to_be_visible()
  assert answers==[{'run_id':'task-a','question_id':'q-a','answer':'A 직접 답변'}]
  question_b=panel.locator('[data-question-id="q-b"]')
  expect(question_b.get_by_text('B 작업 범위를 선택하세요.',exact=True)).to_be_visible()
  expect(question_b.locator('.agent-question-options')).to_have_count(1)
  question_b.get_by_role('button',name='직접 답변',exact=True).click()
  expect(composer).to_have_value('B 초안 보존')
  expect(composer).to_have_attribute('aria-describedby','agent-answer-target')
  expect(panel.locator('#agent-answer-target')).to_have_text('B 작업 범위를 선택하세요.')
  question_b.get_by_role('button',name='B 추천 답변',exact=False).click()
  expect(panel.get_by_text('작업 상태 관찰을 중지했습니다.',exact=False)).to_be_visible(timeout=15000)
  expect(question_b).to_have_count(1)
  expect(question_b.locator('.agent-question-options')).to_have_count(0)
  expect(question_b).to_contain_text('B 추천 답변')
  expect(composer).not_to_have_attribute('placeholder','답변을 입력하세요…')
  assert answers[-1]=={'run_id':'task-b','question_id':'q-b','answer':'B 추천 답변'}
  p.screenshot(path=str(out/'01-task-specific-answers.png'))
  history.locator('summary').click();history.locator('[data-run-id="unstable"]').get_by_role('button',name='진행 보기',exact=True).click()
  expect(panel.get_by_text('작업 상태 관찰을 중지했습니다.',exact=False)).to_have_count(2,timeout=15000)
  expect(panel.get_by_text('마지막으로 확인한 결과를 보존합니다.',exact=True)).to_be_visible()
  expect(panel.locator('.agent-proposal').filter(has_text='확인 전 화면 이동').get_by_role('button',name='요청한 화면 열기',exact=True)).to_be_disabled()
  expect(panel.locator('.agent-turn-error')).to_have_count(0)
  assert reads==4 and not starts and not acks
  history.locator('summary').click();p.screenshot(path=str(out/'02-observation-lost.png'))
  recovered=True
  history.locator('summary').click();history.get_by_role('button',name='작업 이력 새로고침',exact=True).click()
  history.locator('[data-run-id="unstable"]').get_by_role('button',name='작업 열기',exact=True).click()
  expect(panel.get_by_text('작업이 일시 중단되었습니다. 완료된 결과는 보존됩니다.',exact=True)).to_be_visible()
  expect(panel.locator('.agent-proposal').filter(has_text='확인 전 화면 이동').get_by_role('button',name='요청한 화면 열기',exact=True)).to_be_disabled()
  assert not starts and not acks and not errors,(starts,acks,errors)
  history.locator('summary').click();p.screenshot(path=str(out/'03-paused-proposal.png'))
  (out/'result.json').write_text(json.dumps({'task_specific_answers':answers,'read_attempts_before_recovery':4,'cross_screen_answer':True,'stale_screen_application_blocked':True,'accepted_answer_preserved_on_poll_error':True,'checkpoint_retained':True,'stopped_proposal_disabled':True,'new_task_submissions':len(starts),'application_acks':len(acks),'browser_errors':errors},indent=2)+'\n')
  browser.close()
 print('PASS: task-specific historical answers; exhausted reads retain evidence; paused/unobserved proposals disabled; no resubmission or acknowledgement')

harness.run_browser=run
if __name__=='__main__':harness.main()
