"""Actual report export formats, native print readiness and export lifecycle checks."""
import io,json
from pathlib import Path
import polars as pl
from PIL import Image
from playwright.sync_api import sync_playwright,expect

def track_print(page):
 # Use an outer function: an assignment expression returns the assigned function,
 # which Playwright evaluate would itself invoke while installing the recorder.
 page.evaluate("() => {window.auditPrint=null;window.print=()=>{window.auditPrint={loading:document.querySelectorAll('#dashboard-export .loading,#dashboard-export [aria-busy=true]').length,errors:document.querySelectorAll('#dashboard-export [role=alert]').length};};}")

def run(url,out,n,probe=False):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1600,'height':1050});errors=[];downloads=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('download',lambda d:downloads.append(d))
  p.goto(url+'/?board=toolbar-qa');expect(p.locator('.chart-canvas')).to_have_count(8,timeout=30000);expect(p.locator('#dashboard-export .loading')).to_have_count(0,timeout=30000)
  def export(label):
   p.get_by_role('button',name='내보내기',exact=True).click()
   with p.expect_download() as download:p.get_by_role('button',name=label,exact=True).click()
   path=out/download.value.suggested_filename;download.value.save_as(path);return path
  settings=export('대시보드 설정 JSON');definition=json.loads(settings.read_text());assert definition['version']==1 and len(definition['widgets'])==9
  expected=2400
  for label,kind in [('CSV','csv'),('JSON','json'),('PARQUET','parquet'),('Excel (.xlsx)','xlsx')]:
   path=export(label)
   if kind=='csv':count=pl.read_csv(path).height
   elif kind=='json':count=len(json.loads(path.read_text()))
   elif kind=='parquet':count=pl.read_parquet(path).height
   else:
    import openpyxl
    workbook=openpyxl.load_workbook(path,read_only=True);count=sum(1 for _ in workbook.active.rows)-1;workbook.close()
   assert count==expected,(kind,count)
  # The native print callback records the actual UI state at invocation.
  held=[];blocking=[True]
  def hold(route):
   if blocking[0]:held.append(route)
   else:route.continue_()
  p.route('**/chart',hold);p.reload()
  for _ in range(120):
   if held:break
   p.wait_for_timeout(50)
  assert held;expect(p.locator('#dashboard-export .loading')).not_to_have_count(0)
  track_print(p)
  p.get_by_role('button',name='내보내기',exact=True).click();p.get_by_role('button',name='인쇄 / PDF 저장',exact=True).click();p.wait_for_timeout(350)
  premature=p.evaluate('window.auditPrint||null');(out/'print-before-ready.json').write_text(json.dumps({'snapshot':premature},indent=2));p.screenshot(path=str(out/'print-pending.png'))
  if probe:
   assert premature and premature['loading']>0,premature
   p.pdf(path=str(out/'print-pending.pdf'),print_background=True)
  else:assert premature is None,premature
  blocking[0]=False
  for route in held:
   try:route.fulfill(response=route.fetch())
   except Exception:pass # Superseded requests may be aborted while later requests remain held.
  if not probe:p.wait_for_function('window.auditPrint&&window.auditPrint.loading===0');assert p.evaluate('window.auditPrint.errors')==0
  p.unroute('**/chart',hold);expect(p.locator('#dashboard-export .loading')).to_have_count(0,timeout=30000)
  p.pdf(path=str(out/'report.pdf'),print_background=True)
  if n>=2 and not probe:
   failed=[False]
   def fail_chart(route):
    if not failed[0]:failed[0]=True;route.fulfill(status=503,json={'detail':'Temporary print widget failure'})
    else:route.continue_()
   p.route('**/chart',fail_chart);p.reload();expect(p.locator('#dashboard-export [role=alert]').first).to_be_visible(timeout=30000)
   track_print(p)
   p.get_by_role('button',name='내보내기',exact=True).click();p.get_by_role('button',name='인쇄 / PDF 저장',exact=True).click();expect(p.locator('.toast')).to_contain_text('위젯 오류');expect(p.locator('.toast')).to_have_attribute('data-tone','warning');assert p.evaluate('window.auditPrint') is None;p.screenshot(path=str(out/'print-error-blocked.png'));p.unroute('**/chart',fail_chart)
   p.locator('.dashboard-widget').filter(has=p.locator('[role=alert]')).get_by_role('button',name='다시 시도',exact=True).click();expect(p.locator('#dashboard-export [role=alert]')).to_have_count(0);expect(p.locator('.chart-canvas')).to_have_count(8)
   p.get_by_role('button',name='내보내기',exact=True).click();p.get_by_role('button',name='인쇄 / PDF 저장',exact=True).click();p.wait_for_function('window.auditPrint&&window.auditPrint.loading===0');assert p.evaluate('window.auditPrint.errors')==0
  # Read-only projection changes layout only, preserving the saved board.
  before=next(board for board in p.request.get(url+'/api/dashboards').json() if board['id']=='toolbar-qa')
  p.get_by_role('button',name='보고 보기',exact=True).click();expect(p.locator('.dashboard-toolbar-compact')).to_have_count(0)
  for theme,width in [('light',1600),('dark',390)]:
   p.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);p.set_viewport_size({'width':width,'height':1050});p.wait_for_timeout(350);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/f'report-export-{theme}.png'))
  after=next(board for board in p.request.get(url+'/api/dashboards').json() if board['id']=='toolbar-qa');assert before==after
  # Exact Excel sheet bound is known from metadata and must be visible before starting.
  buffer=io.BytesIO();pl.DataFrame({'value':pl.int_range(0,1048576,eager=True)}).write_parquet(buffer)
  response=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Excel boundary.parquet','mimeType':'application/octet-stream','buffer':buffer.getvalue()}});assert response.ok,response.text();assert response.json()['rows']==1048576
  p.set_viewport_size({'width':1600,'height':1050});p.reload();expect(p.locator('.chart-canvas')).to_have_count(8,timeout=30000)
  p.get_by_role('button',name='내보내기',exact=True).click();excel=p.get_by_role('button',name='Excel (.xlsx)',exact=True)
  enabled=excel.is_enabled();status=None
  if probe:
   assert enabled
   excel.click();p.wait_for_timeout(350)
   # Anchor downloads do not reliably emit a page response event on HTTP errors.
   # Check the same real endpoint directly, while recording the visible UI state.
   status=p.request.get(url+'/api/datasets/'+response.json()['id']+'/export?format=xlsx').status;assert status==422
  else:
   expect(excel).to_be_disabled();assert excel.get_attribute('title');expect(p.locator('.export-source')).to_have_text('Excel boundary.parquet')
  (out/'excel-boundary.json').write_text(json.dumps({'rows':1048576,'button_enabled':enabled,'status':status,'notices':p.locator('.toast').all_text_contents()},ensure_ascii=False,indent=2));p.screenshot(path=str(out/'excel-boundary.png'))
  if n>=3 and not probe:
   # Synthetic metadata exercises the UI shape guard without claiming a 16k-column ingest.
   dataset_id=response.json()['id']
   def wide_metadata(route):
    original=route.fetch();data=original.json();template=data['columns'][0];data['rows']=2;data['columns']=[{**template,'name':'column_'+str(i)} for i in range(16385)];route.fulfill(response=original,json=data)
   p.route('**/api/datasets/'+dataset_id,wide_metadata);p.reload();expect(p.locator('.chart-canvas')).to_have_count(8,timeout=30000);p.get_by_role('button',name='내보내기',exact=True).click();wide=p.get_by_role('button',name='Excel (.xlsx)',exact=True);expect(wide).to_be_disabled();assert '16,384' in wide.get_attribute('title');p.screenshot(path=str(out/'excel-column-boundary.png'));(out/'excel-column-boundary.json').write_text(json.dumps({'synthetic_metadata':True,'columns':16385,'rows':2,'xlsx_enabled':False})+'\n');p.unroute('**/api/datasets/'+dataset_id,wide_metadata)
  assert not errors,errors;(out/'report-export.json').write_text(json.dumps({'round':n,'rows_per_format':expected,'formats':['csv','json','parquet','xlsx'],'configuration_widgets':9,'print_when_loading':bool(premature),'report_did_not_save':True,'page_errors':errors},indent=2));b.close()
