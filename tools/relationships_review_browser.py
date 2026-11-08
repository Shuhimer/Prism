"""Disposable ERD review, failures, wide schemas and cross-dataset dashboard queries."""
from pathlib import Path
import json,subprocess,sys
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
from browser_navigation import navigation_item
from browser_inputs import select_value
ROOT=Path(__file__).resolve().parents[1]
LABELS=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:LABELS.get(key,key)

def run(url,provider,out,rows):
 subprocess.run([sys.executable,str(ROOT/'tools/relationships_browser.py'),'--url',url,'--output',str(out/'linked')],check=True)
 subprocess.run([sys.executable,str(ROOT/'tools/relationship_handles_browser.py'),'--url',url],check=True)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  profile=page.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  assert page.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  ids=[]
  for title,total,wide in [('Wide source',40,True),('Wide target',80,True),('Retry source',40,False)]:
   names=['id']+[f'feature_{i:03}' for i in range(299)] if wide else ['id','label']
   csv=','.join(names)+'\n'+'\n'.join(','.join([str(i%40+1)]+([str(i%40+j+1) for j in range(299)] if wide else ['item-'+str(i%3)])) for i in range(total))
   response=page.request.post(url+'/api/datasets',multipart={'file':{'name':title+'.csv','mimeType':'text/csv','buffer':csv.encode()}});assert response.ok,response.text();ids.append(response.json()['id'])
  graph=page.request.get(url+'/api/relationships').json()
  response=page.request.put(url+'/api/relationships',data={'revision':graph['revision'],'relationships':[],'positions':{identifier:{'x':i*420,'y':0} for i,identifier in enumerate(ids)}});assert response.ok,response.text()
  a,b,c=ids;failed=[];a_requests=[]
  page.goto(url+'/?view=work',wait_until='networkidle')
  def fail_column_once(route):
   if not failed:failed.append(True);route.fulfill(status=503,json={'detail':'Review fixture: schema unavailable'})
   else:route.continue_()
  page.route('**/api/datasets/'+c+'/schema',fail_column_once)
  page.route('**/api/datasets/'+a+'/schema',lambda route:(a_requests.append(True),route.continue_()))
  navigation_item(page,'데이터 관계 모델').click()
  def card(identifier):return page.locator(f'.react-flow__node[data-id="{identifier}"]')
  expect(card(c).get_by_role('alert')).to_be_visible(timeout=30000)
  expect(card(a).locator('.relation-column-row')).to_have_count(12)
  expect(page.get_by_role('button',name='관계 추가',exact=True)).to_be_enabled()
  assert card(b).locator('.relation-column-row').count()<=12
  calls=len(a_requests);card(c).get_by_role('button',name=L('다시 조회'),exact=True).click()
  expect(card(c).locator('.relation-column-row')).to_have_count(2,timeout=30000);assert len(a_requests)==calls
  column_list=card(a).locator('.relation-columns');column_list.evaluate('(node)=>node.scrollTop=100000')
  expect(card(a).get_by_text('feature_298',exact=True)).to_be_visible()
  search=card(a).get_by_role('textbox');search.fill('feature_298');expect(card(a).locator('.relation-column-row')).to_have_count(1);search.fill('')
  page.get_by_role('button',name='관계 추천',exact=True).click();suggestions=page.locator('.relation-suggestions')
  expect(suggestions.locator('button.button')).to_have_count(10,timeout=30000)
  suggestions.get_by_role('searchbox').fill('feature_020');expect(suggestions.locator('button.button')).to_have_count(1)
  suggestions.get_by_role('searchbox').fill('');suggestions.get_by_role('button',name='다음',exact=True).click()
  expect(suggestions.locator('.relation-suggestion-pages')).to_contain_text('2 / 10')
  expect(suggestions.get_by_role('heading')).to_be_in_viewport(ratio=1)
  page.screenshot(path=str(out/'01-wide-recommendations.png'))
  page.get_by_role('button',name='관계 추가',exact=True).click()
  source_key=page.get_by_role('combobox',name='원본 컬럼 1',exact=True);target_key=page.get_by_role('combobox',name='대상 컬럼 1',exact=True)
  select_value(source_key,'id');select_value(target_key,'id')
  page.get_by_role('button',name='복합 키 추가',exact=True).click()
  select_value(page.get_by_role('combobox',name='원본 컬럼 2',exact=True),'id');select_value(page.get_by_role('combobox',name='대상 컬럼 2',exact=True),'id')
  apply=page.get_by_role('button',name='적용',exact=True);expect(apply).to_be_disabled()
  expect(page.locator('.relationship-inspector')).to_contain_text(L('Relationship keys must not repeat a column.'))
  expect(apply).to_be_in_viewport(ratio=1)
  expect(page.locator('.relation-mapping-actions [role=status]')).to_be_in_viewport(ratio=1)
  page.screenshot(path=str(out/'02-key-validation.png'))
  page.get_by_role('button',name='키 삭제 2',exact=True).click();expect(apply).to_be_enabled()
  select_value(page.get_by_role('combobox',name='필터 전달 방향',exact=True),'both')
  navigation_item(page,'데이터 관리').click();navigation_item(page,'데이터 관계 모델').click()
  expect(page.get_by_role('heading',name='연결 컬럼 매핑',exact=True)).to_be_visible();expect(source_key).to_have_value('id · BIGINT')
  apply.click();save=page.get_by_role('button',name='저장',exact=True)
  page.get_by_role('button',name='관계 추천',exact=True).click();expect(suggestions.locator('button.button')).to_have_count(2)
  expect(save).to_be_enabled()
  held=[];page.route('**/api/relationships',lambda route:held.append(route) if route.request.method=='PUT' else route.continue_())
  save.evaluate('(node)=>{node.click();node.click()}');expect(page.get_by_role('button',name='관계 추가',exact=True)).to_be_disabled();assert len(held)==1
  expect(page.get_by_role('button',name='관계 삭제',exact=True)).to_be_disabled()
  response=page.request.put(url+'/api/relationships',data=held[0].request.post_data_json);assert response.ok,response.text()
  held[0].fulfill(response=response);page.unroute('**/api/relationships')
  expect(page.get_by_text(L('Relationships saved. Dashboard linking is ready.'),exact=True)).to_be_visible()
  # A competing editor advances the revision. Local edits must remain until explicit discard.
  server=page.request.get(url+'/api/relationships').json();response=page.request.put(url+'/api/relationships',data=server);assert response.ok,response.text()
  page.locator('.relationship-row>.text-button').first.click();select_value(page.get_by_role('combobox',name='필터 전달 방향',exact=True),'forward');apply.click();save.click()
  expect(page.get_by_role('alert')).to_contain_text(L('Relationships changed. Reload before saving.'))
  assert page.locator('.relationship-error').bounding_box()['height']<100
  reload=page.get_by_role('button',name='다시 불러오기',exact=True);expect(reload).to_be_enabled();reload.click()
  confirmation=page.locator('.relation-confirm');expect(confirmation).to_be_visible();page.screenshot(path=str(out/'03-conflict-recovery.png'))
  confirmation.get_by_role('button',name=L('계속 편집'),exact=True).click();expect(save).to_be_enabled();reload.click()
  with page.expect_response(lambda response:response.url.endswith('/api/datasets/'+a+'/schema')) as refreshed:
   confirmation.get_by_role('button',name=L('Discard changes'),exact=True).click()
  assert refreshed.value.ok
  expect(card(a).locator('.relation-column-row')).to_have_count(12)
  expect(save).to_be_disabled();expect(page.locator('.relationship-row>.text-button').first).to_contain_text('↔')
  # Removed/re-added cards refetch themselves; already loaded neighbours are cached.
  page.get_by_role('button',name='관계 추천',exact=True).click();expect(suggestions.locator('button.button')).to_have_count(2)
  page.locator('.relationship-inspector summary').filter(has_text='데이터셋 관리').click();calls=len(a_requests)
  page.get_by_role('button',name='모델에서 제거 Retry source.csv',exact=True).click();expect(card(c)).to_have_count(0);expect(suggestions).to_have_count(0)
  select_value(page.get_by_role('combobox',name='데이터셋 추가',exact=True),c);page.get_by_role('button',name='추가',exact=True).click()
  expect(card(c).locator('.relation-column-row')).to_have_count(2,timeout=30000);assert len(a_requests)==calls
  save.click();expect(page.get_by_text(L('Relationships saved. Dashboard linking is ready.'),exact=True)).to_be_visible()
  page.locator('.relationship-row>.text-button').first.click();select_value(source_key,'feature_000')
  page.get_by_role('button',name='관계 추가',exact=True).click()
  expect(page.locator('.relation-confirm')).to_be_visible()
  page.locator('.relation-confirm').get_by_role('button',name=L('계속 편집'),exact=True).click()
  expect(source_key).to_have_value('feature_000 · BIGINT')
  page.get_by_role('button',name='취소',exact=True).click()
  page.locator('.relationship-row>.text-button').first.click()
  # Use the visible theme control so the current in-memory draft stays intact.
  page.get_by_role('button',name='다크 테마',exact=True).click();expect(page.locator('html')).to_have_attribute('data-theme','dark')
  page.wait_for_timeout(350) # Let the existing theme transitions finish before visual evidence.
  page.screenshot(path=str(out/'04-mapping-dark.png'))
  page.set_viewport_size({'width':390,'height':844});page.get_by_role('heading',name='연결 컬럼 매핑',exact=True).scroll_into_view_if_needed()
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.screenshot(path=str(out/'05-mobile-mapping.png'))
  # Clean cached models refresh on return, without dropping a dirty mapping.
  page.set_viewport_size({'width':1600,'height':1100});page.get_by_role('button',name='취소',exact=True).click()
  navigation_item(page,'데이터 관리').click()
  server=page.request.get(url+'/api/relationships').json();server['positions'].pop(c)
  response=page.request.put(url+'/api/relationships',data=server);assert response.ok,response.text()
  navigation_item(page,'데이터 관계 모델').click();expect(card(c)).to_have_count(0,timeout=30000)
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'columns_per_wide_dataset':300,'max_rendered_rows_per_card':12,'partial_schema_failure_recovered':True,'unchanged_profiles_cached':True,'duplicate_keys_blocked':True,'draft_retained_across_menu':True,'duplicate_save_requests':1,'revision_conflict_discard_confirmed':True,'removed_dataset_readded':True,'recommendations_respect_unsaved_edges':True,'clean_model_refreshed_on_return':True,'page_errors':errors},indent=2)+'\n')
  browser.close();print('PASS: ERD partial recovery, virtual columns, recommendations, key validation, menu draft, save lock and conflict reload')

if __name__=='__main__':harness.run_browser=run;harness.main()
