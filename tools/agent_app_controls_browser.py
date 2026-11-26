"""Real SSE tools -> workspace-wide metadata, profile changes and settings navigation.
Uses the shared disposable API/provider harness, not a remote model.
"""
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
from agent_questions_browser import tool,MODEL
from browser_navigation import navigation_item

class Provider(harness.Provider):
 def complete(self,payload):
  assert payload['model']==MODEL
  messages=payload['messages']
  if any(m.get('role')=='system' and m.get('content','').startswith('Generate next user prompts') for m in messages):return {'content':'{"prompts":[]}'}
  if not payload.get('tools'):return {'content':'Text-only contract model'}
  command=next(m['content'] for m in reversed(messages) if m.get('role')=='user' and isinstance(m.get('content'),str) and m['content'] in {'전체 데이터셋을 살펴봐줘','내 테마를 다크로 변경해줘','프로필 설정을 열어줘','요약 통계 길잡이를 열어줘','여기서 Q-Q 분석 설정을 열어줘'})
  outputs={m['tool_call_id']:json.loads(m['content']) for m in messages if m.get('role')=='tool'}
  if command=='전체 데이터셋을 살펴봐줘':
   if 'meta-0' not in outputs:return {'tool_calls':[{'id':'meta-0','type':'function','function':{'name':'workspace_metadata','arguments':'{"offset":0,"limit":1}'}}]}
   if 'meta-1' not in outputs:return {'tool_calls':[{'id':'meta-1','type':'function','function':{'name':'workspace_metadata','arguments':'{"offset":1,"limit":1}'}}]}
   rows=outputs['meta-0']['datasets']+outputs['meta-1']['datasets']
   assert len({r['dataset_id'] for r in rows})==2
   assert all(r['columns'] for r in rows)
   return {'content':'전체 2개 데이터셋의 메타데이터를 확인했습니다: '+', '.join(r['name'] for r in rows)}
  if command=='요약 통계 길잡이를 열어줘':
   if 'fixture-analysis_guidance' not in outputs:return tool('analysis_guidance',{'answers':{'goal':'describe'}})
   return tool('open_app',outputs['fixture-analysis_guidance']['open_app'])
  if command=='여기서 Q-Q 분석 설정을 열어줘':
   if 'fixture-analysis_guidance' not in outputs:return tool('analysis_guidance',{'answers':{'goal':'describe'}})
   if 'fixture-workspace_metadata' not in outputs:return tool('workspace_metadata',{'limit':2})
   dataset=next(row for row in outputs['fixture-workspace_metadata']['datasets'] if '영업 실적' in row['name'])
   return tool('open_app',{**outputs['fixture-analysis_guidance']['open_app'],'dataset_id':dataset['dataset_id'],'analysis_method':'qq'})
  if command=='프로필 설정을 열어줘':return tool('open_app',{'settings':'profile','title':'내 프로필'})
  if 'fixture-app_capabilities' not in outputs:return tool('app_capabilities',{'operation':'profile.update'})
  if 'fixture-app_operation' not in outputs:return tool('app_operation',{'operation':'profile.read'})
  profile=outputs['fixture-app_operation']['result']
  body={k:profile[k] for k in ['display_name','preferences','revision']}
  body['preferences']['theme']='dark'
  return tool('app_operation',{'operation':'profile.update','arguments':body})


def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
  p=browser.new_page(viewport={'width':1440,'height':1000},locale='ko-KR');errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False)
  assert p.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  for name in ['영업 실적','제품 비용']:
   assert p.request.post(url+'/api/datasets',multipart={'file':{'name':name+'.csv','mimeType':'text/csv','buffer':('group,amount\n'+''.join(f'{"AB"[i%2]},{i+1}\n' for i in range(100))).encode()}}).ok
  model=p.request.post(url+'/api/ai-models',data={'name':'App tools test','model':MODEL,'base_url':f'http://127.0.0.1:{provider.server_port}/v1','api_key':'fixture-only','text_only':True}).json()
  p.goto(url+'/?view=work',wait_until='networkidle');p.get_by_role('button',name='AI 에이전트',exact=True).click()
  panel=p.locator('.agent-panel');composer=panel.get_by_role('textbox',name='에이전트에게 질문',exact=True)
  expect(panel.locator('.agent-settings')).to_have_count(0)
  expect(panel.locator('header').get_by_role('button',name='AI 모델 관리',exact=True)).to_have_count(0)
  choice=panel.locator('form').get_by_role('combobox',name='AI 응답 모델',exact=True)
  choice.select_option(model['id']);expect(choice).to_have_value(model['id'])
  panel.locator('.agent-scope>button').click()
  expect(panel.locator('.agent-scope>div')).to_contain_text('제품 비용.csv')
  expect(panel.locator('.agent-scope>div')).to_contain_text('활성 필터: 0')
  p.screenshot(path=str(out/'00-current-context.png'))
  panel.locator('.agent-scope>button').press('Escape')
  expect(panel.locator('.agent-scope>button')).to_have_attribute('aria-expanded','false')
  expect(panel).to_be_visible()
  divider=p.get_by_role('separator',name='채팅 패널 너비 조절')
  slot=p.locator('.agent-host-slot')
  width=slot.bounding_box()['width']
  grip=divider.bounding_box()
  x,y=grip['x']+grip['width']/2,grip['y']+30
  p.mouse.move(x,y);p.mouse.down();p.mouse.move(x-80,y,steps=5);p.mouse.up()
  assert abs(slot.bounding_box()['width']-width-80)<=2
  divider.press('ArrowRight')
  assert abs(slot.bounding_box()['width']-width-70)<=2
  panel.get_by_role('button',name='에이전트 닫기',exact=True).click()
  p.get_by_role('button',name='AI 에이전트',exact=True).click()
  assert abs(slot.bounding_box()['width']-width-70)<=2
  panel.locator('.agent-display-options>button').click()
  display=panel.locator('select.agent-display-mode')
  display.select_option('float')
  expect(slot).to_have_attribute('data-mode','float')
  panel.locator('.agent-display-options>button').click()
  with p.expect_popup() as opened:
   display.select_option('window')
  popup=opened.value
  expect(popup.locator('.agent-panel')).to_be_visible()
  popup.locator('.agent-display-options>button').click()
  popup.locator('select.agent-display-mode').select_option('dock')
  expect(slot).to_have_attribute('data-mode','dock')
  assert abs(slot.bounding_box()['width']-width-70)<=2
  if panel.locator('.agent-display-options>button[aria-expanded=true]').count():panel.locator('.agent-display-options>button').click()
  def send(text):
   assert composer.aria_snapshot();composer.fill(text);composer.press('Enter')
  send('전체 데이터셋을 살펴봐줘')
  expect(panel.get_by_text('전체 2개 데이터셋의 메타데이터를 확인했습니다:',exact=False)).to_be_visible(timeout=60000)
  assert choice.bounding_box()['y']<composer.bounding_box()['y']
  expect(panel.get_by_text('화면 적용 상세',exact=True)).to_have_count(0)
  expect(panel.locator('.agent-progress-status')).to_have_count(0)
  p.screenshot(path=str(out/'01-workspace-metadata.png'))
  send('요약 통계 길잡이를 열어줘')
  expect(p.locator('.analysis-guide .guide-answer-trail button')).to_have_count(1,timeout=60000)
  expect(p.locator('.analysis-guide .guide-candidates button').first).to_be_visible()
  p.screenshot(path=str(out/'analysis-guide-agent.png'))
  send('여기서 Q-Q 분석 설정을 열어줘')
  expect(p.locator('.analysis-workbench:visible .analysis-method-choice summary')).to_contain_text(re.compile('Q[-–]Q'),timeout=60000)
  send('내 테마를 다크로 변경해줘')
  expect(p.locator('html')).to_have_attribute('data-theme','dark',timeout=60000)
  expect(panel.locator('.agent-thinking')).to_have_count(0)
  assert p.request.get(url+'/api/me').json()['preferences']['theme']=='dark'
  expect(panel.locator('.agent-progress-status')).to_have_count(0)
  p.screenshot(path=str(out/'02-saved-theme.png'))
  revision=p.request.get(url+'/api/me').json()['revision']
  task=next(row for row in p.request.get(url+'/api/agent/runs').json()['runs'] if row['request']['message']=='내 테마를 다크로 변경해줘')
  p.evaluate("localStorage.setItem('prism.theme.v1','light');window.dispatchEvent(new Event('prism-preferences-change'))")
  expect(p.locator('html')).to_have_attribute('data-theme','light')
  panel.locator('.agent-task-history > summary').click()
  p.route('**/api/me',lambda route:route.fulfill(status=503,json={'detail':'fixture refresh unavailable'}))
  panel.locator('[data-run-id="'+task['id']+'"]').get_by_role('button',name='작업 열기',exact=True).click()
  expect(panel.get_by_text('변경은 저장되었지만 화면을 갱신하지 못했습니다.',exact=False)).to_be_visible(timeout=30000)
  assert p.request.get(url+'/api/me').json()['revision']==revision
  p.screenshot(path=str(out/'02b-saved-refresh-error.png'))
  p.unroute('**/api/me')
  panel.locator('[data-run-id="'+task['id']+'"]').get_by_role('button',name='작업 열기',exact=True).click()
  expect(p.locator('html')).to_have_attribute('data-theme','dark',timeout=30000)
  expect(panel.get_by_text('변경은 저장되었지만 화면을 갱신하지 못했습니다.',exact=False)).to_have_count(0)
  assert p.request.get(url+'/api/me').json()['revision']==revision
  panel.locator('.agent-task-history > summary').click()
  send('프로필 설정을 열어줘')
  expect(p.locator('.settings-dialog')).to_be_visible(timeout=60000)
  expect(p.locator('.settings-dialog').get_by_role('heading',name='내 프로필',exact=True)).to_be_visible()
  p.screenshot(path=str(out/'03-open-settings.png'))
  p.get_by_role('button',name='설정 닫기',exact=True).click()
  for width in [780,390]:
   p.set_viewport_size({'width':width,'height':900});expect(choice).to_be_in_viewport();expect(composer).to_be_in_viewport()
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
   panel.locator('.agent-scope>button').click()
   bounds=panel.locator('.agent-scope>div').bounding_box();assert bounds and bounds['x']>=0 and bounds['x']+bounds['width']<=width
   panel.locator('.agent-scope>button').press('Escape');expect(panel).to_be_visible()
   p.screenshot(path=str(out/f'04-composer-{width}.png'))
  p.set_viewport_size({'width':1440,'height':1000})
  panel.get_by_role('button',name='에이전트 닫기',exact=True).click()
  navigation_item(p,'데이터 전처리').click()
  p.get_by_role('button',name='AI 전처리 추천',exact=True).click()
  expect(composer).to_be_visible()
  send('프로필 설정을 열어줘')
  expect(p.locator('.settings-dialog')).to_be_visible(timeout=60000)
  p.screenshot(path=str(out/'05-preparation-app-navigation.png'))
  p.get_by_role('button',name='설정 닫기',exact=True).click()
  assert all(req['model']==MODEL for req in provider.requests)
  assert not errors and not provider.errors,(errors,provider.errors)
  (out/'result.json').write_text(json.dumps({'datasets':2,'metadata_pagination':True,'guide_handoff':True,'method_setup':True,'dock_resize':True,'floating_and_popup':True,'profile_saved':True,'settings_receipt_recovery_without_repeat_write':True,'theme_applied':True,'settings_navigation':True,'preparation_app_navigation':True,'model_selection_next_to_composer':True,'widths':[1440,780,390],'browser_errors':errors},indent=2)+'\n')
  browser.close()
 print('PASS: guided analysis and method handoff, resizable dock/float/popup, workspace metadata, profile write, settings navigation and responsive layout')

harness.Provider=Provider;harness.run_browser=run
if __name__=='__main__':harness.main()
