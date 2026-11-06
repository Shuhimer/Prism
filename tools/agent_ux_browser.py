"""A10/A11 browser checks against a disposable local service; provider replies are fixtures."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/prism-agent-ux');args=parser.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 p=b.new_page(viewport={'width':1440,'height':1000},locale='ko-KR');errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 p.add_init_script("Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true})")
 p.route('**/api/agent/status',lambda r:r.fulfill(json={'enabled':True,'model':'qa-model'}))
 p.route('**/api/ai-models',lambda r:r.fulfill(json={'models':[]}))
 p.route('**/api/agent/prompts',lambda r:r.fulfill(json={'prompts':[]}))
 count=[0]
 def chat(route):
  count[0]+=1
  route.fulfill(json={'message':('\n\n'.join(f'분석 근거 {i}: 관측 결과를 확인합니다.' for i in range(40)) if count[0]==1 else f'추가 분석 결과 {count[0]}'),'proposals':[],'tools':[],'model':'qa-model'})
 p.route('**/api/agent/chat',chat)
 p.goto(args.url.rstrip('/')+'/?view=work&board=design-audit')
 p.get_by_role('button',name='AI 에이전트',exact=True).click()
 panel=p.locator('.agent-panel');composer=panel.locator('#agent-message');transcript=panel.locator('.agent-conversation')
 expect(composer).to_be_visible();composer.fill('데이터를 분석해줘');composer.press('Enter')
 expect(panel.get_by_text('분석 근거 39: 관측 결과를 확인합니다.',exact=True)).to_be_visible()
 transcript.evaluate('(e)=>e.scrollTop=0');p.wait_for_timeout(100)
 position=transcript.evaluate('(e)=>e.scrollTop')
 for i in range(2,22):
  composer.fill(f'다음 분석 {i}');composer.press('Enter');expect(panel.get_by_text(f'추가 분석 결과 {i}',exact=True)).to_be_attached()
  assert abs(transcript.evaluate('(e)=>e.scrollTop')-position)<2
 latest=panel.get_by_role('button',name='새 응답 · 최신 내용으로 이동',exact=True);expect(latest).to_be_visible();latest.focus();latest.press('Enter')
 assert transcript.evaluate('(e)=>e.scrollHeight-e.scrollTop-e.clientHeight')<50
 p.screenshot(path=str(out/'01-chat-reading-position.png'))
 composer.fill('붙여넣기 테스트');composer.evaluate('(e)=>{e.focus();e.setSelectionRange(0,4)}');composer.press('Shift+F10')
 menu=p.get_by_role('menu');expect(menu.get_by_role('menuitem',name='붙여넣기',exact=False)).to_be_disabled()
 expect(menu.get_by_role('menuitem',name='붙여넣기',exact=False)).to_contain_text('Ctrl+V')
 menu.get_by_role('menuitem',name='잘라내기',exact=False).click();expect(composer).to_have_value(' 테스트')
 composer.press('Control+z');expect(composer).to_have_value('붙여넣기 테스트')
 composer.click(button='right');p.screenshot(path=str(out/'02-service-edit-menu.png'));p.keyboard.press('Escape')
 datasets=p.request.get(args.url.rstrip('/')+'/api/datasets').json()
 assert datasets,'fixture requires a registered dataset'
 for d in datasets:
  d['managed_source']={'id':d['id'],'name':d['name'],'connection':'qa','table':'fixture','current_version_id':d['id'],'status':'failed','source_as_of':'2026-10-01T00:00:00Z','last_success_at':'2026-10-02T00:00:00Z','freshness':'stale','next_due_at':None,'refresh_interval_seconds':None,'last_error':'fixture'}
 p.route('**/api/datasets',lambda r:r.fulfill(json=datasets))
 p.goto(args.url.rstrip('/')+'/?view=report&board=design-audit')
 status=p.locator('.report-data-status');expect(status).to_contain_text('갱신 실패');expect(status).to_contain_text('최근 성공 갱신');expect(status).to_contain_text('원본 기준 시각')
 p.wait_for_timeout(1500);p.screenshot(path=str(out/'03-report-data-status.png'))
 assert not errors,errors
 print('PASS 20 updates preserve reading position; keyboard jump; HTTP-style unavailable clipboard/cut/undo; report source/refresh status')
 b.close()
