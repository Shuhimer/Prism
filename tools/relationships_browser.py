"""Disposable UI acceptance for ERD modeling and cross-dataset dashboard filters."""
from browser_navigation import navigation_item
import argparse,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/relationship-ui');args=parser.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1680,'height':1100});errors=[];page.on('pageerror',lambda error:errors.append(error.stack))
 profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False)
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 ids=[]
 csvs=[('고객','customer_id,region,segment\n'+''.join(f'{i+1},{["East","West","North"][i%3]},{["Enterprise","Consumer"][i%2]}\n' for i in range(120))),('주문','customer_id,product_id,month,amount\n'+''.join(f'{i%120+1},{i%12+1},2026-{i%12+1:02d}-01,{100+i%200}\n' for i in range(3000))),('상품','product_id,category\n'+''.join(f'{i+1},{["Platform","Analytics","Support"][i%3]}\n' for i in range(12)))]
 for name,content in csvs:
  response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':name+'.csv','mimeType':'text/csv','buffer':content.encode()}});assert response.ok,response.text();ids.append(response.json()['id'])
 graph=page.request.get(args.url+'/api/relationships').json()
 assert page.request.put(args.url+'/api/relationships',data={'revision':graph['revision'],'relationships':[],'positions':{}}).ok
 page.goto(args.url+'?view=work')
 navigation_item(page,'데이터 관계 모델').click()
 def choose(label,text):
  field=page.get_by_role('combobox',name=label,exact=True);field.fill(text);page.get_by_role('option',name=text+'.csv',exact=True).first.click()
 for name in ['고객','주문','상품']:
  choose('데이터셋 추가',name);page.get_by_role('button',name='추가',exact=True).click()
 expect(page.locator('.relation-node')).to_have_count(3)
 page.get_by_role('button',name='관계 추천',exact=True).click()
 expect(page.locator('.relation-suggestions .button')).to_have_count(2)
 # Accept each suggestion through the editable key-mapping form.
 for _ in range(2):
  page.locator('.relation-suggestions .button').first.click()
  expect(page.get_by_role('heading',name='연결 컬럼 매핑',exact=True)).to_be_visible()
  page.get_by_role('combobox',name='필터 전달 방향',exact=True).select_option('both')
  expect(page.get_by_role('button',name='적용',exact=True)).to_be_enabled()
  page.get_by_role('button',name='적용',exact=True).click()
 page.get_by_role('button',name='저장',exact=True).click()
 expect(page.get_by_text('관계를 저장했습니다. 대시보드에서 연동할 수 있습니다.',exact=True)).to_be_visible()
 graph=page.request.get(args.url+'/api/relationships').json();assert len(graph['relationships'])==2
 page.get_by_role('button',name='Fit View').click()
 page.wait_for_timeout(500)
 for theme in ['light','dark']:
  if theme=='dark':page.get_by_role('button',name='다크 테마',exact=True).click()
  expect(page.locator('html')).to_have_attribute('data-theme',theme)
  page.wait_for_timeout(300);page.screenshot(path=str(out/f'model-{theme}.png'))
 page.get_by_role('button',name='다크 테마',exact=True).click()
 # Keyboard access, type mismatch prevention and graph persistence.
 page.get_by_role('button',name='관계 추가',exact=True).click()
 expect(page.get_by_role('button',name='적용',exact=True)).to_be_disabled()
 page.get_by_role('button',name='취소',exact=True).click()
 page.reload();navigation_item(page,'데이터 관계 모델').click()
 expect(page.locator('.react-flow__edge')).to_have_count(2)
 c,o,p=ids
 definitions=[(c,'bar','region','customer_id','지역별 고객'),(o,'bar','product_id','amount','상품별 매출'),(p,'donut','category','product_id','상품 카테고리'),(o,'line','month','amount','월별 매출'),(o,'scatter','customer_id','amount','고객별 주문'),(c,'bar','segment','customer_id','고객 유형'),(o,'table','customer_id','amount','주문 상세')]
 widgets=[]
 for i,(dataset,kind,x,y,title) in enumerate(definitions):
  widgets.append({'id':f'rel-{i}','kind':'table' if kind=='table' else 'chart','datasetId':dataset,'config':{'kind':'bar' if kind=='table' else kind,'x':x,'y':y,'title':title,'aggregation':'count' if dataset in [c,p] else 'sum','time_unit':'month' if x=='month' else 'raw'},'tableColumns':['customer_id','product_id','month','amount'],'placed':True,'wide':False,'layout':{'x':i%3*440,'y':i//3*330,'w':425,'h':315,'z':i+1}})
 body={'name':'고객 · 주문 · 상품 연동','widgets':widgets}
 boards=page.request.get(args.url+'/api/dashboards').json();existing=next((b for b in boards if b['id']=='relationships-qa'),None)
 if existing:body['revision']=existing['revision']
 response=page.request.put(args.url+'/api/dashboards/relationships-qa',data=body);assert response.ok,response.text()
 page.goto(args.url+'?view=report&board=relationships-qa')
 expect(page.locator('.chart-canvas')).to_have_count(6,timeout=20000)
 source=page.locator('[data-widget-id="rel-0"]');source.hover();source.get_by_role('button',name='항목 선택',exact=True).click()
 select=source.get_by_role('combobox');expect(select).to_be_visible()
 with page.expect_response(lambda response:f'/datasets/{o}/chart' in response.url and response.request.method=='POST' and bool(response.request.post_data_json.get('related_filters'))) as changed:
  select.select_option(index=1)
 result=changed.value.json();assert result['source_rows']==1000,result
 expect(page.locator('.dashboard-links')).to_be_visible()
 expect(page.locator('.chart-canvas')).to_have_count(6,timeout=20000)
 page.wait_for_timeout(500);page.mouse.move(0,0);page.screenshot(path=str(out/'dashboard-linked.png'))
 page.get_by_role('button',name='전체 초기화',exact=True).click()
 expect(page.locator('.filter-chip')).to_have_count(0)
 assert 'filtering' not in (page.locator('.dashboard-links').get_attribute('class') or '').split()
 assert not errors,errors
 browser.close()
 print('PASS: three datasets, metadata recommendations, key review, bidirectional graph save/reload, graph validation, cross-dataset report filtering (3000 to 1000 orders), reset, light/dark captures')
