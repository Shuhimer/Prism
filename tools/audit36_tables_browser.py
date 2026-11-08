"""Disposable whole-scope table audit; commands are evidence, not round counters."""
import argparse,json,io,os,tempfile
from cryptography.fernet import Fernet
from decimal import Decimal
import polars as pl
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
from pathlib import Path
import audit36_visual_fixture as fixture
from audit36_data_browser import tool


def decimal_probe(url,out,probe,round_number):
 labels=json.loads((fixture.ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
 values=['0.10000000000000000001','0.10000000000000000002','0.10000000000000000003']
 if round_number in [4,8]:values=['-0.10000000000000000003','-0.10000000000000000002','-0.10000000000000000001']
 if round_number in [5,9]:values=['9999999999999999.00010000000000000000','9999999999999999.00020000000000000000','9999999999999999.00030000000000000000']
 if round_number in [6,10]:values=['9007199254740993','9007199254740992']
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=browser.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda error:errors.append(str(error)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top');assert p.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
  def shot(name):
   expect(view).to_have_attribute('aria-busy','false',timeout=30000);expect(view.locator('.header-summary-loading')).to_have_count(0,timeout=30000);expect(view.locator('.header-summary-retry')).to_have_count(0);p.screenshot(path=str(out/name))
  buffer=io.BytesIO();pl.DataFrame({'amount':pl.Series([int(value) for value in values],dtype=pl.UInt64) if round_number in [6,10] else pl.Series([Decimal(value) for value in values],dtype=pl.Decimal(38,20)),'id':list(range(1,len(values)+1)),'group':['A','B','C'][:len(values)]}).write_parquet(buffer)
  response=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Exact UInt64 table.parquet' if round_number in [6,10] else 'Exact decimal table.parquet','mimeType':'application/octet-stream','buffer':buffer.getvalue()}});assert response.ok,response.text();source=response.json()
  rows=p.request.post(url+'/api/datasets/'+source['id']+'/query',data={'limit':10}).json()['rows'];exact=p.request.post(url+'/api/datasets/'+source['id']+'/query',data={'table_filters':[{'column':'amount','operator':'eq','value':values[0]}]}).json()
  prepared=p.request.post(url+'/api/datasets/'+source['id']+'/prepare?preview=true',data={'name':'Exact GUI preview','expected_version':source['id'],'steps':[{'kind':'calculate','output':'one','expression':'1'}]});assert prepared.ok,prepared.text();job=prepared.json()
  for _ in range(600):
   job=p.request.get(url+'/api/jobs/'+job['id']).json()
   if job['status'] in ['succeeded','failed','cancelled']:break
   p.wait_for_timeout(50)
  assert job['status']=='succeeded',job;prepared_rows=(job['result'].get('value') or job['result'])['rows'];assert [row['amount'] for row in prepared_rows]==values
  p.goto(url+'/?view=work',wait_until='networkidle');navigation_item(p,'데이터 탐색').click();p.get_by_role('tab',name='데이터',exact=True).click();view=p.locator('.dataset-viewport');cell=view.locator('[data-cell-row="0"][data-cell-column="0"]');expect(cell).to_be_visible(timeout=30000);view.scroll_into_view_if_needed();shot('01-decimal-before-filter.png');cell.click(button='right');p.get_by_role('menuitem',name=L('Filter to this value'),exact=True).click();p.wait_for_timeout(800);shot('02-decimal-equality-filter.png');count=view.get_by_role('grid').get_attribute('aria-rowcount')
  view.locator('.table-controls-trigger').click();dialog=p.get_by_role('dialog',name=L('Filter and sort'),exact=True);dialog.get_by_role('button',name=L('Reset table view'),exact=True).click();dialog.get_by_role('button',name=L('닫기'),exact=True).click();expect(view.get_by_role('grid')).to_have_attribute('aria-rowcount',str(len(values)+1));view.get_by_role('button',name=L('Header summary'),exact=True).click();hit=view.get_by_role('button',name=L('Filter distribution: {0}').replace('{0}','amount'),exact=True);expect(hit).to_be_visible(timeout=30000);shot('03-decimal-histogram.png');hist=p.request.post(url+'/api/datasets/'+source['id']+'/distribution',data={'column':'amount','mode':'first','row_limit':10000}).json();hit.focus();p.keyboard.press('Home');p.keyboard.press('Enter');p.wait_for_timeout(800);shot('04-decimal-bin-filter.png');header_count=int(view.get_by_role('grid').get_attribute('aria-rowcount'))-1
  if not probe:
   chips=view.locator('.table-condition-chip');expect(chips.filter(has_text='≈')).to_have_count(2);assert hist['bins'][0].get('filter_lower',str(hist['bins'][0]['lower'])) in (chips.first.get_attribute('title') or '')
  view.locator('.table-column-filter').first.click();dialog=p.get_by_role('dialog',name=L('Filter and sort'),exact=True);select_value(dialog.get_by_label(L('Filter condition'),exact=True),'gt');dialog.get_by_label(L('Filter value'),exact=True).fill('100000000000000000');dialog.get_by_role('button',name=L('Add filter'),exact=True).click();dialog.get_by_role('button',name=L('닫기'),exact=True).click();expect(view.get_by_role('grid')).to_have_attribute('aria-rowcount','1');empty=view.locator('.virtual-table-empty');expect(empty).to_be_visible();in_view=empty.evaluate('(node)=>{const a=node.getBoundingClientRect(),b=node.closest(".table-scroll").getBoundingClientRect();return a.top>=b.top&&a.bottom<=b.bottom}');shot('05-empty-filter.png')
  outcome={'gui_preview_exact':True,'empty_message_in_viewport':in_view,'histogram_first_count':hist['bins'][0]['count'],'header_filtered_rows':header_count,'wire_values':[row['amount'] for row in rows],'preview_values':[row['amount'] for row in source['preview']],'exact_filter_rows':exact['total_rows'],'ui_filtered_rows':int(count)-1};(out/'decimal-result.json').write_text(json.dumps(outcome,indent=2)+'\n')
  if not probe:assert outcome['wire_values']==values and outcome['preview_values']==values and outcome['exact_filter_rows']==1 and outcome['ui_filtered_rows']==1 and outcome['header_filtered_rows']==outcome['histogram_first_count'] and outcome['empty_message_in_viewport'],outcome
  assert not errors,errors;browser.close()


def local_sql_probe(url,out):
 import duckdb
 labels=json.loads((fixture.ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'precise.duckdb'
  with duckdb.connect(str(path)) as conn:
   conn.execute('CREATE TABLE sales(id BIGINT,amount DECIMAL(38,20),label VARCHAR)');conn.execute('INSERT INTO sales VALUES (?,?,?),(?,?,?)',[9007199254740993,Decimal('0.10000000000000000002'),'item 00',9007199254740992,Decimal('0.10000000000000000001'),'item 01']);conn.executemany('INSERT INTO sales VALUES (?,NULL,?)',[(9007199254740994+i,f'item {i+2:02d}') for i in range(73)])
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=browser.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda error:errors.append(str(error)))
   uploaded=p.request.post(url+'/api/admin/connections/files',multipart={'alias':'exact_preview','kind':'duckdb','file':{'name':path.name,'mimeType':'application/octet-stream','buffer':path.read_bytes()}});assert uploaded.ok,uploaded.text()
   p.goto(url+'/?view=work',wait_until='networkidle');navigation_item(p,'데이터 관리').click();p.get_by_role('button',name='가져오기 / 연결',exact=True).click();select_value(p.get_by_role('combobox',name='등록된 연결',exact=True),'exact_preview');p.get_by_role('textbox',name='SQL',exact=True).fill('SELECT id,amount,label FROM main.sales ORDER BY CASE WHEN id=9007199254740993 THEN 0 WHEN id=9007199254740992 THEN 1 ELSE 2 END,id');p.get_by_role('button',name='SQL 테스트',exact=True).click();panel=p.locator('.modeler-preview');grid=panel.get_by_role('grid');first_id=panel.locator('[data-cell-row="0"][data-cell-column="0"]');amount=panel.locator('[data-cell-row="0"][data-cell-column="1"]');expect(first_id).to_have_text('9007199254740993',timeout=30000);expect(amount).to_have_text('0.10000000000000000002')
   panel.get_by_role('button',name=L('Sort by {0}').replace('{0}','amount'),exact=True).click();expect(first_id).to_have_text('9007199254740992');expect(amount).to_have_text('0.10000000000000000001');amount.click(button='right');p.get_by_role('menuitem',name=L('Greater than this value'),exact=True).click();expect(grid).to_have_attribute('aria-rowcount','2');expect(first_id).to_have_text('9007199254740993');expect(amount).to_have_text('0.10000000000000000002');panel.scroll_into_view_if_needed();p.screenshot(path=str(out/'06-exact-local-sql-preview.png'))
   panel.locator('.table-controls-trigger').click();dialog=p.get_by_role('dialog',name=L('Filter and sort'),exact=True);expect(dialog).to_be_visible();box=dialog.bounding_box();assert box and box['x']>=0 and box['y']>=0 and box['x']+box['width']<=1500 and box['y']+box['height']<=1050;p.screenshot(path=str(out/'08-nested-filter-dialog.png'));dialog.press('Escape');expect(dialog).to_have_count(0);expect(p.locator('.management-drawer')).to_be_visible();expect(panel.locator('.table-controls-trigger')).to_be_focused();panel.locator('.table-controls-trigger').click();dialog.get_by_role('button',name=L('Reset table view'),exact=True).click();dialog.get_by_role('button',name=L('닫기'),exact=True).click();panel.get_by_role('button',name=L('Sort by {0}').replace('{0}','id'),exact=True).click();expect(first_id).to_have_text('9007199254740992');panel.locator('[data-cell-row="1"][data-cell-column="0"]').click(button='right');p.get_by_role('menuitem',name=L('Filter to this value'),exact=True).click();expect(grid).to_have_attribute('aria-rowcount','2');expect(first_id).to_have_text('9007199254740993');p.screenshot(path=str(out/'07-exact-local-integer-preview.png'))
   panel.locator('.table-controls-trigger').click();dialog.get_by_role('button',name=L('Reset table view'),exact=True).click();dialog.get_by_role('button',name=L('닫기'),exact=True).click();panel.get_by_role('button',name=L('Header summary'),exact=True).click();more=panel.get_by_role('button',name=L('More distribution: {0}').replace('{0}','label'),exact=True);expect(more).to_be_visible();more.click();category=p.get_by_role('dialog',name=L('Category distribution: {0}').replace('{0}','label'),exact=True);expect(category).to_be_visible();expect(category.locator('.category-distribution-body')).to_have_attribute('aria-busy','false');p.screenshot(path=str(out/'09-nested-category-dialog.png'));box=category.bounding_box();assert box and box['x']>=0 and box['y']>=0 and box['x']+box['width']<=1500 and box['y']+box['height']<=1050;category.press('Escape');expect(category).to_have_count(0);expect(p.locator('.management-drawer')).to_be_visible();expect(more).to_be_focused();more.click();category.get_by_role('button',name=L('닫기'),exact=True).click();expect(category).to_have_count(0);expect(more).to_be_focused();assert not errors,errors;browser.close()
 (out/'local-preview-result.json').write_text(json.dumps({'actual_uploaded_duckdb':True,'decimal_exact_sort_and_range':True,'bigint_exact_sort_and_cell_equality':True})+'\n')


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--round',type=int,required=True);parser.add_argument('--probe',action='store_true');parser.add_argument('--decimal-only',action='store_true');parser.add_argument('--engine',choices=['polars','duckdb'],default='polars');parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
 fixture.DIST=Path('/tmp/audit36-mining-dist');os.environ['DATA_VIZ_EXECUTION_ENGINE']=args.engine;os.environ.setdefault('PRISM_CONNECTOR_ENCRYPTION_KEY',Fernet.generate_key().decode())
 with fixture.server(args.output) as url:
  if not args.decimal_only:
   tool('table_interactions_acceptance',url,args.output,['--output',str(args.output/'table')])
   tool('header_brush_acceptance',url,args.output,['--output',str(args.output/'header')])
  decimal_probe(url,args.output,args.probe,args.round)
  if args.round>=7:local_sql_probe(url,args.output)
 (args.output/'result.json').write_text(json.dumps({'domain':6,'round':args.round,'engine':args.engine,'base_real_api_ui':not args.decimal_only})+'\n')
 print(f'PASS 06 round {args.round}: '+('decimal probe only' if args.decimal_only else 'actual table, sort, filter, virtual viewport, header summary, brush, dashboard and decimal checks'))
if __name__=='__main__':main()
