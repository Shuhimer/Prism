"""Real metric creation/version/pinning/impact and mutation-race audit cases."""
import json,time,os
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
from browser_navigation import navigation_item
from audit36_visual_fixture import ROOT
L=lambda key:json.loads((ROOT/'frontend/src/locales/ko.json').read_text()).get(key,key)

def run(url,out,round_number=1,probe=False):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=browser.new_page(viewport={'width':1600,'height':1050});errors=[];posts=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:posts.append(r.url) if r.method=='POST' and '/api/metrics' in r.url else None)
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',theme='light',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  raw='id,region,revenue,cost\n'+''.join(f'{i},{["A","B"][i%2]},{i+10},{i%4}\n' for i in range(1,50+round_number))
  other=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Metric alternate.csv','mimeType':'text/csv','buffer':raw.replace(',A,',',Z,').encode()}});assert other.ok,other.text();alternate=other.json()['id']
  upload=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Metric audit.csv','mimeType':'text/csv','buffer':raw.encode()}});assert upload.ok,upload.text();source=upload.json()['id']
  p.goto(url+'/?view=work');navigation_item(p,'차트 빌더').click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);picker=p.locator('.metric-picker');picker.locator('summary').first.click();picker.get_by_role('button',name=L('Save current measure as a metric'),exact=True).click()
  picker.get_by_label(L('Metric name'),exact=True).fill('Round metric');select_value(picker.get_by_role('combobox',name=L('Metric measure'),exact=True),'revenue');picker.locator('.metric-snapshot-consent input').check()
  # Two DOM form submissions in the same task must produce one durable metric.
  picker.locator('form').evaluate('(form)=>{form.requestSubmit();form.requestSubmit();}')
  expect(picker.locator('.metric-definition')).to_be_visible(timeout=30000);p.wait_for_timeout(300)
  catalog=p.request.get(url+'/api/metrics?dataset_id='+source).json()['metrics'];(out/'duplicate-save.json').write_text(json.dumps({'requests':len(posts),'created':len(catalog)}));picker.scroll_into_view_if_needed();p.screenshot(path=str(out/'metric-save.png'))
  if probe:browser.close();return
  assert len(posts)==1 and len(catalog)==1,(posts,catalog)
  metric=catalog[0];picker.get_by_role('button',name=L('Use this version'),exact=True).click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  select_value(p.get_by_role('combobox',name=L('Category'),exact=True),'region');expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  reference={'id':metric['id'],'version':1};widget={'id':'metric-chart','kind':'chart','datasetId':source,'config':{'kind':'bar','title':'Pinned report','x':'region','y':'cost','aggregation':'max','metric':reference}}
  r=p.request.put(url+'/api/dashboards/metric-report',data={'name':'Metric report','widgets':[widget]});assert r.ok,r.text()
  picker.get_by_role('button',name=L('Where used'),exact=True).click();expect(picker.locator('.metric-impact')).to_contain_text('Metric report',timeout=30000)
  definition={k:v for k,v in metric.items() if k in ['data_policy','name','description','unit','dataset_id','physical_version_id','calculation','denominator','denominator_aggregation','measure','aggregation','filters','filter_column','filter_op','filter_value','grain_columns','relationship_ids']}
  next_value={**definition,'expected_version':1,'aggregation':'mean'};r=p.request.post(url+f'/api/metrics/{metric["id"]}/versions',data=next_value);assert r.ok,r.text();assert r.json()['version']==2
  assert p.request.post(url+f'/api/metrics/{metric["id"]}/versions',data=next_value).status==409
  old=p.request.get(url+f'/api/metrics/{metric["id"]}/versions/1').json();assert old['aggregation']=='sum' and old['latest_version']==2
  chart=p.request.post(url+'/api/datasets/'+source+'/chart',data=widget['config']);assert chart.ok,chart.text();assert sum(row['value'] for row in chart.json()['data'])==sum(i+10 for i in range(1,50+round_number))
  invalid={**definition,'name':'Invalid measure','measure':'region','aggregation':'sum'};assert p.request.post(url+'/api/metrics',data=invalid).status==422
  # Pending save must lock grain keys as well as plain fields, preserve prior snapshot.
  picker.get_by_role('button',name=L('Save current measure as a metric'),exact=True).click();picker.get_by_label(L('Metric name'),exact=True).fill('Locked metric');picker.locator('.metric-optional summary').first.click();expect(picker.get_by_role('group',name=L('Metric base filters')).get_by_role('combobox',name=L('Filter column'))).to_be_visible();picker.locator('.metric-snapshot-consent input').check()
  held=[]
  def hold(route):held.append(route)
  p.route('**/api/metrics',hold);picker.get_by_role('button',name=L('Save metric'),exact=True).click();p.wait_for_timeout(200);assert held
  expect(picker.locator('.feature-selector input[type=checkbox]').first).to_be_disabled();held.pop().continue_();p.unroute('**/api/metrics',hold);expect(picker.locator('.metric-editor')).to_have_count(0,timeout=30000)
  if round_number>=5:
   picker.get_by_role('button',name=L('Save current measure as a metric'),exact=True).click();picker.get_by_label(L('Metric name'),exact=True).fill('Background original metric');picker.locator('.metric-snapshot-consent input').check();held=[];p.route('**/api/metrics',hold);picker.get_by_role('button',name=L('Save metric'),exact=True).click();p.wait_for_timeout(200);assert held
   p.locator('.dataset-list button').filter(has_text='Metric alternate.csv').click();expect(p.locator('.source-pill')).to_contain_text('Metric alternate.csv',timeout=30000);
   with p.expect_response(lambda response:response.request.method=='POST' and response.url.endswith('/api/metrics')):held.pop().continue_()
   p.unroute('**/api/metrics',hold);expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);picker.locator('summary').first.click();expect(picker.locator('.metric-definition')).to_have_count(0);expect(picker.get_by_role('button',name=L('Save current measure as a metric'),exact=True)).to_be_enabled()
  if round_number>=3:
   ratio={**definition,'name':'Ratio','calculation':'ratio','denominator':'cost','denominator_aggregation':'sum'};r=p.request.post(url+'/api/metrics',data=ratio);assert r.ok,r.text();v=r.json()
   result=p.request.post(url+'/api/datasets/'+source+'/chart',data={'kind':'bar','x':'region','metric':{'id':v['id'],'version':1}});assert result.ok,result.text()
   assert len(result.json()['data'])==2
  if round_number>=3:
   p.goto(url+'/?board=metric-report');expect(p.locator('.dashboard-widget[data-widget-id=metric-chart] canvas').first).to_be_visible(timeout=30000);card=p.locator('.dashboard-widget[data-widget-id=metric-chart]');card.hover()
   card.locator('.metric-information-trigger').click()
   info=p.get_by_role('dialog',name=L('Metric provenance'));expect(info.get_by_role('heading',name=L('Calculation basis'))).to_be_visible()
   expect(info.locator('.metric-calculation-scope code')).to_have_text('SUM(revenue)')
   expect(info.locator('.metric-calculation-scope p')).to_contain_text(L('Adds measure values within each group.'))
   info.press('Escape');expect(info).not_to_be_visible()
   def unavailable(route):route.fulfill(status=503,json={'detail':'Temporary metric definition failure'})
   p.route('**/api/metrics/*/versions/*',unavailable);card.get_by_role('button',name='차트 편집',exact=True).click();dialog=p.get_by_role('dialog',name='차트 편집',exact=True);expect(dialog.locator('.chart-preview [role=alert]')).to_contain_text('Temporary metric definition failure',timeout=30000);expect(dialog.get_by_role('button',name='저장',exact=True)).to_be_disabled();p.unroute('**/api/metrics/*/versions/*',unavailable)
   dialog.locator('.chart-preview').get_by_role('button',name='다시 시도',exact=True).click()
   if os.environ.get('AUDIT_PROBE_METRIC_RETRY')=='1':
    p.wait_for_timeout(800);(out/'definition-retry-before.json').write_text(json.dumps({'canvases_after_retry':dialog.locator('.chart-preview canvas').count()}));p.screenshot(path=str(out/'definition-error-before.png'));browser.close();return
   expect(dialog.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);expect(dialog.locator('.metric-picker [role=alert]')).to_have_count(0);p.screenshot(path=str(out/'metric-definition-recovered.png'));dialog.press('Escape');expect(dialog).not_to_be_visible();p.goto(url+'/?view=work');navigation_item(p,'차트 빌더').click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);picker=p.locator('.metric-picker');picker.locator('summary').first.click();select_value(picker.get_by_role('combobox',name=L('Saved metric'),exact=True),metric['id']);expect(picker.locator('.metric-definition')).to_be_visible(timeout=30000)
  for theme,width in [('light',1600),('dark',390)]:
   p.set_viewport_size({'width':width,'height':1000});p.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event("prism-theme-change"));}',theme);p.wait_for_timeout(250);picker.scroll_into_view_if_needed();p.screenshot(path=str(out/f'metric-{theme}-{width}.png'));assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  assert not errors,errors;browser.close();print('PASS metric full round: create once, immutable version, impact, conflict, numeric input, locked pending grain, snapshot and layouts')
