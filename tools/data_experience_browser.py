"""Disposable management, immutable correction lineage, preparation and distribution acceptance."""
import argparse,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/data-experience');args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1680,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def snap(name,targets=()):
  for index,locator in enumerate(targets,1):
   box=locator.bounding_box();assert box
   page.evaluate("""({box,index})=>{const n=document.createElement('div');n.className='capture-callout';n.textContent=index;Object.assign(n.style,{position:'fixed',left:Math.max(2,box.x-10)+'px',top:Math.max(2,box.y-10)+'px',width:'28px',height:'28px',borderRadius:'50%',background:'#075fb8',color:'white',border:'2px solid white',font:'bold 16px/24px sans-serif',textAlign:'center',zIndex:9999,pointerEvents:'none'});document.body.appendChild(n)}""",{'box':box,'index':index})
  page.screenshot(path=str(out/name));page.evaluate("document.querySelectorAll('.capture-callout').forEach(n=>n.remove())")
 def saveprefs(**values):
  p=page.request.get(args.url+'/api/me').json();p['preferences'].update(values)
  r=page.request.patch(args.url+'/api/me',data={k:p[k] for k in ['display_name','preferences','revision']});assert r.ok,r.text()
 saveprefs(language='ko',theme='light',default_page='management',navigation_position='left',show_library=True)
 content='month,region,category,revenue,margin,orders\n'+''.join(f'2026-{i%12+1:02d}-01,{["서울","부산","대전","인천"][i%4]},{["플랫폼","분석","지원"][i%3]},{10000+i%750*10},{5+i%40},{1+i%20}\n' for i in range(4800))
 response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'사업부 판매 현황.csv','mimeType':'text/csv','buffer':content.encode()}});assert response.ok,response.text();source=response.json()['id']
 response=page.request.post(args.url+f'/api/datasets/{source}/prepare?background=true',data={'name':'사업부 판매 현황 · 자료형 정리','mode':'gui','expected_version':source,'steps':[{'kind':'cast','column':'orders','dtype':'float'}]});assert response.ok,response.text();job=response.json()
 for _ in range(300):
  job=page.request.get(args.url+'/api/jobs/'+job['id']).json()
  if job['status'] in ['succeeded','failed','cancelled']:break
  page.wait_for_timeout(100)
 assert job['status']=='succeeded',job;derived=job['result']['dataset_id']
 items=page.request.get(args.url+'/api/datasets').json();child=next(d for d in items if d['id']==derived);assert child['classification']=='derived';assert child['lineage']['parents'][0]['id']==source
 page.goto(args.url+'?view=work')
 expect(page.locator('.data-management')).to_be_visible()
 page.locator(f'.management-asset[data-dataset-id="{derived}"]').click()
 detail=page.locator('.management-detail');expect(detail.get_by_text('생성 데이터',exact=True)).to_be_visible();expect(detail.get_by_role('button',name='원천 삭제',exact=True)).to_have_count(0)
 expect(detail.get_by_role('button',name='사업부 판매 현황.csv',exact=True)).to_be_visible()
 page.screenshot(path=str(out/'management-derived.png'))
 detail.get_by_role('button',name='사업부 판매 현황.csv',exact=True).click();expect(detail.get_by_role('button',name='자료형 보정',exact=True)).to_be_visible()
 page.get_by_role('button',name='자료형 보정',exact=True).click();expect(page.get_by_role('button',name='자동 자료형 보정',exact=True)).to_be_visible();expect(page.get_by_role('button',name='자료형 직접 변경',exact=True)).to_be_visible()
 snap('management-source.png',[page.get_by_role('button',name='데이터 업로드',exact=True),page.locator('.management-catalog'),page.locator('.management-detail')])
 page.get_by_role('button',name='자료형 직접 변경',exact=True).click();dialog=page.get_by_role('dialog',name='자료형 직접 변경',exact=True)
 dialog.get_by_role('combobox',name='컬럼',exact=True).fill('orders');page.get_by_role('option',name='orders · BIGINT',exact=True).click()
 dialog.get_by_role('combobox',name='변환 자료형',exact=True).select_option('float');dialog.get_by_role('button',name='자료형 변경 미리보기',exact=True).click()
 expect(dialog.get_by_role('grid',name='자료형 변경 결과',exact=True)).to_be_visible(timeout=30000);snap('management-types.png');dialog.get_by_role('button',name='닫기',exact=True).click()
 page.get_by_role('button',name='보정 도구 닫기',exact=True).click()
 page.get_by_role('button',name='가져오기 / 연결',exact=True).click()
 expect(page.get_by_role('button',name='서버 파일 가져오기',exact=True).first).to_be_visible();expect(page.get_by_role('button',name='결합 (Join)',exact=True)).to_have_count(0)
 page.get_by_role('button',name='데이터 연결',exact=True).click();expect(page.get_by_text('등록된 데이터 연결이 없습니다',exact=True)).to_be_visible();expect(page.get_by_role('button',name='연결 데이터 가져오기',exact=True)).to_be_disabled()
 navigation_item(page,'데이터 전처리').click();expect(page.get_by_role('button',name='결합 (Join)',exact=True)).to_be_visible();expect(page.get_by_role('button',name='데이터 연결',exact=True)).to_have_count(0)
 navigation_item(page,'데이터 탐색').click();page.get_by_role('button',name='분포',exact=True).click()
 expect(page.locator('.explorer-histogram')).to_be_visible();expect(page.locator('.explorer-coverage')).to_contain_text('1,000');expect(page.locator('.explorer-coverage')).to_contain_text('4,800')
 page.screenshot(path=str(out/'distribution-numeric.png'))
 selector=page.get_by_role('combobox',name='분포 컬럼',exact=True);selector.fill('region');page.get_by_role('option',name='region · VARCHAR',exact=True).click()
 expect(page.locator('.explorer-categories')).to_contain_text('서울');expect(page.locator('.explorer-categories')).to_contain_text('25%')
 page.get_by_text('분포 값',exact=True).click();expect(page.locator('.explorer-values').get_by_role('grid')).to_be_visible()
 page.screenshot(path=str(out/'distribution-categorical.png'))
 page.get_by_role('button',name='다크 테마',exact=True).click();expect(page.locator('html')).to_have_attribute('data-theme','dark');page.screenshot(path=str(out/'distribution-dark.png'))
 page.route('**/api/connectors',lambda route:route.fulfill(json=[{'name':'sales-db','kind':'mysql','tables':['analytics.orders']}]))
 page.reload();page.get_by_role('button',name='가져오기 / 연결',exact=True).click();page.get_by_role('button',name='데이터 연결',exact=True).click()
 expect(page.get_by_role('combobox',name='연결 유형',exact=True)).to_have_value('mysql')
 page.get_by_role('combobox',name='등록된 연결',exact=True).fill('sales-db');page.get_by_role('option',name='sales-db',exact=True).click()
 page.route(f'**/api/datasets/{source}',lambda route:route.fulfill(status=404,json={'detail':'Dataset contents unavailable'}))
 page.locator(f'.management-asset[data-dataset-id="{derived}"]').click();page.locator(f'.management-asset[data-dataset-id="{source}"]').click()
 expect(page.locator('.management-detail').get_by_role('heading',name='사업부 판매 현황.csv',exact=True)).to_be_visible()
 expect(page.locator('.management-detail').get_by_role('button',name='원천 삭제',exact=True)).to_be_visible()
 expect(page.locator('.management-detail').get_by_role('button',name='자료형 보정',exact=True)).to_be_disabled()
 assert not errors,errors
 browser.close();print('PASS: source/derived catalog, source-only actions, immediate lineage, correction entry, separated connectors/preparation, numeric/categorical bounded distributions, values table, dark theme')
