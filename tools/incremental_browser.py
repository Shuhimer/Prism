"""Actual React component test against deterministic mocked APIs. Requires Vite."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/prism-incremental-ui');args=parser.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True);requests=[]
source={'id':'source','name':'Append-only facts','connection':'pilot','table':'main.facts','current_version_id':'v1',
        'status':'succeeded','source_as_of':None,'freshness':'unknown','last_success_at':'2026-11-06T00:00:00Z',
        'next_due_at':None,'refresh_interval_seconds':None,'last_error':None,'history':[], 'versions':[],
        'incremental':{'mode':'append_only','key':'id','watermark':'watermark','overlap':2,'full_refresh_every':24,'append_only_confirmed':True},
        'incremental_state':{'cursor':{'watermark':'20','key':'2'},'refreshes_since_full':0,'last_full_reconcile_at':'2026-11-06T00:00:00Z'}}
def handle(route):
    path=route.request.url.split('/api')[-1];body=route.request.post_data_json if route.request.post_data else None;requests.append((path,body))
    if path=='/connectors/query/test':value={'columns':['id','watermark','label'],'schema':[{'name':'id','dtype':'int64'},{'name':'watermark','dtype':'int64'},{'name':'label','dtype':'string'}],'rows':[{'id':1,'watermark':10,'label':'A'}],'truncated':False,'parameters':{},'executed_at':'2026-11-06','timezone':'UTC'}
    elif path=='/managed-sources':value=source
    elif path.endswith('/refresh'):route.fulfill(status=202,json={'id':'job','status':'queued','result':None});return
    elif path=='/jobs/job':value={'id':'job','status':'succeeded','result':{'dataset_id':'source'}}
    elif path=='/datasets/source':value={'id':'source','name':'Append-only facts','rows':2,'columns':[],'managed_source':source}
    elif path=='/managed-sources/source':value=source
    else:value={}
    route.fulfill(json=value)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1200,'height':1100});errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)));page.route('**/api/**',handle)
    page.goto(args.url+'/tests/browser/incremental.html')
    page.get_by_role('button',name='Test SQL',exact=True).click()
    page.get_by_text('Incremental refresh (pilot)',exact=True).click()
    page.get_by_role('checkbox',name='Extract appended rows with an integer cursor').check()
    register=page.get_by_role('button',name='Review registration',exact=True);expect(register).to_be_disabled()
    for label,column in [('Unique append-only key','id'),('Integer watermark','watermark')]:
        field=page.get_by_label(label,exact=True);field.fill(column);page.get_by_role('option',name=column,exact=True).click()
    page.get_by_label('Overlap (watermark units)',exact=True).fill('2')
    page.get_by_role('checkbox',name='I confirm existing rows are immutable and keys are unique.').check()
    expect(register).to_be_enabled();page.screenshot(path=str(out/'incremental-registration.png'));page.locator('.sql-dataset').screenshot(path=str(out/'incremental-form.png'))
    register.click();page.get_by_role('dialog',name='Review registration',exact=True).get_by_role('button',name='Confirm and register',exact=True).click();page.locator('.managed-source').wait_for()
    registered=next(body for path,body in requests if path=='/managed-sources')
    assert registered['incremental']['key']=='id' and registered['incremental']['overlap']==2
    page.locator('.managed-source summary').click()
    page.get_by_role('button',name='Run full reconciliation',exact=True).click();page.wait_for_timeout(300);page.locator('.managed-source').screenshot(path=str(out/'incremental-refresh.png'))
    assert any(path.endswith('/refresh') and body.get('full_reconcile') is True for path,body in requests if body)
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=str(out/'incremental-mobile.png'));assert not errors,errors;browser.close()
print('PASS: SQL preview, searchable integer candidates, confirmation, registration, full reconciliation, mobile; mocked API / real React components')
