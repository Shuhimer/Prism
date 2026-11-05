"""Large-schema selection and workbench scrolling, using deterministic metadata (no model calls)."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
 page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 me=page.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,navigation_position='top',theme='light')
 assert page.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
 columns=[{'name':f'measure_{n:03}','numeric':True,'dtype':'DOUBLE','missing':0,'unique':100} for n in range(310)]
 columns[0].update(unique=1);columns[1].update(missing=100,unique=0)
 columns[-1]['name']='constructor'
 dataset={'id':'ux-columns','name':'Column selection QA','rows':100,'column_count':310,'created_at':'2026-11-05T00:00:00Z','columns':columns,'summary':[],'preview':[]}
 page.route('**/api/datasets',lambda r:r.fulfill(json=[dataset]))
 page.route('**/api/datasets/ux-columns',lambda r:r.fulfill(json=dataset))
 requests=[]
 def validate(r):
  requests.append(r.request.post_data_json)
  r.fulfill(json={'valid':bool(requests[-1]['features']),'errors':[],'warnings':[],'valid_rows':100})
 page.route('**/api/datasets/ux-columns/analysis/validate',validate)
 recommendation={'selected':[f'measure_{n:03}' for n in range(2,32)],'candidates':[{'column':c['name'],'dtype':c['dtype'],'eligible':c['missing']<100,'score':90,'count':100-c['missing'],'joint_count':100-c['missing'],'unique_count':c['unique'],'std':1,'coverage':1,'reasons':[]} for c in columns],'rows':100,'minimum_features':1,'maximum_features':30,'warnings':[],'basis':'UI test fixture'}
 page.route('**/api/datasets/ux-columns/analysis/candidates',lambda r:r.fulfill(status=202,json={'id':'candidates','kind':'analysis_candidates','status':'succeeded','result':{'value':recommendation}}))
 page.route('**/api/analysis-runs?*',lambda r:r.fulfill(json=[]))
 page.route('**/api/agent/status',lambda r:r.fulfill(json={'enabled':False,'model':None}))
 page.goto(args.url+'/?view=work');navigation_item(page,'기술통계·분포').click()
 selector=page.locator('.feature-selector');expect(selector.locator('.feature-list input')).to_have_count(8)
 selector.get_by_role('button',name='전체 해제',exact=True).click()
 selector.get_by_role('button',name='전체 선택',exact=True).click()
 expect(selector.locator('.feature-toolbar')).to_contain_text('310 / 310')
 expect(selector.locator('.feature-chips button')).to_have_count(4)
 search=selector.get_by_role('searchbox');search.fill('measure_02')
 selector.get_by_role('button',name='검색 결과 제외',exact=True).click()
 expect(selector.locator('.feature-toolbar')).to_contain_text('300 / 310')
 selector.get_by_role('button',name='검색 결과 선택',exact=True).click()
 expect(selector.locator('.feature-toolbar')).to_contain_text('310 / 310')
 search.fill('');selector.locator('.feature-recommendation>summary').click()
 selector.locator('.feature-list').focus();page.keyboard.type('constructor');expect(search).to_have_value('constructor')
 expect(selector.locator('.feature-list input')).to_have_count(1);search.fill('')
 selector.get_by_role('button',name='유효 후보 선택',exact=True).click()
 expect(selector.locator('.feature-list input').nth(0)).not_to_be_checked()
 expect(selector.locator('.feature-list input').nth(1)).not_to_be_checked()
 expect(selector.locator('.feature-list input').nth(2)).to_be_checked()
 selector.get_by_role('button',name='다음 컬럼',exact=True).click()
 expect(selector.locator('.feature-list')).to_contain_text('measure_008')
 search.fill('nothing-matches');expect(selector).to_contain_text('조건에 맞는 컬럼이 없습니다.')
 search.fill('');selector.locator('.feature-recommendation>summary').click()
 selector.locator('.feature-list').focus();page.keyboard.type('constructor');expect(search).to_have_value('constructor')
 expect(selector.locator('.feature-list input')).to_have_count(1);search.fill('')
 page.locator('.top-actions').get_by_role('button',name='AI 에이전트',exact=True).click()
 for width in [1440,1920,780,390]:
  page.set_viewport_size({'width':width,'height':1000})
  assert page.locator('.config-panel').evaluate('(e)=>getComputedStyle(e).overflowY')=='visible'
  assert selector.locator('.feature-list').evaluate('(e)=>e.scrollHeight<=e.clientHeight+1')
  assert selector.locator('.feature-chips').evaluate('(e)=>e.scrollHeight<=e.clientHeight+1')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  page.get_by_role('button',name='분석 실행',exact=True).scroll_into_view_if_needed()
 page.set_viewport_size({'width':1440,'height':1200});page.locator('.workspace-body').evaluate('(e)=>e.scrollTop=0');page.evaluate('window.scrollTo(0,0)')
 assert page.locator('.workspace-body').evaluate('(e)=>getComputedStyle(e).overflowY')=='auto'
 assert page.evaluate('document.documentElement.scrollHeight<=innerHeight+1')
 Path('docs/images/guide').mkdir(parents=True,exist_ok=True)
 page.screenshot(path='docs/images/guide/64-analysis-column-selection-light.png',full_page=True)
 page.evaluate("document.documentElement.dataset.theme='dark'")
 page.wait_for_timeout(400) # Let the theme color transition finish before capture.
 page.screenshot(path='docs/images/guide/65-analysis-column-selection-dark.png',full_page=True)
 # Closing AI retains a single workbench scroll for settings on a wide screen.
 page.get_by_role('button',name='에이전트 닫기',exact=True).click()
 assert page.locator('.config-panel').evaluate('(e)=>getComputedStyle(e).overflowY')=='visible'
 assert not errors,errors
 browser.close();print('PASS: 310 columns, bulk/search add/remove, cap, compact summary, metadata candidates, paging, no nested scrolling at four widths, light/dark captures')
