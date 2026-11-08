"""Chart form boundaries and request races beyond the all-kind walkthrough."""
import json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
from audit36_visual_fixture import server
LABELS=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text());L=lambda key:LABELS.get(key,key)

def run(url,out,round_number=1,expect_fixed=True):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1600,'height':1100});errors=[];requests=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:requests.append(r.post_data_json) if r.method=='POST' and r.url.endswith('/chart') else None)
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  data='x,y,date,group\n'+''.join(f'{i},{i*2},2026-01-{i%28+1:02d},{["A","B"][i%2]}\n' for i in range(100+round_number))
  assert p.request.post(url+'/api/datasets',multipart={'file':{'name':'Builder boundary.csv','mimeType':'text/csv','buffer':data.encode()}}).ok
  p.goto(url+'/?view=work');expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  search=p.get_by_label(L('Search chart types'),exact=True);search.fill('scatter');p.locator('.chart-gallery-grid button').filter(has=p.get_by_text('산점도',exact=True)).click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  limit=p.get_by_role('spinbutton',name=L('Maximum displayed points'),exact=True);send=p.get_by_role('button',name='대시보드로 보내기',exact=True)
  count=len(requests);limit.fill('0');p.wait_for_timeout(400)
  reproduced=send.is_enabled();p.screenshot(path=str(out/'numeric-limit-zero.png'))
  (out/'numeric-boundary.json').write_text(json.dumps({'invalid_zero_save_enabled':reproduced,'request_delta':len(requests)-count}))
  if not expect_fixed:b.close();return
  expect(send).to_be_disabled();expect(limit).to_have_value('0');assert len(requests)==count
  limit.fill('');p.wait_for_timeout(350);expect(send).to_be_disabled();expect(limit).to_have_value('');assert len(requests)==count
  # Switching to full points must release an invalid, now-hidden sample limit.
  select_value(p.get_by_role('combobox',name=L('Point display mode'),exact=True),'full');expect(send).to_be_enabled(timeout=30000)
  select_value(p.get_by_role('combobox',name=L('Point display mode'),exact=True),'sample')
  limit.fill('1000000');expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);expect(send).to_be_enabled()
  assert requests[-1]['max_points']==1000000
  # The server clamps a requested sample above population, never rejects it.
  source=p.request.get(url+'/api/datasets').json()[0]['id'];r=p.request.post(url+'/api/datasets/'+source+'/chart',data={'kind':'scatter','x':'x','y':'y','max_points':1000000,'point_mode':'sample'});assert r.ok,r.text();value=r.json();assert len(value['data'])==101+round_number-1
  # Pending data mapping cannot expose an old chart as a savable result.
  held=[]
  def hold(route):held.append(route)
  p.route('**/api/datasets/*/chart',hold);select_value(p.get_by_role('combobox',name=L('Y · measure / coordinate'),exact=True),'y');p.wait_for_timeout(350);assert held;expect(send).to_be_disabled();expect(p.locator('.chart-preview canvas')).to_have_count(0)
  held.pop().continue_();p.unroute('**/api/datasets/*/chart',hold);expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);expect(send).to_be_enabled()
  if round_number>=5:
   def viewer(route):
    response=route.fetch();route.fulfill(response=response,json=[{**board,'role':'viewer'} for board in response.json()])
   p.route('**/api/dashboards',viewer);p.reload();expect(p.get_by_role('button',name='대시보드로 보내기',exact=True)).to_be_disabled();p.unroute('**/api/dashboards',viewer);p.reload();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
   search=p.get_by_label(L('Search chart types'),exact=True)
  search.fill('kde');p.locator('.chart-gallery-grid button').click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  bandwidth=p.locator('.config-panel input[type=number]');count=len(requests)
  try:bandwidth.fill('',timeout=10000)
  except Exception:
   p.screenshot(path=str(out/'edge-failure.png'));(out/'edge-failure.txt').write_text(p.locator('body').inner_text());(out/'edge-requests.json').write_text(json.dumps(requests));raise
  p.wait_for_timeout(350);expect(send).to_be_disabled();expect(bandwidth).to_have_value('');assert len(requests)==count
  bandwidth.fill('0');expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);expect(send).to_be_enabled()
  def unavailable(route):route.fulfill(status=503,json={'detail':'Temporary chart source failure'})
  p.route('**/api/datasets/*/chart',unavailable);bandwidth.fill('1');expect(p.locator('.chart-preview [role=alert]')).to_contain_text('Temporary chart source failure',timeout=30000);expect(send).to_be_disabled();p.unroute('**/api/datasets/*/chart',unavailable)
  retry=p.locator('.chart-preview').get_by_role('button',name='다시 시도',exact=True)
  if os.environ.get('AUDIT_PROBE_RETRY')=='1':
   (out/'retry-before.json').write_text(json.dumps({'retry_buttons':retry.count()}));p.locator('.chart-preview').scroll_into_view_if_needed();p.screenshot(path=str(out/'request-error-before.png'));b.close();return
  retry.click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);expect(send).to_be_enabled()
  if round_number>=6:
   widgets=[{'id':f'limit-{i}','kind':'chart','datasetId':source,'config':{'kind':'bar','title':f'Chart {i}','x':'group','y':'y','aggregation':'sum'}} for i in range(100)]
   r=p.request.put(url+'/api/dashboards/full-audit',data={'name':'Full capacity','widgets':widgets});assert r.ok,r.text()
   invalid=p.request.put(url+'/api/dashboards/over-audit',data={'name':'Overflow','widgets':widgets+[dict(widgets[0],id='extra')]});assert invalid.status==422
   p.reload();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000);select_value(p.get_by_role('combobox',name='보낼 대시보드',exact=True),'full-audit');expect(send).to_be_disabled();expect(p.locator('.builder-layout .save-chart')).to_contain_text(L('A dashboard supports up to 100 widgets.'))
  p.evaluate('scrollTo(0,0)');p.screenshot(path=str(out/'boundary-recovered.png'))
  for width,theme in [(780,'light'),(390,'dark')]:
   p.set_viewport_size({'width':width,'height':1000});p.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event("prism-theme-change"));}',theme);p.wait_for_timeout(250);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/f'boundary-{theme}-{width}.png'))
  assert not errors,errors;b.close()
if __name__=='__main__':
 import argparse
 a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);a.add_argument('--before',action='store_true');args=a.parse_args();args.output.mkdir(parents=True,exist_ok=True)
 with server(args.output) as url:run(url,args.output,expect_fixed=not args.before)
