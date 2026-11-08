"""Full interactive-filter state and asynchronous recovery against a real local API."""
import json
from playwright.sync_api import sync_playwright,expect

def run(url,out,n):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1600,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  csv='group,region,value\n'+''.join(f'{"ABC"[i%3]},{"East" if i%2 else "West"},{i+1}\n' for i in range(90+n*6))
  ds=p.request.post(url+'/api/datasets',multipart={'file':{'name':f'Filter round{n}.csv','mimeType':'text/csv','buffer':csv.encode()}}).json()['id'];rows=90+n*6
  widgets=[]
  for i,(ident,x,kind) in enumerate([('group','group','chart'),('region','region','chart'),('table','group','table')]):
   widgets.append(dict(id=ident,kind=kind,datasetId=ds,config=dict(kind='bar',x=x,y='value',title=ident,aggregation='sum'),placed=True,tableColumns=['group','region','value'],layout=dict(x=i*410,y=0,w=400,h=420,z=i+1)))
  if n>=4:widgets.append(dict(id='static-filter',kind='chart',datasetId=ds,config=dict(kind='bar',x='region',y='value',title='Static B only',aggregation='sum',filter_column='group',filter_op='eq',filter_value='B'),placed=True,layout=dict(x=0,y=440,w=400,h=420,z=4)))
  assert p.request.put(url+'/api/dashboards/filter-boundary',data={'name':'Filter boundary','widgets':widgets}).ok
  p.goto(url+'/?board=filter-boundary');expect(p.locator('.chart-canvas')).to_have_count(3 if n>=4 else 2,timeout=30000)
  table=p.locator('[data-widget-id=table]');table.hover();table.get_by_role('button',name='행 이동',exact=True).click();expect(table.locator('.virtual-table-navigation')).to_contain_text(str(rows),timeout=30000)
  def select(ident,index):
   item=p.locator('[data-widget-id='+ident+']');item.hover();button=item.get_by_role('button',name='항목 선택',exact=True)
   if item.locator('select').count()==0:button.click()
   item.locator('select').select_option(index=index)
  select('group',1);expect(table.locator('.virtual-table-navigation')).to_contain_text(str(rows//3),timeout=30000)
  if n>=4:expect(p.locator('[data-widget-id=static-filter] .linked-empty')).to_be_visible(timeout=30000);expect(p.locator('[data-widget-id=static-filter] [role=alert]')).to_have_count(0);p.mouse.move(0,0);p.screenshot(path=str(out/'empty-static-filter.png'))
  select('region',1);expect(p.locator('.filter-chip')).to_have_count(2);expect(table.locator('.virtual-table-navigation')).to_contain_text(str(rows//6),timeout=30000)
  p.get_by_role('button',name='전체 초기화',exact=True).click();expect(table.locator('.virtual-table-navigation')).to_contain_text(str(rows),timeout=30000)
  if n>=2:
   fail=[True]
   def failed(route):
    body=route.request.post_data_json or {}
    if fail[0] and body.get('x')=='region' and not body.get('filter_column') and body.get('cross_filters'):fail[0]=False;route.fulfill(status=503,json={'detail':'Temporary cross-filter failure'})
    else:route.continue_()
   p.route('**/chart',failed);select('group',1)
   target=p.locator('[data-widget-id=region]');expect(target.get_by_role('alert')).to_contain_text('Temporary cross-filter failure');expect(p.locator('.filter-chip')).to_have_count(1)
   target.get_by_role('button',name='다시 시도',exact=True).click();expect(target.locator('.chart-canvas')).to_be_visible(timeout=30000);expect(target.get_by_role('alert')).to_have_count(0)
   p.unroute('**/chart',failed);p.get_by_role('button',name='전체 초기화',exact=True).click();expect(table.locator('.virtual-table-navigation')).to_contain_text(str(rows),timeout=30000)
  if n>=3:
   held=[]
   def hold(route):
    body=route.request.post_data_json or {};conditions=body.get('cross_filters') or []
    if body.get('x')=='region' and not body.get('filter_column') and any(c.get('values')==['A'] for c in conditions):held.append(route)
    else:route.continue_()
   p.route('**/chart',hold);select('group',1)
   for _ in range(60):
    if held:break
    p.wait_for_timeout(50)
   assert held;select('group',2);expect(table.locator('td.selectable-cell').first).to_have_text('B',timeout=30000)
   for route in held:
    try:route.fulfill(response=route.fetch())
    except Exception:pass # An aborted old request is expected and cannot overwrite B.
   p.wait_for_timeout(400);expect(table.locator('td.selectable-cell').first).to_have_text('B');p.unroute('**/chart',hold)
  p.mouse.move(0,0)
  for theme,width in [('light',1600),('dark',390)]:
   p.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);p.set_viewport_size({'width':width,'height':1050});p.wait_for_timeout(300);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/f'filter-boundary-{theme}.png'))
  assert not errors,errors;(out/'filter-boundary.json').write_text(json.dumps({'rows':rows,'AND':True,'reset':True,'failure_recovered':n>=2,'stale_response_ignored':n>=3,'empty_static_AND':n>=4,'errors':errors},indent=2));b.close()
