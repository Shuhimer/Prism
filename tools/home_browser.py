"""Real home -> workspace -> read-only report flow across isolated local catalogs."""
import argparse,json,os,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
 context=browser.new_context(viewport={'width':1600,'height':1050},locale='ko-KR')
 context.add_init_script("localStorage.setItem('prism.language',JSON.stringify({user:'ko',workspace:{language:'system',revision:0}}));")
 page=context.new_page();errors=[];writes=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(args.url);expect(page.get_by_role('heading',name='홈',exact=True)).to_be_visible()
 expect(page.locator('.sidebar')).to_have_count(0)
 page.get_by_role('button',name='새 워크스페이스',exact=True).click()
 page.get_by_label('워크스페이스 이름',exact=True).fill('영업 분석')
 with page.expect_response(lambda r:r.url.endswith('/api/workspaces') and r.request.method=='POST') as response:
  page.get_by_role('button',name='워크스페이스 만들기',exact=True).click()
 space=response.value.json()['id'];suffix='?__workspace='+space
 selected_workspace=page.get_by_role('button',name='영업 분석',exact=True);expect(selected_workspace).to_have_attribute('aria-pressed','true')
 second=page.request.post(args.url+'/api/workspaces',data={'name':'연구 프로젝트'}).json()['id']
 for scope in ('', suffix, '?__workspace='+second):
  profile=page.request.get(args.url+'/api/me'+scope).json()
  profile['preferences']['language']='ko'
  response=page.request.patch(args.url+'/api/me'+scope,data={key:profile[key] for key in ('display_name','preferences','revision')})
  assert response.ok,response.text()
 csv='month,region,revenue,cost,orders\n'+''.join(f'2026-{i%12+1:02d}-01,{["서울","부산","도쿄","베를린"][i%4]},{300+i%700},{120+i%350},{5+i%40}\n' for i in range(2400))
 response=page.request.post(args.url+'/api/datasets'+suffix,multipart={'file':{'name':'영업 실적.csv','mimeType':'text/csv','buffer':csv.encode()}});assert response.ok,response.text();dataset=response.json()['id']
 widgets=[]
 for i,(kind,x,y,title) in enumerate([('line','month','revenue','월별 매출 추이'),('bar','region','revenue','지역별 매출'),('donut','region','orders','지역별 주문 비중'),('area','month','cost','월별 비용'),('scatter','cost','revenue','비용과 매출'),('horizontal','region','orders','지역별 주문 수'),('bar','region','cost','지역별 비용'),('line','month','orders','월별 주문 추이'),('table','region','revenue','실적 상세')]):
  widgets.append({'id':f'w{i}','kind':'table' if kind=='table' else 'chart','datasetId':dataset,'config':{'kind':'bar' if kind=='table' else kind,'x':x,'y':y,'title':title,'aggregation':'sum','time_unit':'month' if x=='month' else 'raw'},'tableColumns':['month','region','revenue','cost','orders'],'placed':True,'wide':False,'layout':{'x':i%3*404,'y':i//3*350,'w':390,'h':335,'z':i+1}})
 for i in range(4):
  response=page.request.put(args.url+f'/api/dashboards/report-{i}'+suffix,data={'name':['2026 영업 실적','지역별 성과','비용 분석','주문 현황'][i],'widgets':widgets});assert response.ok,response.text()
 page.reload()
 search_spaces=page.get_by_role('searchbox', name='워크스페이스 검색')
 search_spaces.fill('  영업  ')
 expect(page.locator('.home-workspace-select')).to_have_count(1)
 search_spaces.press('ArrowDown');expect(selected_workspace).to_be_focused()
 page.keyboard.press('Enter');expect(page.locator('.home-board')).to_have_count(4)
 search_spaces.fill('일치하지 않는 이름');expect(page.locator('.home-picker [role=status]')).to_be_visible()
 expect(page.locator('.home-board')).to_have_count(4)
 page.locator('.home-picker .home-empty button').click();expect(search_spaces).to_be_focused()
 expect(page.locator('.home-workspace-select[tabindex="0"]')).to_have_count(1)
 search_spaces.press('ArrowDown');page.keyboard.press('End');expect(page.locator('.home-workspace-select').last).to_be_focused()
 expect(selected_workspace).to_have_attribute('aria-pressed','true')
 for width in [2880,1600,780,390]:
  page.set_viewport_size({'width':width,'height':1050});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  if width>=1600:
   assert abs(page.locator('.home-content').bounding_box()['width']-width)<=1
   first_card,second_card=[page.locator('.home-board').nth(i).bounding_box() for i in (0,1)]
   assert abs(first_card['y']-second_card['y'])<=1 and first_card['x']!=second_card['x'],(width,first_card,second_card)
  if width==1600:
   for theme in ['light','dark']:
    page.evaluate('(v)=>document.documentElement.dataset.theme=v',theme);page.wait_for_timeout(300);page.screenshot(path=f'/tmp/prism-home-{theme}.png')
 page.set_viewport_size({'width':1600,'height':1050})
 page.get_by_label('대시보드 검색',exact=True).fill('비용');expect(page.locator('.home-board')).to_have_count(1);page.get_by_label('대시보드 검색',exact=True).fill('')
 page.on('request',lambda r:writes.append(r.url) if r.method in ['PUT','DELETE','PATCH'] else None)
 page.locator('.home-board').filter(has_text='2026 영업 실적').click();expect(page.locator('.canvas-item')).to_have_count(9)
 expect(page.locator('.sidebar')).to_have_count(0);expect(page.locator('.dashboard-toolbar-compact')).to_have_count(0)
 expect(page.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000)
 page.wait_for_function("document.querySelectorAll('.chart-canvas canvas').length>=8")
 for theme in ['light','dark']:
  page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);page.wait_for_timeout(500);page.screenshot(path=f'/tmp/prism-home-report-{theme}.png')
 table=page.get_by_role('region',name='실적 상세',exact=True)
 cell=table.locator('td.selectable-cell').filter(has_text='서울').first
 expect(cell).to_be_visible(timeout=30000);cell.click();expect(page.locator('.dashboard-links')).to_be_visible()
 assert not writes,writes
 page.keyboard.press('Escape');expect(page.get_by_role('heading',name='홈',exact=True)).to_be_visible()
 expect(selected_workspace).to_have_attribute('aria-pressed','true')
 page.locator('.home-workspace-select').filter(has_text='연구 프로젝트').click();expect(page.locator('.home-board')).to_have_count(0)
 selected_workspace.click()
 page.get_by_role('link',name='작업 공간 열기',exact=True).click()
 assert page.request.get(args.url+'/api/me'+suffix).json()['workspace_name']=='영업 분석'
 expect(page.locator('.dataset-list')).to_contain_text('영업 실적.csv',timeout=15000)
 # A second tab has an independent request scope.
 other=context.new_page();other.goto(args.url+'/?view=work&workspace='+second)
 assert other.request.get(args.url+'/api/me?__workspace='+second).json()['workspace_name']=='연구 프로젝트'
 expect(other.locator('.dataset-list')).not_to_contain_text('영업 실적.csv')
 expect(page.locator('.dataset-list')).to_contain_text('영업 실적.csv')
 assert page.request.get(args.url+'/api/datasets/'+dataset+'?__workspace='+second).status==404
 expect(page.get_by_role('link',name='홈 · 공간 전환',exact=True)).to_be_visible()
 # No unresolved render errors; isolated editor autosaves may run in their own scope.
 assert not errors,errors
 browser.close()
 print('PASS: home first; workspace creation, selection, search, tab isolation, populated read-only report, linked filters, Escape home and responsive widths')
