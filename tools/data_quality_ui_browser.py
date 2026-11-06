"""A06/A07 UI contract checks with deterministic schema/quality response fixtures."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/prism-data-quality-ui');args=parser.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1440,'height':1000},locale='ko-KR');errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 datasets=p.request.get(args.url.rstrip('/')+'/api/datasets').json();assert datasets
 d=datasets[0];identifier=d['id'];detail=p.request.get(args.url.rstrip('/')+'/api/datasets/'+identifier).json()
 change={'detected_at':'2026-11-06T00:00:00Z','policy':'strict','diff':{'added':[{'name':'new_metric','dtype':'Float64'}],'removed':[],'type_changed':[{'name':'revenue','before':'Int64','after':'String'}],'order_changed':False}}
 source={'id':identifier,'name':d['name'],'connection':'qa','table':'fixture','current_version_id':identifier,'status':'failed','source_as_of':None,'last_success_at':'2026-11-05T00:00:00Z','freshness':'stale','next_due_at':None,'refresh_interval_seconds':None,'last_error':'Schema changed','schema_change':change}
 d['managed_source']=source;detail['managed_source']=source
 detail['quality']={'scope':'full_output','status':'measured','output':{'rows':1200,'columns':[{'name':'revenue','dtype':'Float64'}]},'comparisons':[{'dataset_id':identifier,'row_delta':-20,'row_ratio':.98,'added_columns':['new_metric'],'removed_columns':[],'columns':[{'name':'revenue','before_type':'Int64','after_type':'Float64','missing_delta':-3}]}]}
 p.route('**/api/datasets',lambda r:r.fulfill(json=datasets));p.route('**/api/datasets/'+identifier,lambda r:r.fulfill(json=detail))
 p.route('**/api/managed-sources/'+identifier,lambda r:r.fulfill(json={**source,'versions':[],'history':[]}))
 calls=[]
 def impact(r):
  calls.append(True);r.fulfill(json={'source_id':identifier,'current_version_id':identifier,'schema_change':change,'impact':{'datasets':[{'id':'child','name':'파생 실적','direct':True,'behavior':'pinned_version_preserved'}],'dashboards':[{'id':'board','name':'경영 실적','widget_ids':['w1'],'widget_count':1,'behavior':'current_version_preserved'}]}})
 p.route('**/api/managed-sources/'+identifier+'/schema-change',impact)
 p.goto(args.url.rstrip('/')+'/?view=work&board=design-audit');navigation_item(p,'데이터 관리').click()
 p.locator(f'.management-asset[data-dataset-id="{identifier}"]').click()
 schema=p.locator('.management-schema-change');quality=p.locator('.management-quality');expect(schema).to_be_visible();expect(quality).to_be_visible();assert not calls
 schema.locator('summary').first.click();expect(schema).to_contain_text('파생 실적');expect(schema).to_contain_text('경영 실적');expect(schema).to_contain_text('Int64 → String')
 quality.locator('summary').first.click();expect(quality).to_contain_text('1,200');expect(quality).to_contain_text('품질의 합격·불합격 판정은 아닙니다.');quality.locator('details summary').first.click();expect(quality).to_contain_text('결측값 수 변화: -3')
 p.screenshot(path=str(out/'01-quality-and-schema.png'))
 p.set_viewport_size({'width':390,'height':1000});p.wait_for_timeout(200)
 assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
 p.screenshot(path=str(out/'02-quality-mobile.png'));assert not errors,errors
 print('PASS lazy schema impact, preserved-version guidance, full-output quality comparison and mobile width')
 b.close()
