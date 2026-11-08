"""New canvas-specific boundary cases layered on the full dashboard walkthrough."""
import json
from playwright.sync_api import sync_playwright,expect

def run(url,out,round_number):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1600,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False);assert p.request.patch(url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  widgets=[{'id':'note','kind':'text','datasetId':'','config':{'title':'Boundary note'},'content':'Audit round '+str(round_number),'placed':True,'layout':{'x':-200,'y':-100,'w':400,'h':240,'z':1}}, {'id':'markdown','kind':'markdown','datasetId':'','config':{'title':'Safe report'},'content':'# Report\n\n<script>window.auditInjected=true</script>\n\n[Bad link](javascript:alert(1))','placed':False,'layout':{'x':230,'y':0,'w':400,'h':240,'z':2}}]
  assert p.request.put(url+'/api/dashboards/canvas-boundary',data={'name':'Canvas boundary','widgets':widgets}).ok
  def stored():return next(board for board in p.request.get(url+'/api/dashboards').json() if board['id']=='canvas-boundary')
  p.goto(url+'/?board=canvas-boundary');expect(p.locator('.canvas-item')).to_have_count(1)
  p.wait_for_timeout(200);p.locator('.canvas-item-bar').click();form=p.get_by_role('form',name='선택 위젯 위치와 크기',exact=True)
  width=form.get_by_role('spinbutton',name='너비',exact=True);width.fill('');form.get_by_role('button',name='적용',exact=True).click();p.wait_for_timeout(600);assert stored()['widgets'][0]['layout']['w']==400
  width.fill('179');form.get_by_role('button',name='적용',exact=True).click();p.wait_for_timeout(600);assert stored()['widgets'][0]['layout']['w']==400
  width.fill('480');form.get_by_role('spinbutton',name='X 위치',exact=True).fill('-300');form.get_by_role('button',name='적용',exact=True).click()
  for _ in range(60):
   if stored()['widgets'][0]['layout']['w']==480:break
   p.wait_for_timeout(100)
  assert stored()['widgets'][0]['layout']['x']==-300
  shelf=p.get_by_role('region',name='대시보드 위젯 목록',exact=True);shelf.get_by_role('button',name='배치',exact=True).click();expect(p.locator('.canvas-item')).to_have_count(2)
  assert not p.evaluate('window.auditInjected===true');assert p.locator('.canvas-content script').count()==0;assert p.locator('a[href^="javascript:"]').count()==0
  # Search miss is recoverable; source objects and geometry persist unchanged.
  shelf.get_by_role('searchbox',name='위젯 검색',exact=True).fill('nonexistent');expect(shelf.locator('.shelf-card')).to_have_count(0)
  shelf.get_by_role('button',name='검색 조건 초기화',exact=True).click();expect(shelf.locator('.shelf-card')).to_have_count(2)
  if round_number>=3:
   # A placed item can return to the shelf, then be placed again without duplication.
   shelf.get_by_role('button',name='Audit round '+str(round_number)+' 미배치로 이동',exact=True).click();expect(p.locator('.canvas-item')).to_have_count(1)
   shelf.get_by_role('button',name='배치',exact=True).click();expect(p.locator('.canvas-item')).to_have_count(2)
   shelf.get_by_role('combobox',name='위젯 정렬',exact=True).select_option('name');shelf.get_by_role('combobox',name='위젯 유형 필터',exact=True).select_option('markdown');expect(shelf.locator('.shelf-card')).to_have_count(1)
  p.wait_for_timeout(900);p.reload();expect(p.locator('.canvas-item')).to_have_count(2);assert len(stored()['widgets'])==2
  for theme,width in [('light',1600),('dark',390)]:
   p.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);p.set_viewport_size({'width':width,'height':1050});p.wait_for_timeout(300);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/f'canvas-boundary-{theme}.png'))
  if round_number>=4:
   # Keyboard focus retains geometry editing; pointer chart focus is tested separately.
   p.set_viewport_size({'width':1600,'height':1050});p.keyboard.press('Tab');p.locator('.canvas-item[aria-label="Boundary note"]').focus();expect(p.locator('.canvas-geometry')).to_be_visible()
   labels=json.loads((__import__('pathlib').Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text())
   p.locator('.canvas-item[aria-label="Boundary note"]').press('Shift+F10');p.get_by_role('menuitem',name=labels.get('Send to back','Send to back'),exact=True).click()
   for _ in range(60):
    layers={w['id']:w['layout']['z'] for w in stored()['widgets']}
    if layers['note']<layers['markdown']:break
    p.wait_for_timeout(100)
   assert layers['note']<layers['markdown'],layers
   p.locator('.canvas-item[aria-label="Boundary note"]').press('Shift+F10');p.get_by_role('menuitem',name=labels.get('Bring to front','Bring to front'),exact=True).click()
   for _ in range(60):
    layers={w['id']:w['layout']['z'] for w in stored()['widgets']}
    if layers['note']>layers['markdown']:break
    p.wait_for_timeout(100)
   assert layers['note']>layers['markdown'],layers
  if round_number>=3:
   requests=[];p.on('request',lambda request:requests.append(request.post_data_json) if request.url.endswith('/chart') and request.method=='POST' else None)
   response=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Model result.csv','mimeType':'text/csv','buffer':b'__prism_row_id,category,analysis_prediction\n0,A,20\n1,B,30\n2,A,40\n'}});assert response.ok
   p.set_viewport_size({'width':1600,'height':1050});p.goto(url+'/?view=work');expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
   assert requests and requests[-1]['y']=='analysis_prediction',requests
   p.screenshot(path=str(out/'model-result-default.png'))
  assert not errors,errors;(out/'canvas-boundary.json').write_text(json.dumps({'round':round_number,'invalid_geometry_saved':False,'negative_coordinates':True,'shelf_recoverable':True,'unsafe_markdown_executed':False,'errors':errors},indent=2));b.close()
