"""Isolated chat checks for missing saved models, recovery and movable panels.

Provider-facing responses are explicit browser fixtures; this tests UI contracts,
not an external model's reasoning quality.
"""
import json,shutil,subprocess,sys
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness

def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
  p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda error:errors.append(str(error)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
  assert p.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
  p.route('**/api/agent/status',lambda route:route.fulfill(json={'enabled':True,'model':'automatic'}))
  available=[{'id':'glm','name':'GLM','model':'glm-contract','scope':'personal','text_only':True,'vision_status':'unsupported'}]
  p.route('**/api/ai-models',lambda route:route.fulfill(json={'models':available}))
  p.route('**/api/agent/prompts',lambda route:route.fulfill(json={'prompts':[]}))
  sent=[]
  def submit(route):
   if route.request.method=='GET':route.fulfill(json={'runs':[]});return
   sent.append(route.request.post_data_json['request'])
   route.fulfill(json={'id':'recovered-model','state':'completed','reply':{'message':'선택 모델 복구 검증 응답','proposals':[],'tools':[],'model':'automatic'}})
  p.route('**/api/agent/runs',submit)
  p.goto(url+'/?view=work');toggle=p.locator('.top-actions').get_by_role('button',name='AI 에이전트',exact=True);toggle.click()
  panel=p.locator('.agent-panel');model=panel.get_by_role('combobox',name='AI 응답 모델',exact=True)
  model.select_option('glm');panel.get_by_role('button',name='에이전트 닫기',exact=True).click()
  available.clear();toggle.click()
  expect(model).to_have_value('glm')
  expect(model).to_contain_text('이전에 선택한 모델')
  composer=panel.get_by_role('textbox',name='에이전트에게 질문',exact=True)
  composer.fill('없어진 모델로 전송하지 않기')
  expect(panel.get_by_role('button',name='보내기',exact=True)).to_be_disabled()
  composer.press('Enter');expect(panel.locator('.agent-turn-error')).to_contain_text('이전에 선택한 모델')
  assert not sent
  p.screenshot(path=str(out/'01-missing-model.png'))
  model.select_option('');expect(panel.get_by_role('button',name='보내기',exact=True)).to_be_enabled()
  composer.press('Enter');expect(panel.locator('.agent-conversation')).to_contain_text('선택 모델 복구 검증 응답')
  assert len(sent)==1 and not sent[0].get('model_id')
  for theme in ['light','dark']:
   p.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
   for width in [1440,780,390]:
    p.set_viewport_size({'width':width,'height':1000});p.wait_for_timeout(100)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(theme,width)
    composer_box=composer.bounding_box();send_box=panel.get_by_role('button',name='보내기',exact=True).bounding_box()
    assert composer_box['y']>=0 and send_box['y']+send_box['height']<=1001,(theme,width,send_box)
    p.screenshot(path=str(out/f'02-recovered-{theme}-{width}.png'))
  p.set_viewport_size({'width':1440,'height':1000})
  panel.get_by_role('button',name='에이전트 닫기',exact=True).click();expect(panel).to_have_count(0)
  toggle.click();expect(panel.locator('.agent-conversation')).to_contain_text('선택 모델 복구 검증 응답')
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'missing_model_submission_count':0,'recovered_submission_count':len(sent),'conversation_retained':True,'screenshots':7,'page_errors':errors},indent=2)+'\n')
  browser.close()
 # Existing keyboard/failure tests share only this disposable server.
 subprocess.run([sys.executable,str(harness.ROOT/'tools/agent_error_browser.py'),'--url',url,'--output',str(out/'03-errors.png')],check=True)
 subprocess.run([sys.executable,str(harness.ROOT/'tools/agent_model_browser.py'),'--url',url],check=True)
 print('PASS: missing model blocked, auto selection recovered, history retained, responsive composer, error/keyboard/close and explicit model selection')

if __name__=='__main__':
 harness.run_browser=run
 harness.main()
