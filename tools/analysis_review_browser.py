"""Disposable analysis UI: numeric groups, request ownership, preflight and navigation."""
from pathlib import Path
import json,math
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
from browser_navigation import navigation_item
from browser_inputs import select_value

ROOT=Path(__file__).resolve().parents[1]
L=lambda value:json.loads((ROOT/'frontend/src/locales/ko.json').read_text()).get(value,value)

def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  profile=page.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  assert page.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  csv='x,z,y,code\n'+'\n'.join(f'{math.sin(i/4)+i/100},{math.cos(i/6)+i/200},{math.sin(i/4)*2+math.cos(i/6)+i/20},{i%2}' for i in range(180))
  response=page.request.post(url+'/api/datasets',multipart={'file':{'name':'Analysis review.csv','mimeType':'text/csv','buffer':csv.encode()}});assert response.ok,response.text()
  dataset=response.json();assert next(c for c in dataset['columns'] if c['name']=='code')['numeric']
  page.goto(url+'/?view=work');navigation_item(page,'통계검정').click()
  page.locator('.method-picker:visible .picker-grid button').filter(has_text='일원 ANOVA').click()
  group=page.get_by_role('combobox',name='집단 구분 열',exact=True);select_value(group,'code')
  selector=page.locator('.feature-selector')
  if selector.get_by_role('button',name='전체 해제',exact=True).is_enabled():selector.get_by_role('button',name='전체 해제',exact=True).click()
  for name in ['x','z']:selector.get_by_role('checkbox',name=name,exact=True).check()
  execute=page.get_by_role('button',name='분석 실행',exact=True);expect(execute).to_be_enabled(timeout=30000)
  execute.click();expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000)
  expect(page.get_by_role('grid',name='컬럼 비교',exact=True)).to_have_attribute('aria-rowcount','3')
  expect(page.locator('.analysis-meta')).to_contain_text('180')
  page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/'01-numeric-group-anova.png'),full_page=True)
  # Keep a second submission in flight, then restore the previous run from history.
  held=[]
  page.route('**/api/datasets/*/analysis?background=true',lambda route:held.append(route))
  execute.click();expect(group).to_be_disabled();assert len(held)==1
  navigation_item(page,L('Analysis history & comparison')).click()
  page.get_by_role('button',name=L('Open analysis'),exact=True).first.click()
  expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000)
  expect(execute).to_be_enabled(timeout=30000)
  try:held[0].abort()
  except Exception:pass # Navigation already aborted this request.
  page.unroute('**/api/datasets/*/analysis?background=true')
  # An empty numeric edit must not silently submit zero.
  page.locator('.method-picker:visible .picker-grid button').filter(has_text=L('일표본 t 검정')).click()
  mean=page.get_by_role('spinbutton',name='기준 평균 (Hotelling은 모든 변수에 동일 적용)',exact=True)
  mean.fill('');expect(execute).to_be_disabled();expect(page.locator('.analysis-preflight')).to_contain_text(L('Complete numeric model settings before running the analysis.'))
  rejected=[]
  def reject_validation_once(route):
   if not rejected:rejected.append(True);route.fulfill(status=503,json={'detail':'Review fixture: validation unavailable'})
   else:route.continue_()
  page.route('**/api/datasets/*/analysis/validate',reject_validation_once)
  mean.fill('0');retry=page.locator('.analysis-preflight').get_by_role('button',name=L('다시 조회'),exact=True)
  expect(retry).to_be_visible(timeout=30000);expect(execute).to_be_disabled();retry.click();expect(execute).to_be_enabled(timeout=30000)
  page.unroute('**/api/datasets/*/analysis/validate',reject_validation_once)
  # Every analysis category remains discoverable and fits the workbench.
  categories=page.request.get(url+'/api/analysis-runs/catalog').json()['categories']
  for index,category in enumerate(categories):
   navigation_item(page,L(category['label'])).click();expect(page.locator('.method-picker:visible')).to_be_visible()
   expect(page.locator('.analysis-preflight')).not_to_contain_text(L('Checking analysis inputs…'),timeout=30000)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/f'{index+2:02}-{category["id"]}.png'))
  navigation_item(page,'회귀·분류').click()
  page.locator('.method-picker:visible .picker-grid button').filter(has_text='선형 회귀').click()
  target=page.get_by_role('combobox',name='목표 변수 (Y)',exact=True);select_value(target,'y')
  if selector.get_by_role('button',name='전체 해제',exact=True).is_enabled():selector.get_by_role('button',name='전체 해제',exact=True).click()
  for name in ['x','z']:selector.get_by_role('checkbox',name=name,exact=True).check()
  expect(execute).to_be_enabled(timeout=30000);held=[]
  page.route('**/api/datasets/*/analysis?background=true',lambda route:held.append(route))
  execute.evaluate('(node)=>{node.click();node.click()}');expect(target).to_be_disabled();assert len(held)==1
  history_rejected=[]
  def reject_history_once(route):
   if not history_rejected:history_rejected.append(True);route.fulfill(status=503,json={'detail':'Review fixture: history unavailable'})
   else:route.continue_()
  page.route('**/api/analysis-runs?*',reject_history_once)
  response=page.request.post(held[0].request.url,data=held[0].request.post_data_json);assert response.ok,response.text()
  held[0].fulfill(response=response);page.unroute('**/api/datasets/*/analysis?background=true')
  expect(page.locator('.scenario-panel')).to_be_visible(timeout=30000)
  page.locator('summary[title='+json.dumps(L('저장된 분석 실행'),ensure_ascii=False)+']').click()
  history_error=page.get_by_role('alert').filter(has_text='Review fixture: history unavailable')
  expect(history_error).to_be_visible(timeout=30000);expect(page.locator('.analysis-results .badge')).to_have_text('완료')
  history_error.get_by_role('button',name=L('다시 조회'),exact=True).click()
  expect(history_error).to_have_count(0,timeout=30000)
  page.unroute('**/api/analysis-runs?*',reject_history_once)
  page.locator('.scenario-panel h2').click()
  expect(page.locator('.scenario-status')).to_contain_text(L('Prediction is up to date.'),timeout=30000)
  page.locator('.scenario-panel').scroll_into_view_if_needed();page.screenshot(path=str(out/'10-simulation.png'))
  profile=page.request.get(url+'/api/me').json();profile['preferences']['theme']='dark';assert page.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  page.reload();navigation_item(page,'회귀·분류').click();expect(page.locator('.analysis-preflight')).not_to_contain_text(L('Checking analysis inputs…'),timeout=30000);page.screenshot(path=str(out/'11-dark.png'))
  page.set_viewport_size({'width':390,'height':844})
  # Reopening the selected method scrolls only the method list, not the whole page.
  page.reload();navigation_item(page,'회귀·분류').click()
  expect(page.locator('.method-picker:visible .picker-grid button[aria-pressed=true]')).to_be_visible()
  selected=page.locator('.method-picker:visible .picker-grid button[aria-pressed=true]')
  assert selected.evaluate('(node)=>{const item=node.getBoundingClientRect(),list=node.closest(".picker-options").getBoundingClientRect();return item.top>=list.top-1&&item.bottom<=list.bottom+1;}')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  page.screenshot(path=str(out/'12-mobile.png'))
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'numeric_group_code':True,'anova_measures':2,'restored_while_submitting':True,'blank_numeric_rejected':True,'preflight_retry':True,'history_error_does_not_replace_results':True,'double_submit_requests':1,'categories':len(categories),'page_errors':errors},indent=2)+'\n')
  browser.close();print('PASS: numeric group ANOVA, in-flight history restoration, blank numeric preflight, all categories, target lock and one submission')

if __name__=='__main__':
 harness.run_browser=run;harness.main()
