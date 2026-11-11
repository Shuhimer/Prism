"""Failure history and close controls with mocked provider-facing API responses."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,default=Path('docs/images/guide/63-agent-error-history.png'));args=parser.parse_args();args.output.parent.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1200,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 me=page.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False)
 page.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']})
 page.route('**/api/agent/status',lambda route:route.fulfill(json={'enabled':True,'model':'test'}))
 page.route('**/api/ai-models',lambda route:route.fulfill(json={'models':[{'id':'test','name':'QA test model','model':'test','scope':'personal','text_only':True}]}))
 page.route('**/api/agent/prompts',lambda route:route.fulfill(json={'prompts':[]}))
 calls=[]
 def respond(route):
  if route.request.method!='POST':
   route.fulfill(json={'runs':[]});return
  calls.append(route.request.post_data_json['request'])
  if calls[-1]['message']=='긴 답변을 확인해줘':route.fulfill(json={'id':'qa-long','state':'completed','reply':{'message':'\n\n'.join(f'설명 {i}: 결과와 근거를 확인합니다.' for i in range(40)),'proposals':[],'tools':[],'model':'test'}})
  elif calls[-1]['message']=='출력 제한을 확인해줘':route.fulfill(json={'id':'qa-limit','state':'completed','reply':{'message':'Provider limit','application_reason':'output_limit','proposals':[],'tools':[],'model':'test'}})
  elif len(calls)==1:route.fulfill(status=502,json={'detail':'AI 응답의 JSON 또는 스트림 형식이 올바르지 않습니다.'})
  else:route.fulfill(json={'id':'qa-retry','state':'completed','reply':{'message':'정상 응답입니다.','proposals':[],'tools':[],'model':'test'}})
 page.route('**/api/agent/runs',respond)
 page.goto(args.url+'/?view=work');toggle=page.locator('.top-actions').get_by_role('button',name='AI 에이전트',exact=True);toggle.click()
 panel=page.get_by_role('complementary',name='AI 에이전트',exact=True)
 panel.get_by_role('textbox',name='에이전트에게 질문').fill('데이터를 설명해줘');panel.get_by_role('textbox',name='에이전트에게 질문').press('Enter')
 expect(panel.locator('.agent-conversation [role=alert]')).to_contain_text('JSON',timeout=10000)
 expect(panel.locator('.inline-error')).to_have_count(0)
 page.screenshot(path=str(args.output))
 expect(panel.get_by_role('textbox',name='에이전트에게 질문')).to_have_value('데이터를 설명해줘')
 panel.get_by_role('textbox',name='에이전트에게 질문').press('Enter')
 expect(panel.locator('.agent-conversation')).to_contain_text('정상 응답입니다.')
 page.screenshot(path=str(args.output.with_stem(args.output.stem+'-recovered')))
 assert not any('JSON' in entry['content'] for entry in calls[1]['history'])
 composer=panel.get_by_role('textbox',name='에이전트에게 질문')
 composer.fill('출력 제한을 확인해줘');composer.press('Enter')
 expect(panel.get_by_text('모델 서버가 출력 한도에서 응답을 종료했습니다. 작업 범위를 줄이거나 서버의 출력 설정을 확인해 주세요.',exact=True)).to_have_count(1)
 expect(panel.get_by_text('모델 설정의 최대 출력 토큰',exact=False)).to_have_count(0)
 page.screenshot(path=str(args.output.with_stem(args.output.stem+'-output-limit')))
 for width in [1200,780,390]:
  page.set_viewport_size({'width':width,'height':900})
  close=panel.get_by_role('button',name='에이전트 닫기',exact=True)
  rect=close.bounding_box();assert rect and rect['x']>=0 and rect['x']+rect['width']<=width+1
  close.click();expect(panel).to_have_count(0);toggle.click();expect(panel).to_be_visible()
  expect(panel.locator('.agent-conversation')).to_contain_text('정상 응답입니다.')
 page.screenshot(path=str(args.output.with_stem(args.output.stem+'-mobile')))
 composer=panel.get_by_role('textbox',name='에이전트에게 질문')
 composer.fill('긴 답변을 확인해줘');composer.press('Enter')
 expect(panel.get_by_text('설명 39: 결과와 근거를 확인합니다.',exact=True)).to_be_attached()
 transcript=panel.locator('.agent-conversation');transcript.evaluate('(e)=>e.scrollTop=0')
 composer.fill('유지할 초안');half=transcript.evaluate('(e)=>e.clientHeight')
 panel.get_by_role('button',name='채팅 크게 보기',exact=True).click()
 expect(page.locator('.agent-host-slot')).to_have_attribute('data-expanded','true')
 assert transcript.evaluate('(e)=>e.clientHeight')>half+250
 expect(composer).to_have_value('유지할 초안');expect(composer).to_be_in_viewport()
 page.screenshot(path=str(args.output.with_stem(args.output.stem+'-expanded')))
 page.set_viewport_size({'width':390,'height':650});expect(composer).to_be_in_viewport()
 expect(panel.get_by_role('button',name='에이전트 닫기',exact=True)).to_be_in_viewport()
 page.set_viewport_size({'width':390,'height':900})
 panel.get_by_role('button',name='채팅 크기 복원',exact=True).click()
 expect(page.locator('.agent-host-slot')).to_have_attribute('data-expanded','false')
 expect(composer).to_have_value('유지할 초안');assert transcript.evaluate('(e)=>e.scrollTop')<2
 page.set_viewport_size({'width':1200,'height':900})
 toggle.click();expect(panel).to_have_count(0);toggle.click()
 panel.locator('.agent-display-options>summary').click()
 with page.expect_popup() as opened:panel.locator('.agent-display-mode').select_option('window')
 child=opened.value;expect(child.get_by_role('button',name='에이전트 닫기')).to_be_visible();child.close()
 expect(page.locator('.agent-host-slot')).to_have_count(0,timeout=5000)
 assert not errors,errors
 browser.close();print('PASS: inline error history, retry, excluded error context, close/reopen at three widths, top toggle and separate-window close.')
