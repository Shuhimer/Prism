"""Full-domain preparation/modeling/relationship audit on a private static build.

Each invocation uses a fresh loopback API and synthetic data. Round-specific
probes supplement, rather than replace, each domain's complete acceptance flow.
"""
import argparse,json,os,sys
from pathlib import Path
import agent_questions_browser as harness
parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--domain',choices=['07','08','09','10'],required=True);parser.add_argument('--round',type=int,required=True);parser.add_argument('--dist',type=Path,default=Path('/tmp/audit36-preparation-dist'));parser.add_argument('--expect-refresh-warning',action='store_true');parser.add_argument('--probe-only',action='store_true');parser.add_argument('--expect-precision-guard',action='store_true');parser.add_argument('--expect-progressive-schema',action='store_true');options,remaining=parser.parse_known_args();sys.argv=[sys.argv[0],*remaining]
os.environ['PRISM_REVIEW_STATIC_DIR']=str(options.dist.resolve())

def extra_gui(url,out):
 from playwright.sync_api import sync_playwright,expect
 from browser_navigation import navigation_item
 from browser_inputs import open_node_properties, select_value
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top');assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  source=p.request.post(url+'/api/datasets',multipart={'file':{'name':f'Round {options.round} recovery.csv','mimeType':'text/csv','buffer':b'x,y\n1,2\n2,3\n3,4\n'}}).json()
  p.goto(url+'/?view=work');navigation_item(p,'데이터 전처리').click();select_value(p.get_by_role('combobox',name='전처리 원본 데이터셋',exact=True),source['id']);p.locator('.preparation-palette').get_by_role('button',name='계산 컬럼',exact=True).click()
  d=p.get_by_role('dialog',name='노드 설정',exact=True);d.get_by_role('textbox',name='결과 컬럼 이름 ',exact=True).fill('total');d.get_by_role('textbox',name='계산 수식 · 직접 편집 가능',exact=True).fill('col("x")+col("y")');open_node_properties(d);d.get_by_role('textbox',name='출력 데이터셋 이름 (비우면 중간 노드)',exact=True).fill('Recovery output');d.get_by_role('button',name='설정 적용',exact=True).click()
  p.route('**/api/datasets',lambda route:route.fulfill(status=503,json={'detail':'Expected list refresh failure'}) if route.request.method=='GET' else route.continue_())
  p.get_by_role('button',name='선택 출력 생성',exact=True).click();expect(p.locator('.dag-created')).to_contain_text('Recovery output',timeout=30000);expect(p.get_by_role('button',name='선택 출력 생성',exact=True)).to_be_enabled(timeout=30000)
  status=p.locator('.preparation>p[role=status]').inner_text();alert=p.locator('.preparation>.error-banner').inner_text();p.screenshot(path=str(out/'11-refresh-after-success.png'))
  (out/'refresh-after-success.json').write_text(json.dumps({'status':status,'alert':alert,'created_visible':True},ensure_ascii=False,indent=2)+'\n')
  if options.expect_refresh_warning:
   assert '출력 1개 생성' in status,status
   assert '데이터셋이 생성되었습니다.' in alert,alert
  if options.expect_refresh_warning:
   p.unroute('**/api/datasets');p.get_by_role('button',name='목록 새로고침',exact=True).click();expect(p.locator('.preparation>.error-banner')).to_have_count(0);expect(p.locator('.dataset-list')).to_contain_text('Recovery output');expect(p.locator('.dag-created')).to_have_count(1);p.screenshot(path=str(out/'11b-list-recovery.png'))
  if options.round>=3:
   submissions=[];p.on('request',lambda r:submissions.append(r.url) if r.method=='POST' and '/prepare?' in r.url else None)
   p.get_by_role('button',name='선택 출력 생성',exact=True).evaluate('(button)=>{button.click();button.click()}')
   expect(p.locator('.dag-created')).to_have_count(2,timeout=30000);expect(p.get_by_role('button',name='선택 출력 생성',exact=True)).to_be_enabled(timeout=30000)
   assert len(submissions)==1,submissions;p.screenshot(path=str(out/'12-duplicate-output-guard.png'))
   (out/'duplicate-output.json').write_text(json.dumps({'submitted':len(submissions),'successful_output_cards':2},indent=2)+'\n')
  if options.round>=4:
   p.unroute('**/api/datasets');p.get_by_role('button',name='AI 전처리 추천',exact=True).scroll_into_view_if_needed()
   p.locator('.preparation-palette').get_by_role('button',name='데이터셋 소스',exact=True).click();expect(d).to_be_visible()
   # The source read fails once; failure keeps this draft editable and cancel restores the graph.
   p.route('**/api/datasets/'+source['id'],lambda route:route.fulfill(status=503,json={'detail':'Expected source schema failure'}))
   select_value(d.get_by_role('combobox',name='추가 소스 데이터셋',exact=True),source['id'])
   expect(d.get_by_role('alert')).to_contain_text('Expected source schema failure');expect(d.get_by_role('button',name='취소',exact=True)).to_be_enabled()
   if options.round>=5:d.press('Escape')
   else:d.get_by_role('button',name='취소',exact=True).click()
   expect(p.locator('.dag-created')).to_have_count(2);p.screenshot(path=str(out/'13-source-failure-rollback.png'))
  if options.round>=5:
   search=p.locator('.preparation-palette input[type=search]');search.fill('no-such-node-round-five');expect(p.locator('.preparation-palette [role=status]')).to_be_visible();search.fill('')
   replacement=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Replacement source.csv','mimeType':'text/csv','buffer':b'other\n1\n2\n'}}).json()
   p.evaluate("()=>new Promise((resolve,reject)=>window.dispatchEvent(new CustomEvent('prism-agent-service-changes',{detail:{operations:[],resolve,reject}})))")
   select_value(p.get_by_role('combobox',name='전처리 원본 데이터셋',exact=True),replacement['id']);expect(p.locator('.dag-created')).to_have_count(0);expect(p.get_by_role('button',name='선택 출력 생성',exact=True)).to_be_disabled();p.screenshot(path=str(out/'14-source-change-invalidates-results.png'))
  assert not errors,errors;b.close()


def extra_modeling(url,out):
 import io
 from decimal import Decimal
 import pyarrow as pa
 import pyarrow.parquet as pq
 from playwright.sync_api import sync_playwright,expect
 from browser_navigation import navigation_item
 from browser_inputs import select_value
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  arrays=(pa.array([Decimal('0.10000000000000000001')],type=pa.decimal128(38,20)),pa.array([0.1],type=pa.float64())) if options.round==3 else (pa.array([Decimal('0.10')],type=pa.decimal128(10,2)),pa.array([Decimal('0.1000')],type=pa.decimal128(12,4))) if options.round>=4 else (pa.array([9007199254740993],type=pa.int64()),pa.array([9007199254740992.0],type=pa.float64()))
  ids=[]
  for name,array in zip(['Precision left','Precision right'],arrays):
   raw=io.BytesIO();pq.write_table(pa.table({'key':array,'note':[name]}),raw);r=p.request.post(url+'/api/datasets',multipart={'file':{'name':name+'.parquet','mimeType':'application/octet-stream','buffer':raw.getvalue()}});assert r.ok,r.text();ids.append(r.json()['id'])
  p.goto(url+'/?view=work');navigation_item(p,'데이터 전처리').click();p.get_by_role('button',name='결합 (Join)',exact=True).click();select_value(p.get_by_role('combobox',name='왼쪽 데이터셋',exact=True),ids[0]);select_value(p.get_by_role('combobox',name='오른쪽 데이터셋',exact=True),ids[1]);select_value(p.get_by_role('combobox',name='왼쪽 키 1',exact=True),'key');select_value(p.get_by_role('combobox',name='오른쪽 키 1',exact=True),'key')
  create=p.get_by_role('button',name='가상 Join 생성',exact=True)
  if options.expect_precision_guard:
   expect(create).to_be_disabled();expect(p.locator('.modeler-settings [role=status]')).to_be_visible();assert ' · ' in p.get_by_role('combobox',name='왼쪽 키 1',exact=True).input_value()
  else:expect(create).to_be_enabled()
  p.screenshot(path=str(out/'03-lossy-key-preflight.png'))
  response=p.request.post(url+'/api/datasets/join',data={'name':'Precision rejection','left_id':ids[0],'right_id':ids[1],'keys':[{'left':'key','right':'key'}],'how':'inner'})
  assert response.status==422,response.text()
  (out/'precision-result.json').write_text(json.dumps({'types':[str(array.type) for array in arrays],'ui_guard':options.expect_precision_guard,'server_status':response.status},indent=2)+'\n')
  select_value(p.get_by_role('combobox',name='오른쪽 데이터셋',exact=True),ids[0]);select_value(p.get_by_role('combobox',name='오른쪽 키 1',exact=True),'key');expect(create).to_be_enabled()
  if options.round>=3:
   p.set_viewport_size({'width':390,'height':900});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/'04-modeling-mobile.png'))
  assert not errors,errors;b.close()

def extra_relationships(url,out):
 from playwright.sync_api import sync_playwright,expect
 from browser_navigation import navigation_item
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1500,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  ids=[]
  for i in range(3):
   response=page.request.post(url+'/api/datasets',multipart={'file':{'name':f'Progressive source {i}.csv','mimeType':'text/csv','buffer':b'id,label\n1,A\n2,B\n'}});assert response.ok;ids.append(response.json()['id'])
  graph=page.request.get(url+'/api/relationships').json();response=page.request.put(url+'/api/relationships',data={'revision':graph['revision'],'relationships':[],'positions':{identifier:{'x':i*420,'y':0} for i,identifier in enumerate(ids)}});assert response.ok
  held=[];page.route('**/api/datasets/'+ids[2]+'/schema',lambda route:held.append(route));loaded=[]
  page.on('response',lambda response:loaded.append(response.url) if response.url.endswith('/schema') and response.ok else None)
  page.goto(url+'/?view=work',wait_until='domcontentloaded');navigation_item(page,'데이터 관계 모델').click()
  page.wait_for_function('()=>document.querySelectorAll(".relation-node").length===3')
  for identifier in ids[:2]:
   for _ in range(100):
    if any(identifier+'/schema' in target for target in loaded):break
    page.wait_for_timeout(50)
   else:raise AssertionError('Successful schema did not arrive')
  assert len(held)==1
  def card(identifier):return page.locator(f'.react-flow__node[data-id="{identifier}"]')
  add=page.get_by_role('button',name='관계 추가',exact=True)
  if options.expect_progressive_schema:
   for identifier in ids[:2]:expect(card(identifier).locator('.relation-column-row')).to_have_count(2)
   expect(add).to_be_enabled()
  else:
   for identifier in ids[:2]:expect(card(identifier).locator('.relation-column-row')).to_have_count(0)
   expect(add).to_be_disabled()
  page.screenshot(path=str(out/'06-progressive-schema.png'))
  (out/'progressive-schema.json').write_text(json.dumps({'held_sources':1,'ready_sources':sum(card(identifier).locator('.relation-column-row').count()==2 for identifier in ids[:2]),'add_enabled':add.is_enabled()},indent=2)+'\n')
  if options.round==2:
   held[0].fulfill(status=503,json={'detail':'Expected delayed schema failure'});expect(card(ids[2]).get_by_role('alert')).to_be_visible();page.unroute('**/api/datasets/'+ids[2]+'/schema');card(ids[2]).get_by_role('button').click()
  else:
   response=page.request.get(url+'/api/datasets/'+ids[2]+'/schema');held[0].fulfill(response=response)
  expect(card(ids[2]).locator('.relation-column-row')).to_have_count(2)
  expect(add).to_be_enabled();add.click();expect(page.get_by_role('heading',name='연결 컬럼 매핑',exact=True)).to_be_visible();page.get_by_role('button',name='취소',exact=True).click()
  if options.round>=3:
   search=card(ids[0]).get_by_role('textbox');search.fill('absent');expect(card(ids[0]).locator('.relation-column-row')).to_have_count(0);search.fill('');expect(card(ids[0]).locator('.relation-column-row')).to_have_count(2)
  if options.round>=4:
   page.set_viewport_size({'width':390,'height':900});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');page.screenshot(path=str(out/'07-progressive-mobile.png'))
  assert not errors,errors;browser.close()

def seed(url):
 import httpx
 datasets=[]
 with httpx.Client(base_url=url,trust_env=False,timeout=60) as api:
  me=api.get('/api/me').json();me['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top');api.patch('/api/me',json={k:me[k] for k in ['display_name','preferences','revision']}).raise_for_status()
  for name,raw in [('Orders','id,region,amount\n'+''.join(f'{i},{["East","West"][i%2]},{i*3}\n' for i in range(1,81))),('Customers','id,segment\n'+''.join(f'{i},Group {i%3}\n' for i in range(1,81))),('Long metrics','region,metric,value\nEast,sales,100\nEast,cost,40\nWest,sales,200\nWest,cost,90\n')]:
   r=api.post('/api/datasets',files={'file':(name+'.csv',raw.encode())});r.raise_for_status();datasets.append(r.json())
 return datasets

def run(url,provider,out,rows):
 if options.domain in ['07','08']:
  import preparation_review_browser as review
  review.USE_PYTHON=options.domain=='08';review.EXTENDED=True;review.PYTHON_FLAVOR='pandas' if options.round==2 else 'eager' if options.round>=3 else 'lazy'
  if not options.probe_only:review.run(url,provider,out,rows)
  if options.domain=='07':extra_gui(url,out)
 elif options.domain=='09':
  from remaining_modeling_browser import run_modeling
  run_modeling(url,out,seed(url));extra_modeling(url,out)
 else:
  import relationships_review_browser as review
  review.run(url,provider,out,rows);extra_relationships(url,out)
 (out/'round.json').write_text(json.dumps({'domain':options.domain,'round':options.round,'private_dist':str(options.dist),'real_loopback_api':True,'full_acceptance':not options.probe_only,'python_isolation':options.domain=='08'},indent=2)+'\n')

if __name__=='__main__':
 if not (options.dist/'index.html').exists():parser.error('Build private UI before invoking audit')
 if options.domain=='08':os.environ.update(PRISM_PYTHON_PREP_BACKEND='docker',PRISM_PYTHON_PREP_IMAGE='prism-python-preparation:dev')
 harness.run_browser=run;harness.main()
