from browser_inputs import select_value
from browser_navigation import navigation_item
"""End-to-end UX acceptance against a disposable API + deterministic local AI provider.
The provider must expose GET / returning {calls: N}; never point at production.
"""
import argparse,json,time,os,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18086');parser.add_argument('--provider',default='http://127.0.0.1:18087');args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
labels=json.loads((root/'frontend/src/locales/en.json').read_text())
L=lambda k:labels.get(k,k)

def wait(page,job):
 for _ in range(200):
  result=page.request.get(args.url+'/api/jobs/'+job['id']).json()
  if result['status']=='succeeded':return result
  assert result['status']!='failed',result
  page.wait_for_timeout(100)
 raise AssertionError('job timeout')

with sync_playwright() as pw:
 browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox'])
 page=browser.new_page(locale='en-US',viewport={'width':1600,'height':1100})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='en',default_page='builder',auto_recommend=False)
 response=page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']});assert response.ok,response.text()
 csv='group,x,y\n'+''.join(f'{"ABCD"[i%4]},{i},{i*2+i%3}\n' for i in range(2400))
 uploaded=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'acceptance.csv','mimeType':'text/csv','buffer':csv.encode()}});assert uploaded.ok,uploaded.text()
 value=uploaded.json();dataset=value['id'] if 'rows' in value else wait(page,value)['result']['dataset_id']
 config=dict(kind='bar',title='Acceptance chart',x='group',y='y',group='',size='',aggregation='sum',bins=15,color='#6c5ce7',filter_column='',filter_op='contains',filter_value='')
 board_id='acceptance-'+str(time.time_ns())
 widgets=[{'id':'insight','kind':'agent','datasetId':dataset,'agentColumns':['x','y'],'agentPrompt':'Describe only provided statistics','config':dict(config,title='Saved insight'),'layout':{'x':0,'y':0,'w':600,'h':380,'z':1},'placed':True}]
 widgets.extend([{'id':'summary-table','kind':'table','datasetId':dataset,'tableColumns':['group','x','y'],'config':dict(config,title='Source rows'),'layout':{'x':620,'y':0,'w':420,'h':380,'z':20},'placed':True},{'id':'report-note','kind':'markdown','content':'# Acceptance report\n2,400 synthetic records · six chart methods · saved AI explanation.\n\nData basis remains attached to every computed result.','layout':{'x':1060,'y':0,'w':420,'h':380,'z':21},'placed':True}])
 for i,kind in enumerate(['bar','line','scatter','box','histogram','donut']):
  widgets.append({'id':f'chart-{i}','datasetId':dataset,'config':dict(config,kind=kind,x='x' if kind in ['line','scatter','histogram'] else 'group',title=f'DEMO {kind}'),'layout':{'x':(i%3)*500,'y':400+(i//3)*350,'w':480,'h':330,'z':i+2},'placed':True})
 created=page.request.put(args.url+'/api/dashboards/'+board_id,data={'name':'Acceptance report · 2,400 rows','widgets':widgets});assert created.ok,created.text()
 before=page.request.get(args.provider).json()['calls']
 page.goto(args.url+'/?board='+board_id)
 expect(page.get_by_role('button',name='Generate and save',exact=True)).to_be_visible()
 expect(page.locator('.dashboard-table-widget [role=grid]')).to_have_attribute('aria-rowcount','2401',timeout=15000)
 assert page.request.get(args.provider).json()['calls']==before
 page.get_by_role('button',name='Generate and save',exact=True).click()
 expect(page.get_by_text('Saved synthetic explanation with recorded aggregate evidence.',exact=True)).to_be_visible(timeout=20000)
 for _ in range(50):
  saved=next(b for b in page.request.get(args.url+'/api/dashboards').json() if b['id']==board_id)
  if saved['widgets'][0].get('insightRunId'):break
  page.wait_for_timeout(100)
 assert saved['widgets'][0].get('insightRunId')
 calls=page.request.get(args.provider).json()['calls'];assert calls==before+1
 page.reload();expect(page.get_by_text('Saved synthetic explanation with recorded aggregate evidence.',exact=True)).to_be_visible()
 assert page.request.get(args.provider).json()['calls']==calls
 # Table operations apply to the full server dataset and recover from zero rows.
 table=page.locator('.dashboard-table-widget')
 header_filter=table.get_by_role('button',name=L('Filter {0}').replace('{0}','group'),exact=True)
 header_filter.click()
 table_dialog=page.get_by_role('dialog',name=L('Filter and sort'),exact=True)
 expect(table_dialog.get_by_label(L('Filter column'),exact=True)).to_have_value('group')
 expect(table_dialog.get_by_label(L('Filter value'),exact=True)).to_be_focused()
 select_value(table_dialog.get_by_label(L('Filter condition'),exact=True),'eq')
 table_dialog.get_by_label(L('Filter value'),exact=True).fill('A')
 table_dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
 expect(table.get_by_role('grid')).to_have_attribute('aria-rowcount','601',timeout=15000)
 select_value(table_dialog.get_by_label(L('Add sort column'),exact=True),'x')
 select_value(table_dialog.get_by_label(L('Sort direction: {0}').replace('{0}','x'),exact=True),'desc')
 expect(table.locator('tbody tr').first.locator('td').nth(1)).to_have_text('2,396',timeout=15000)
 table_dialog.get_by_label(L('Filter value'),exact=True).fill('no matching group')
 table_dialog.get_by_role('button',name=L('Add filter'),exact=True).click()
 expect(table.get_by_role('grid')).to_have_attribute('aria-rowcount','1',timeout=15000)
 table_dialog.get_by_role('button',name=L('Reset table view'),exact=True).click()
 expect(table.get_by_role('grid')).to_have_attribute('aria-rowcount','2401',timeout=15000)
 page.keyboard.press('Escape')
 expect(table_dialog).not_to_be_visible()
 expect(header_filter).to_be_focused()
 # The current board must be selected in report scheduling; no mail is sent.
 page.get_by_role('button',name='Dashboard actions',exact=True).click()
 page.get_by_role('menuitem',name='Schedule this dashboard',exact=True).click()
 dialog=page.get_by_role('dialog')
 selector=dialog.get_by_label(L('발송할 대시보드'),exact=True)
 expect(selector).to_have_attribute('data-value',board_id)
 page.keyboard.press('Escape');expect(dialog).not_to_be_visible()
 # Build -> shelf -> placement keeps the destination board and focuses the object.
 navigation_item(page,L('차트 빌더')).click()
 page.get_by_label(L('차트 제목'),exact=True).fill('Journey destination')
 page.get_by_role('button',name=L('Send to dashboard'),exact=True).click()
 page.get_by_role('button',name='Place in dashboard',exact=True).click()
 card=page.locator('.shelf-card').filter(has_text='Journey destination')
 place=card.get_by_role('button',name=L('배치'),exact=True)
 # The shelf focuses the sent widget's place action so Enter completes the journey.
 expect(place).to_be_focused()
 place.click()
 # The destination journey filters the shelf to unplaced widgets; show all to confirm the placed state.
 page.locator('.object-shelf .shelf-filters').get_by_role('button',name=L('전체'),exact=True).click()
 expect(card.get_by_text(L('배치됨'),exact=True)).to_be_visible()
 assert page.request.get(args.provider).json()['calls']==calls
 expect(page.locator('.dashboard-table-widget [role=grid]')).to_have_attribute('aria-rowcount','2401',timeout=15000)
 # Capture full populated report in both themes as an acceptance artifact.
 page.get_by_role('button',name=L('보고 보기'),exact=True).click()
 expect(page.get_by_role('button',name='Fit to width',exact=True)).to_have_attribute('aria-pressed','true')
 def width_filled():
  return page.evaluate('''()=>{const stage=document.querySelector('.canvas-stage').getBoundingClientRect();const boxes=[...document.querySelectorAll('.canvas-item')].map(e=>e.getBoundingClientRect());return {width:stage.width,span:Math.max(...boxes.map(b=>b.right))-Math.min(...boxes.map(b=>b.left)),height:stage.height,screen:innerHeight,overflow:document.documentElement.scrollWidth>innerWidth+1};}''')
 page.wait_for_function('''()=>{const stage=document.querySelector('.canvas-stage');const boxes=[...document.querySelectorAll('.canvas-item')].map(e=>e.getBoundingClientRect());return stage && boxes.length && Math.max(...boxes.map(b=>b.right))-Math.min(...boxes.map(b=>b.left))>stage.getBoundingClientRect().width*.94}''')
 dimensions=width_filled();assert dimensions['span']>dimensions['width']*.94,dimensions
 assert dimensions['height']>dimensions['screen'] and not dimensions['overflow'],dimensions
 fit_one_screen=page.get_by_role('button',name=L('Fit to one screen'),exact=True)
 fit_one_screen.click()
 expect(fit_one_screen).to_have_attribute('aria-pressed','true')
 expect(page.get_by_role('button',name='Fit to width',exact=True)).to_have_attribute('aria-pressed','false')
 page.get_by_role('button',name='Fit to width',exact=True).click()
 page.set_viewport_size({'width':780,'height':1000})
 page.wait_for_function('''()=>{const stage=document.querySelector('.canvas-stage');const boxes=[...document.querySelectorAll('.canvas-item')].map(e=>e.getBoundingClientRect());return stage && boxes.length && Math.max(...boxes.map(b=>b.right))-Math.min(...boxes.map(b=>b.left))>stage.getBoundingClientRect().width*.94 && document.documentElement.scrollWidth<=innerWidth+1}''')
 dimensions=width_filled();assert dimensions['span']>dimensions['width']*.94 and not dimensions['overflow'],dimensions
 page.set_viewport_size({'width':1600,'height':1100})
 expect(page.locator('.dashboard-table-widget [role=grid]')).to_have_attribute('aria-busy','false',timeout=15000)
 toast=page.locator('.toast button');
 if toast.count():toast.click()
 for theme in ['light','dark']:
  page.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
  expect(page.locator('html')).to_have_attribute('data-theme',theme)
  page.screenshot(path=f'/tmp/prism-improvements-{theme}.png',full_page=True,animations='disabled')
 assert not errors,errors
 browser.close()
 print('PASS: saved AI no-call reopen, current-board scheduling, keyboard destination focus, placement, width-fit responsive reports, populated light/dark reports, whole-dataset table filtering/sorting')
