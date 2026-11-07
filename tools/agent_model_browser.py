"""Explicit model selection survives closing and reopening the chat panel."""
import argparse
from playwright.sync_api import sync_playwright, expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1200,'height':900})
 page.route('**/api/agent/status',lambda r:r.fulfill(json={'enabled':True,'model':'automatic'}))
 page.route('**/api/ai-models',lambda r:r.fulfill(json={'models':[{'id':'glm','name':'GLM','model':'glm-5.3','scope':'personal','text_only':True},{'id':'gpt','name':'GPT','model':'gpt-4o','scope':'workspace','vision_status':'supported'}]}))
 page.route('**/api/agent/prompts',lambda r:r.fulfill(json={'prompts':[]}))
 calls=[]
 def chat(r):
  if r.request.method!='POST':
   r.fulfill(json={'runs':[]});return
  calls.append(r.request.post_data_json['request'])
  r.fulfill(json={'id':'qa-model-choice','state':'completed','reply':{'message':'Selected model used','model':'glm-5.3','model_id':'glm','proposals':[],'tools':[]}})
 page.route('**/api/agent/runs',chat)
 page.goto(args.url+'/?view=work')
 toggle=page.locator('.top-actions').get_by_role('button',name='AI 에이전트',exact=True);toggle.click()
 panel=page.get_by_role('complementary',name='AI 에이전트',exact=True)
 panel.locator('.agent-settings>summary').click()
 select=panel.get_by_role('combobox',name='AI 응답 모델');select.select_option('glm')
 panel.get_by_role('button',name='에이전트 닫기',exact=True).click();toggle.click()
 panel.locator('.agent-settings>summary').click();expect(select).to_have_value('glm')
 panel.get_by_role('textbox',name='에이전트에게 질문').fill('차트 구현해줘')
 panel.get_by_role('textbox',name='에이전트에게 질문').press('Enter')
 expect(panel.locator('.agent-conversation')).to_contain_text('Selected model used')
 assert calls[0]['model_id']=='glm',calls
 browser.close();print('PASS: selection survives panel remount; explicit ID reaches chat API')
