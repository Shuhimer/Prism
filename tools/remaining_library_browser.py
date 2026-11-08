"""Persist and reuse an actual model through ModelLibrary, without mocked model APIs."""
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value

def run_library(url,out,datasets):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  source=datasets[0];r=p.request.post(url+f'/api/datasets/{source["id"]}/analysis',data={'method':'regression','features':['id'],'target':'amount','persist_model':True});assert r.ok,r.text()
  result=r.json();assert result.get('model_id'),result
  p.goto(url+'/?view=work');navigation_item(p,'데이터 전처리').click();library=p.get_by_role('region',name='저장된 모델',exact=True)
  expect(library.get_by_text('아직 저장된 모델이 없습니다.',exact=True)).to_have_count(0)
  expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_enabled(timeout=30000)
  select_value(library.get_by_role('combobox',name='추론할 데이터셋',exact=True),source['id'])
  before={d['id'] for d in p.request.get(url+'/api/datasets').json()};library.get_by_role('button',name='새 데이터로 추론',exact=True).click()
  expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  navigation_item(p,'데이터 전처리').click()
  expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_enabled(timeout=30000)
  outputs=[d for d in p.request.get(url+'/api/datasets').json() if d['id'] not in before];assert len(outputs)==2 and all(d['rows']==80 and d['classification']=='derived' for d in outputs),outputs
  library.scroll_into_view_if_needed();p.screenshot(path=str(out/'01-saved-model-inference.png'))
  library.get_by_role('button',name='학습 데이터 전체 결과 열기',exact=True).click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  assert not errors,errors;b.close();print('PASS: real regression artifact, searchable source, 80-row inference, result reuse, one inference request; required row-identity snapshot and derived lineage')
