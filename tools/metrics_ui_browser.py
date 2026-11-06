"""Exercise metric definition/version UI against a disposable app with API fixtures."""
import argparse,json,time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/prism-metric-ui');args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
labels=json.loads(Path('frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1440,'height':1100},locale='ko-KR');errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 fixture_name='Metric source '+str(time.time_ns())+'.csv'
 response=p.request.post(args.url.rstrip('/')+'/api/datasets',multipart={'file':{'name':fixture_name,'mimeType':'text/csv','buffer':('region,revenue,cost\n'+''.join(f'{"서울" if i%2 else "부산"},{i+100},{i+50}\n' for i in range(60))).encode()}});assert response.ok,response.text()
 dataset=response.json();datasets=p.request.get(args.url.rstrip('/')+'/api/datasets').json();versions={};requests=[];charts=[]
 def metrics(route):
  path=urlsplit(route.request.url).path;body=route.request.post_data_json if route.request.method=='POST' else None
  if body:
   requests.append(body);version=len(versions)+1;definition={k:v for k,v in body.items() if k!='expected_version'}
   versions[version]={**definition,'id':'metric-qa','version':version,'latest_version':version,'physical_version_id':dataset['id'],'columns':dataset['columns'],'rows':dataset['rows'],'can_edit':True,'created_by':'qa-user','created_at':'2026-11-06T00:00:00Z'}
   route.fulfill(json=versions[version]);return
  if path.endswith('/impact'):route.fulfill(json={'total':1,'assets':[{'board_id':'design-audit','name':'경영 보고서','widget_id':'chart-1','metric_version':1}]});return
  if '/versions/' in path:
   version=int(path.rsplit('/',1)[-1]);route.fulfill(status=200 if version in versions else 404,json={**versions[version],'latest_version':len(versions)} if version in versions else {'detail':'Pinned metric version unavailable.'});return
  route.fulfill(json={'metrics':[versions[max(versions)]] if versions else [],'has_more':False,'next_offset':None})
 p.route('**/api/metrics**',metrics)
 def chart(route):
  config=route.request.post_data_json;charts.append(config)
  route.fulfill(json={'kind':config.get('kind','bar'),'source_rows':dataset['rows'],'data':[{'label':'2026-01' if config.get('x')=='month' else '서울','value':125000},{'label':'2026-02' if config.get('x')=='month' else '부산','value':92000}]})
 p.route('**/api/datasets/*/chart',chart)
 p.goto(args.url.rstrip('/')+'/?view=work&board=design-audit');expect(p.locator('.hierarchical-navigation')).to_be_visible();navigation_item(p,'차트 빌더').click()
 panel=p.locator('.metric-picker');panel.locator('summary').first.click();panel.get_by_role('button',name=L('Save current measure as a metric'),exact=True).click()
 panel.get_by_label(L('Metric name'),exact=True).fill('보고용 매출');panel.locator('.metric-optional>summary').click();panel.get_by_label(L('Unit'),exact=True).fill('KRW');select_value(panel.get_by_label(L('Metric measure'),exact=True),'revenue')
 expect(panel.get_by_role('button',name=L('Save metric'),exact=True)).to_be_disabled();panel.get_by_role('checkbox',name=L('Fixed data version: scheduled refreshes will not change this metric until you create a new metric version.'),exact=True).check();panel.get_by_role('button',name=L('Save metric'),exact=True).click();expect(panel.get_by_role('status')).to_contain_text(L('Metric saved. Choose Use this version to apply it to this chart.'))
 assert not charts[-1].get('metric');assert requests[0]['physical_version_id']==dataset['id'];assert requests[0]['data_policy']=='snapshot'
 panel.get_by_role('button',name=L('Use this version'),exact=True).click();p.wait_for_function("()=>document.querySelector('.metric-picker>summary').textContent.includes('v1')");p.wait_for_timeout(400);assert charts[-1]['metric']=={'id':'metric-qa','version':1}
 expect(p.get_by_label(L('Y · measure / coordinate'),exact=True)).to_be_disabled();expect(p.get_by_label(L('집계 방식'),exact=True)).to_be_disabled()
 panel.get_by_role('button',name=L('Create next version'),exact=True).click();panel.get_by_label(L('Description'),exact=True).fill('수정된 정의');panel.get_by_role('checkbox',name=L('Fixed data version: scheduled refreshes will not change this metric until you create a new metric version.'),exact=True).check();panel.get_by_role('button',name=L('Save new version'),exact=True).click();expect(panel.get_by_role('status')).to_contain_text(L('Metric saved. Choose Use this version to apply it to this chart.'));assert requests[-1]['expected_version']==1;assert 'columns' not in requests[-1];assert charts[-1]['metric']['version']==1
 panel.get_by_role('button',name=L('Where used'),exact=True).click();expect(panel.locator('.metric-impact')).to_contain_text('경영 보고서');p.evaluate("window.scrollTo(0,0);document.querySelector('.workspace-body')?.scrollTo(0,0)");p.wait_for_timeout(150);p.screenshot(path=str(out/'01-metric-versions.png'))
 panel.get_by_role('button',name=L('Use this version'),exact=True).click();p.wait_for_timeout(400);assert charts[-1]['metric']['version']==2
 if len(datasets)>1:
  p.locator('.dataset-list .dataset-item').nth(1).click();expect(p.get_by_label(L('Y · measure / coordinate'),exact=True)).to_be_enabled();p.wait_for_timeout(400);assert 'metric' not in charts[-1]
  p.locator('.dataset-list .dataset-item').first.click();expect(p.get_by_label(L('Y · measure / coordinate'),exact=True)).to_be_enabled();panel.locator('summary').first.click();select_value(panel.get_by_label(L('Saved metric'),exact=True),'metric-qa');expect(panel.locator('.metric-definition')).to_be_visible();panel.get_by_role('button',name=L('Use this version'),exact=True).click();p.wait_for_timeout(400);assert charts[-1]['metric']['version']==2
 panel.get_by_label(L('Metric version'),exact=False).fill('999');expect(panel.get_by_role('alert')).to_contain_text('Pinned metric version unavailable.');assert charts[-1]['metric']['version']==2
 panel.get_by_label(L('Metric version'),exact=False).fill('2');expect(panel.locator('.metric-definition')).to_be_visible();p.set_viewport_size({'width':390,'height':1000});panel.scroll_into_view_if_needed();p.wait_for_timeout(150);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+2');p.screenshot(path=str(out/'02-metric-mobile.png'))
 panel.get_by_role('button',name=L('Detach metric'),exact=True).click();p.wait_for_timeout(400);assert 'metric' not in charts[-1]
 p.set_viewport_size({'width':1440,'height':1100})
 p.route('**/api/assets/dataset/*/deletion-preview?*',lambda r:r.fulfill(json={'token':'metric-consent-token','metrics':[{'id':'metric-qa','name':'보고용 매출','version':1}],'models':[],'boards':[],'history_count':0,'downstream':[],'upstream':[],'blocked':False,'blocking_reasons':[],'permission_blocked':False}))
 navigation_item(p,'데이터 관리').click();p.locator(f'.management-asset[data-dataset-id="{dataset["id"]}"]').click();p.get_by_role('button',name=L('Delete source'),exact=True).click()
 dialog=p.locator('.dataset-delete-dialog');expect(dialog).to_contain_text(L('Affected saved metrics'));remove=dialog.get_by_role('button',name=L('휴지통으로 이동'),exact=True);expect(remove).to_be_disabled();dialog.get_by_role('checkbox').check();expect(remove).to_be_enabled();p.screenshot(path=str(out/'03-metric-deletion-warning.png'))
 assert not errors,errors
 print('PASS metric save, explicit version application, immutable controls, revision CAS payload, impact, unavailable-version no fallback and narrow layout')
 b.close()
