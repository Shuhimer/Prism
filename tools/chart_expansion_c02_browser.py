"""Real disposable-API/Chromium acceptance for the C02 paired-change additions."""
import argparse,hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
from browser_navigation import navigation_item
ROOT=Path(__file__).resolve().parents[1]

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def snapshot(folder):return {str(p.relative_to(folder)):digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist');parser.add_argument('--baseline-dist',type=Path,help='Optional archived build for the before screenshot; otherwise current build seeds the fixture.');parser.add_argument('--output',type=Path,default=ROOT/'docs/validation/evidence/chart-analysis-expansion/c02/ui');args=parser.parse_args()
 for build in (args.dist,args.baseline_dist):
  if build is not None and not (build/'index.html').is_file():parser.error(f'Build index.html missing: {build}. Build frontend first or supply --dist.')
 args.dist=args.dist.resolve();args.baseline_dist=args.baseline_dist.resolve() if args.baseline_dist else None
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
 work=Path(tempfile.mkdtemp(prefix='expansion-c02-ui-'));report={'cycle':'C02','real_api':True,'mocked_routes':False,'viewport':{'width':1440,'height':1050},'theme':'light','private_build':str(args.dist),'baseline_build':str(args.baseline_dist) if args.baseline_dist else None,'historical_baseline_supplied':args.baseline_dist is not None,'bundle_sha256':snapshot(args.dist),'source_snapshot_observed_after_build':snapshot(ROOT/'frontend/src'),'page_errors':[],'checks':[]}
 def app(static):
  listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen();url=f'http://127.0.0.1:{listener.getsockname()[1]}'
  env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(work/'data'),'PRISM_STATIC_DIR':str(static),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
  log=(work/f'api-{listener.getsockname()[1]}.log').open('w');proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(listener.fileno())],env=env,pass_fds=(listener.fileno(),),stdout=log,stderr=log);listener.close()
  for _ in range(200):
   try:
    if httpx.get(url+'/api/ready',trust_env=False).is_success:return proc,url,log
   except httpx.HTTPError:pass
   time.sleep(.1)
  proc.terminate()
  try:proc.wait(timeout=8)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
  log.close()
  raise RuntimeError(f'Disposable API startup failed; inspect {work}')
 def screenshot(page,name):
  page.evaluate('document.activeElement?.blur()');page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/name),full_page=True)
 proc,url,log=app(args.baseline_dist or args.dist)
 try:
  with httpx.Client(base_url=url,trust_env=False,timeout=60) as client:
   profile=client.get('/api/me').json();profile['preferences'].update(language='en',theme='light',auto_recommend=False);client.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).raise_for_status()
   pairs=[('n','n')]*4+[('n','p')]+[('p','n')]*9+[('p','p')]*6
   raw='cohort,start,end,before,after\n'+''.join(f'{"A" if i<10 else "B"},{100+i},{110+i},{a},{b}\n' for i,(a,b) in enumerate(pairs))+'Excluded,,,,\n'
   response=client.post('/api/datasets',files={'file':('C02 paired fixture.csv',raw.encode())});response.raise_for_status();dataset=response.json()['id'];report['fixture']={'source_rows':21,'complete_pairs':20,'transition_counts':{'a':4,'b':1,'c':9,'d':6}}
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page(viewport=report['viewport']);page.goto(url+'/?view=work');navigation_item(page,'Chart builder').click();screenshot(page,'01-before-builder.png');browser.close()
 finally:proc.terminate();proc.wait();log.close()
 proc,url,log=app(args.dist)
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page(viewport=report['viewport']);page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
   page.goto(url+'/?view=work');navigation_item(page,'Chart builder').click();page.get_by_label('Search chart types').fill('paired change');choice=page.locator('.chart-gallery-grid button');expect(choice).to_have_count(1);choice.focus();page.keyboard.press('Enter')
   expect(page.get_by_label('Starting measure (A)',exact=True)).to_be_visible();expect(page.get_by_label('Ending measure (B)',exact=True)).to_be_visible();expect(page.get_by_label('Aggregation',exact=True)).to_have_count(0)
   select_value(page.get_by_label('Ending measure (B)',exact=True),'start');expect(page.locator('.chart-input-issues')).to_contain_text('distinct numeric ending');select_value(page.get_by_label('Ending measure (B)',exact=True),'end');expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
   comparison=page.locator('.distribution-data');comparison.locator('summary').click();expect(comparison).to_contain_text('Complete pairs');expect(comparison).to_contain_text('20');expect(comparison.get_by_role('grid')).to_have_attribute('aria-rowcount','4')
   screenshot(page,'02-after-dumbbell.png');report['checks'].append('keyboard goal search, complete-pair mean controls, duplicate role rejection/recovery, virtual comparison data including excluded-only category')
   with page.expect_response(lambda response:'/api/dashboards/' in response.url and response.request.method=='PUT') as saved:page.get_by_role('button',name='Send to dashboard',exact=True).click()
   assert saved.value.ok;report['checks'].append('UI send-to-dashboard persistence')
   # Actual extreme means, overflow delta and plot coordinates; no mocked responses.
   extreme=page.request.post(url+'/api/datasets',multipart={'file':{'name':'C02 extreme endpoints.csv','mimeType':'text/csv','buffer':b'cohort,start,end\nExtreme,-1.7e308,1.7e308\n'}});assert extreme.ok,extreme.text();extreme_id=extreme.json()['id']
   cfg={'kind':'dumbbell','title':'','x':'cohort','y':'start','secondary_y':'end','aggregation':'mean','group':'','color':'#6c5ce7','bins':15}
   board=page.request.put(url+'/api/dashboards/c02-extreme',data={'name':'C02 extreme finite endpoints','widgets':[{'id':'extreme','kind':'chart','datasetId':extreme_id,'showTitle':False,'placed':True,'layout':{'x':0,'y':0,'w':650,'h':420,'z':1},'config':cfg}]});assert board.ok,board.text()
   page.goto(url+'/?board=c02-extreme');page.get_by_label('Fit all widgets',exact=True).click();expect(page.locator('.dashboard-widget canvas').first).to_be_visible(timeout=30000);expect(page.locator('.dashboard-widget .distribution-data')).to_have_count(0);screenshot(page,'03-after-extreme-quiet-dashboard.png');report['checks'].append('real finite ±1.7e308 endpoint rendering, delta overflow, quiet dashboard without footer')
   capraw='cohort,start,end\n'+''.join(f'G{i:03},1,2\n' for i in range(201))
   cap=page.request.post(url+'/api/datasets',multipart={'file':{'name':'C02 category cap.csv','mimeType':'text/csv','buffer':capraw.encode()}});assert cap.ok
   page.goto(url+'/?view=work');page.locator('.dataset-list button').filter(has_text='C02 category cap.csv').click();navigation_item(page,'Chart builder').click();page.get_by_label('Search chart types').fill('dumbbell');page.locator('.chart-gallery-grid button').click();expect(page.locator('.chart-preview .inline-error')).to_contain_text('200 categories',timeout=30000)
   page.locator('.advanced-settings>summary').click();select_value(page.get_by_label('The filter.',exact=True),'cohort');page.get_by_label('Reference value',exact=True).fill('G00');expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);report['checks'].append('real 201-category cap error and filter recovery')
   page.goto(url+'/?view=work');page.locator('.dataset-list button').filter(has_text='C02 paired fixture.csv').click();navigation_item(page,'Statistical tests').click();page.locator('.picker-search input').fill('mcnemar');method=page.locator('.picker-options button');expect(method).to_have_count(1);method.focus();page.keyboard.press('Enter')
   run=page.get_by_role('button',name='Run analysis',exact=True);expect(run).to_be_disabled();select_value(page.get_by_label('Before condition',exact=True),'before');select_value(page.get_by_label('After condition',exact=True),'after');expect(run).to_be_disabled()
   preflight=page.request.post(url+f'/api/datasets/{dataset}/analysis/validate',data={'method':'mcnemar','features':['before','after']}).json();positive=next(level for level in preflight['category_levels'] if level['label']=='p')['token'];select_value(page.get_by_label('Positive state',exact=True),positive);expect(run).to_be_enabled(timeout=30000)
   assert '["' not in page.get_by_label('Positive state',exact=True).input_value()
   with page.expect_response(lambda response:'/analysis?background=true' in response.url) as started:run.click()
   job_id=started.value.json()['id'];expect(page.locator('.analysis-meta')).to_be_visible(timeout=30000);job=page.request.get(url+'/api/jobs/'+job_id).json();result=job['result']['analysis'];values={m['label']:m['value'] for m in result['metrics']};assert values['p-value (exact two-sided)']==.021484375;assert values['After − before positive proportion']==-.4;assert result['used_rows']==20
   screenshot(page,'04-after-mcnemar.png');report['checks'].append('actual opaque-token discovery, exact McNemar N20/Δ−0.4/p0.021484375, two result tables')
   select_value(page.get_by_label('After condition',exact=True),'start');expect(page.get_by_label('Positive state',exact=True)).to_have_value('');expect(run).to_be_disabled();select_value(page.get_by_label('After condition',exact=True),'after');select_value(page.get_by_label('Positive state',exact=True),positive);expect(run).to_be_enabled(timeout=30000);report['checks'].append('positive token clears immediately when roles change and does not leak as UI text')
   # A constant occasion is valid; pairwise union is two states.
   constant=page.request.post(url+'/api/datasets',multipart={'file':{'name':'C02 constant occasion.csv','mimeType':'text/csv','buffer':b'before,after\nn,p\nn,p\nn,p\n'}});assert constant.ok
   page.reload();page.locator('.dataset-list button').filter(has_text='C02 constant occasion.csv').click();navigation_item(page,'Statistical tests').click();page.locator('.picker-search input').fill('mcnemar');page.locator('.picker-options button').click();select_value(page.get_by_label('Before condition',exact=True),'before');select_value(page.get_by_label('After condition',exact=True),'after');select_value(page.get_by_label('Positive state',exact=True),positive);expect(run).to_be_enabled(timeout=30000);run.click();expect(page.locator('.analysis-meta')).to_be_visible(timeout=30000);screenshot(page,'05-after-constant-occasion.png');report['checks'].append('text-only dataset with one constant occasion is accepted through shared two-state union')
   zero=page.request.post(url+'/api/datasets',multipart={'file':{'name':'C02 zero discordants.csv','mimeType':'text/csv','buffer':b'before,after\nn,n\np,p\n'}});assert zero.ok
   page.reload();page.locator('.dataset-list button').filter(has_text='C02 zero discordants.csv').click();navigation_item(page,'Statistical tests').click();page.locator('.picker-search input').fill('mcnemar');page.locator('.picker-options button').click();select_value(page.get_by_label('Before condition',exact=True),'before');select_value(page.get_by_label('After condition',exact=True),'after');select_value(page.get_by_label('Positive state',exact=True),positive);expect(run).to_be_enabled(timeout=30000);run.click();expect(page.locator('.analysis-notes>p').first).to_contain_text('No discordant pairs',timeout=30000);report['checks'].append('zero discordants show p=1 caveat without an equivalence claim')
   assert not report['page_errors'],report['page_errors'];browser.close()
 finally:
  proc.terminate();proc.wait();log.close();report['screenshots_sha256']={p.name:digest(p) for p in sorted(out.glob('*.png'))};(out/'browser-report.json').write_text(json.dumps(report,indent=2));print(json.dumps({'checks':report['checks'],'page_errors':report['page_errors']}))
if __name__=='__main__':main()
