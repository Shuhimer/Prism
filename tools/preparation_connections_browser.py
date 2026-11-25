"""Regression: connection handles must not select nodes or reset the workspace."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--theme',choices=['light','dark'],default='dark');args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 me=page.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,navigation_position='top',theme=args.theme)
 assert page.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
 response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'워크플로우 주문 데이터.csv','mimeType':'text/csv','buffer':('amount,region\n'+''.join(f'{i*10},Seoul\n' for i in range(1,241))).encode()}})
 assert response.ok,response.text();source=response.json()
 page.goto(args.url+'/?view=work');navigation_item(page,'데이터 전처리').click()
 select_value(page.get_by_label('전처리 원본 데이터셋',exact=True),source['id'])
 palette=page.get_by_role('complementary',name='전처리 노드')
 expect(page.get_by_text('첫 전처리를 연결해 보세요',exact=True)).to_be_visible()
 dialog=page.get_by_role('dialog',name='노드 설정',exact=True)
 for output in ['adjusted','adjusted_again']:
  palette.get_by_role('button',name='계산 컬럼',exact=True).click()
  dialog.get_by_label('결과 컬럼 이름 ',exact=True).fill(output)
  dialog.get_by_role('textbox',name='계산 수식 · 직접 편집 가능',exact=True).fill('col("amount") * 2')
  dialog.get_by_role('button',name='설정 적용',exact=True).click()
 page.get_by_role('button',name='자동 정렬',exact=True).click()
 page.wait_for_timeout(600)
 ids=page.locator('.react-flow__node:has(.dag-card.gui)').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.id)')
 active=page.locator('.react-flow__node.selected').get_attribute('data-id')
 page.evaluate('window.__connectionTestMarker = true')
 navigations=[]
 page.on('framenavigated',lambda frame:navigations.append(frame.url) if frame==page.main_frame else None)
 source_handle=page.locator('.react-flow__node[data-id="source"] .react-flow__handle.source')
 target=page.locator(f'.react-flow__node[data-id="{ids[1]}"] .react-flow__handle.target')
 expect(source_handle).to_have_class(__import__('re').compile(r'is-connected'))
 expect(target).to_have_class(__import__('re').compile(r'is-connected'))
 source_handle.click()
 expect(page.locator('.react-flow__node.selected')).to_have_attribute('data-id',active)
 target.click()
 expect(page.locator('.react-flow__node.selected')).to_have_attribute('data-id',active)
 edge=page.locator(f'.react-flow__edge[data-id="edge:{ids[1]}:0"]')
 expect(edge).to_have_attribute('aria-label',f'Edge from source to {ids[1]}')
 # The last intermediate node has no outgoing edge or saved output.
 expect(page.locator(f'.react-flow__node[data-id="{ids[1]}"] .react-flow__handle.source')).not_to_have_class(__import__('re').compile(r'is-connected'))

 # The same graph coordinate should stay under the wheel pointer.
 canvas=page.locator('.dag-canvas')
 canvas.scroll_into_view_if_needed()
 rect=canvas.bounding_box()
 px,py=round(rect['x']+rect['width']*.68),round(rect['y']+rect['height']*.35)
 viewport=canvas.locator('.react-flow__viewport')
 def pointer_in_graph():
  return viewport.evaluate("""(el,point)=>{
    const matrix=new DOMMatrixReadOnly(getComputedStyle(el).transform);
    const rect=el.closest('.react-flow').getBoundingClientRect();
    return [(point[0]-rect.x-matrix.e)/matrix.a,(point[1]-rect.y-matrix.f)/matrix.d,matrix.a];
  }""",[px,py])
 before=pointer_in_graph()
 page.mouse.move(px,py);page.mouse.wheel(0,-120)
 expect(viewport).not_to_have_css('transform','none')
 page.wait_for_function("(scale)=>new DOMMatrixReadOnly(getComputedStyle(document.querySelector('.dag-canvas .react-flow__viewport')).transform).a>scale+0.01",arg=before[2])
 after=pointer_in_graph()
 assert abs(before[0]-after[0])<2 and abs(before[1]-after[1])<2,(before,after)
 # Check the visible line endpoints against the port centers (including zoom).
 geometry=edge.locator('path.react-flow__edge-path').evaluate('''path => {
 const point=t=>{const p=path.getPointAtLength(t);return new DOMPoint(p.x,p.y).matrixTransform(path.getScreenCTM())};
 const port=(id,kind)=>{const r=document.querySelector(`.react-flow__node[data-id="${id}"] .react-flow__handle.${kind}`).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}};
 return {start:point(0).toJSON(),end:point(path.getTotalLength()).toJSON(),source:port('source','source'),target:port(path.closest('.react-flow__edge').getAttribute('aria-label').split(' to ')[1],'target')};
 }''')
 for endpoint,port in [('start','source'),('end','target')]:
  assert abs(geometry[endpoint]['x']-geometry[port]['x'])<15 and abs(geometry[endpoint]['y']-geometry[port]['y'])<3,geometry
 # Reconnect by drag, then ensure normal node selection and editing still work.
 first_handle=page.locator(f'.react-flow__node[data-id="{ids[0]}"] .react-flow__handle.source')
 first_handle.drag_to(target)
 expect(edge).to_have_attribute('aria-label',f'Edge from {ids[0]} to {ids[1]}')
 expect(page.locator('.react-flow__node.selected')).to_have_attribute('data-id',active)
 page.locator(f'.react-flow__node[data-id="{ids[0]}"] strong').click()
 expect(page.locator('.react-flow__node.selected')).to_have_attribute('data-id',ids[0])
 page.locator(f'.react-flow__node[data-id="{ids[0]}"] strong').dblclick()
 expect(dialog).to_be_visible()
 assert page.evaluate('window.__connectionTestMarker')
 assert not navigations,navigations
 assert not errors,errors
 browser.close()
 print('PASS: click/drag reconnection, preserved selection and document, normal node selection/editing.')
