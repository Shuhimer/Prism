"""Run against a disposable API: verifies enlarged handle targets and snapping."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
p=argparse.ArgumentParser();p.add_argument('--url',required=True);args=p.parse_args()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1440,'height':1000});url=args.url
 me=page.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,theme='light');page.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']})
 ids=[]
 for name in ['source','target']:
  r=page.request.post(url+'/api/datasets',multipart={'file':{'name':name+'.csv','mimeType':'text/csv','buffer':b'id,value\n1,2\n2,3\n'}});assert r.ok;ids.append(r.json()['id'])
 graph=page.request.get(url+'/api/relationships').json()
 r=page.request.put(url+'/api/relationships',data={'revision':graph['revision'],'relationships':[],'positions':{ids[0]:{'x':0,'y':0},ids[1]:{'x':420,'y':0}}});assert r.ok,r.text()
 page.goto(url+'/?view=work');navigation_item(page,'데이터 관계 모델').click()
 source=page.locator(f'.react-flow__node[data-id="{ids[0]}"] [data-handleid="source-right"]')
 target=page.locator(f'.react-flow__node[data-id="{ids[1]}"] [data-handleid="target-left"]')
 expect(source).to_be_visible();page.wait_for_timeout(500)
 def center(el):
  r=el.bounding_box();return r['x']+r['width']/2,r['y']+r['height']/2,r['width']
 x,y,w=center(source);tx,ty,tw=center(target);assert w>=24,(w,tw)
 # Both clicks land outside the compact visible dot, inside its larger target.
 page.mouse.click(x+9,y);page.mouse.click(tx-9,ty)
 expect(page.get_by_role('heading',name='연결 컬럼 매핑',exact=True)).to_be_visible()
 page.get_by_role('button',name='취소',exact=True).click()
 # Release outside the target's hit box; the connection radius must snap.
 page.mouse.move(x+9,y);page.mouse.down();page.mouse.move(tx-24,ty,steps=20);page.mouse.up()
 expect(page.get_by_role('heading',name='연결 컬럼 매핑',exact=True)).to_be_visible()
 Path('/tmp/prism-relation-handles').mkdir(exist_ok=True)
 page.screenshot(path='/tmp/prism-relation-handles/connection.png')
 b.close();print('PASS: off-dot click-to-connect and near-target drag snapping')
