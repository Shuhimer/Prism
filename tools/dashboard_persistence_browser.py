"""Real two-tab optimistic concurrency, draft recovery and dashboard deletion."""
import json
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness

def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  context=browser.new_context(viewport={'width':1440,'height':1000});a=context.new_page();b=context.new_page()
  errors=[]
  for page in [a,b]:page.on('pageerror',lambda error:errors.append(str(error)))
  me=a.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False)
  assert a.request.patch(url+'/api/me',data={key:me[key] for key in ['display_name','preferences','revision']}).ok
  widgets=[{'id':'note','kind':'markdown','config':{'title':'Summary'},'datasetId':'','content':'# Original saved report','placed':True,'layout':{'x':0,'y':0,'w':640,'h':240,'z':1}}]
  assert a.request.put(url+'/api/dashboards/conflict-review',data={'name':'Original report','widgets':widgets}).ok
  for page in [a,b]:
   page.goto(url+'/?board=conflict-review');expect(page.locator('.canvas-item')).to_have_count(1)
  def boards():return a.request.get(url+'/api/dashboards').json()
  def wait_for(predicate):
   for _ in range(100):
    result=predicate(boards())
    if result:return result
    b.wait_for_timeout(100)
   raise AssertionError('Expected persisted state not observed')
  first=a.get_by_role('textbox',name='대시보드 이름',exact=True);first.fill('Saved by first tab');first.press('Enter')
  wait_for(lambda values:any(board['id']=='conflict-review' and board['name']=='Saved by first tab' for board in values))
  second=b.get_by_role('textbox',name='대시보드 이름',exact=True);second.fill('Unsaved second tab');second.press('Enter')
  expect(b.get_by_role('button',name='초안 보존 후 서버본 불러오기',exact=True)).to_be_visible(timeout=10000)
  expect(second).to_have_value('Unsaved second tab')
  assert next(board for board in boards() if board['id']=='conflict-review')['name']=='Saved by first tab'
  b.screenshot(path=str(out/'01-conflict-preserved.png'))
  b.get_by_role('button',name='초안 보존 후 서버본 불러오기',exact=True).click()
  draft=wait_for(lambda values:next((board for board in values if board['name'].startswith('Unsaved second tab') and board['id']!='conflict-review'),None))
  assert draft['widgets']==widgets
  assert next(board for board in boards() if board['id']=='conflict-review')['name']=='Saved by first tab'
  b.goto(url+'/?board='+draft['id']);expect(b.get_by_role('textbox',name='대시보드 이름',exact=True)).to_have_value(draft['name'])
  b.screenshot(path=str(out/'02-recovered-draft.png'))
  labels=json.loads((harness.ROOT/'frontend/src/locales/ko.json').read_text())
  b.get_by_role('button',name=labels['Dashboard actions'],exact=True).click();b.get_by_role('menuitem',name=labels['Delete dashboard'],exact=True).click()
  dialog=b.get_by_role('dialog',name=labels['Delete dashboard'],exact=True)
  dialog.get_by_role('button',name='휴지통으로 이동',exact=True).click();expect(dialog).to_have_count(0,timeout=10000)
  assert not any(board['id']==draft['id'] for board in boards())
  assert any(board['id']=='conflict-review' for board in boards())
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'conflict_preserved':True,'recovered_separate_draft':True,'other_tab_not_overwritten':True,'delete_only_selected_board':True,'page_errors':errors},indent=2)+'\n')
  browser.close()
 print('PASS: two-tab conflict, unsaved draft preserved/forked/persisted, original not overwritten, selected dashboard deletion')

if __name__=='__main__':
 harness.run_browser=run
 harness.main()
