"""Actual virtual Join/Pivot and DAG Concat acceptance, with pre-submit validation."""
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value

def run_modeling(url,out,datasets):
 orders,customers,long=datasets
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  page.goto(url+'/?view=work',wait_until='networkidle');navigation_item(page,'데이터 전처리').click();page.get_by_role('button',name='결합 (Join)',exact=True).click()
  select_value(page.get_by_role('combobox',name='왼쪽 데이터셋',exact=True),orders['id']);select_value(page.get_by_role('combobox',name='오른쪽 데이터셋',exact=True),customers['id'])
  select_value(page.get_by_role('combobox',name='왼쪽 키 1',exact=True),'id');select_value(page.get_by_role('combobox',name='오른쪽 키 1',exact=True),'id')
  execute=page.get_by_role('button',name='가상 Join 생성',exact=True);expect(execute).to_be_enabled()
  page.get_by_role('button',name='키 추가',exact=True).click();select_value(page.get_by_role('combobox',name='왼쪽 키 2',exact=True),'id');select_value(page.get_by_role('combobox',name='오른쪽 키 2',exact=True),'id');expect(execute).to_be_disabled()
  page.get_by_role('button',name='연결 키 2 삭제',exact=True).click();execute.click();expect(page.locator('.modeler-preview h2')).to_contain_text('새 데이터 모델',timeout=30000)
  result=next(item for item in page.request.get(url+'/api/datasets').json() if item.get('kind')=='join');assert result['rows']==80
  assert len(result['lineage']['parents'])==2
  expect(page.locator('.modeler-preview table')).to_have_attribute('aria-busy','false');page.evaluate('scrollTo(0,0)');page.screenshot(path=str(out/'01-join-result.png'))
  select_value(page.get_by_role('combobox',name='Join 방식',exact=True),'inner');expect(page.locator('.modeler-preview .badge')).to_have_count(0)
  page.get_by_role('button',name='가상 피벗',exact=True).click();select_value(page.get_by_role('combobox',name='원본 데이터셋 (long / unpivot)',exact=True),long['id'])
  select_value(page.get_by_role('combobox',name='피벗 열 (측정 항목 이름)',exact=True),'metric');select_value(page.get_by_role('combobox',name='집계할 값 열',exact=True),'value')
  selector=page.locator('.feature-selector');clear=selector.get_by_role('button',name='전체 해제',exact=True)
  if clear.is_enabled():clear.click()
  selector.get_by_role('checkbox',name='region',exact=True).check()
  page.get_by_role('button',name='필터 추가',exact=True).click();select_value(page.get_by_role('combobox',name='필터 1 열',exact=True),'value');select_value(page.get_by_role('combobox',name='필터 1 조건',exact=True),'range')
  page.get_by_role('spinbutton',name='최솟값 (포함)',exact=True).fill('100');page.get_by_role('spinbutton',name='최댓값 (포함)',exact=True).fill('10');expect(page.get_by_role('button',name='가상 피벗 생성',exact=True)).to_be_disabled()
  page.get_by_role('button',name='필터 삭제',exact=True).click();page.get_by_role('button',name='가상 피벗 생성',exact=True).click();expect(page.locator('.modeler-preview .badge')).to_be_visible(timeout=30000)
  pivot=next(item for item in page.request.get(url+'/api/datasets').json() if item.get('kind')=='pivot');data=page.request.post(url+'/api/datasets/'+pivot['id']+'/query',data={}).json();assert data['total_rows']==2
  assert sorted(row['sales'] for row in data['rows'])==[100,200];expect(page.locator('.modeler-preview table')).to_have_attribute('aria-busy','false');page.evaluate('scrollTo(0,0)');page.screenshot(path=str(out/'02-pivot-result.png'))
  # Concatenation is the workflow node; preserve both source versions in lineage.
  spec={'name':'Concat review','mode':'dag','expected_version':orders['id'],'graph':[{'id':'right','mode':'source','dataset_id':orders['id'],'source_version':orders['id']},{'id':'combined','mode':'concat','right_parent':'right'}],'target':'combined'}
  response=page.request.post(url+'/api/datasets/'+orders['id']+'/prepare',data=spec);assert response.ok,response.text();job=response.json()
  for _ in range(300):
   if job['status'] in ['succeeded','failed']:break
   page.wait_for_timeout(100);job=page.request.get(url+'/api/jobs/'+job['id']).json()
  assert job['status']=='succeeded',job
  identifier=job['result'].get('dataset_id') or job['result'].get('id');assert page.request.get(url+'/api/datasets/'+identifier).json()['rows']==160
  assert not errors,errors
  browser.close();print('PASS: real Join/Pivot/Concat, 80/2/160 rows, lineage, duplicate/range preflight and stale result removal')
