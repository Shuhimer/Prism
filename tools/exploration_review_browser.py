"""Real exploration API/UI acceptance on disposable data; never uses user data.

Pass --extended to also verify scope defaults, header brushing and typed tables.
"""
import io
import os
import subprocess
import sys
import json
import datetime
from decimal import Decimal
from playwright.sync_api import sync_playwright,expect
import polars as pl
import agent_questions_browser as harness
from browser_navigation import navigation_item

RUN_EXTENDED=False


def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
  page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR')
  errors=[];requests=[]
  page.on('pageerror',lambda error:errors.append(str(error)))
  page.on('request',lambda r:requests.append({'path':r.url.split('/api/')[-1],'body':r.post_data_json}) if r.method=='POST' and r.url.endswith(('/query','/distribution')) else None)
  labels=json.loads((harness.ROOT/'frontend/src/locales/ko.json').read_text())
  def label(key):return labels.get(key,key)
  me=page.request.get(url+'/api/me').json();me['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  assert page.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  n=2400
  data={'amount':[Decimal(i*113)/100 if i%7 else None for i in range(n)],'category':[f'Category {i%75:02}' for i in range(n)],'recorded_at':[datetime.datetime(2026,1,1)+datetime.timedelta(hours=i) for i in range(n)],'empty':[None]*n,'constant':[7]*n,'binary':[b'a' if i%2 else None for i in range(n)],**{f'feature_{i:03}':[None if j%(i+3)==0 else j%(i+7) for j in range(n)] for i in range(294)}}
  buf=io.BytesIO();pl.DataFrame(data).write_parquet(buf)
  r=page.request.post(url+'/api/datasets',multipart={'file':{'name':'Explorer acceptance.parquet','mimeType':'application/octet-stream','buffer':buf.getvalue()}},timeout=120000);assert r.ok,r.text()
  dataset=r.json();identifier=dataset['id']
  def ready_table():expect(page.locator('.dataset-viewport[aria-busy=false]')).to_be_visible(timeout=30000)
  def tab(name):page.get_by_role('tab',name=name,exact=True).click()
  def shot(name):
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'Page overflow'
   page.screenshot(path=str(out/name))
  def distributions():return [r for r in requests if r['path'].endswith('/distribution')]
  def select(name):
   search=page.locator('.distribution-column-search input').first;search.fill(name)
   page.locator('.distribution-column-card').filter(has=page.locator('strong').get_by_text(name,exact=True)).click()
   expect(page.locator('.distribution-detail h3')).to_have_text(name)
  def loaded():expect(page.locator('.explorer-results[aria-busy=false]')).to_be_visible(timeout=30000)
  try:
   page.goto(url+'/?view=work');page.locator('#library-data-tab').click();page.locator('.dataset-list button').filter(has_text='Explorer acceptance').click();navigation_item(page,'데이터 탐색').click();ready_table()
   assert not distributions(),'Header summaries must start disabled'
   grid=page.get_by_role('grid').first
   assert int(grid.get_attribute('aria-colcount'))==301
   assert page.get_by_role('gridcell').count()<500
   # Headers sort directly; a second column adds priority without opening settings.
   amount=page.get_by_role('columnheader').filter(has=page.get_by_role('button',name=label('Sort by {0}').replace('{0}','amount'),exact=True))
   amount.get_by_role('button',name=label('Sort by {0}').replace('{0}','amount'),exact=True).click();expect(amount).to_have_attribute('aria-sort','ascending');ready_table();assert page.get_by_role('dialog').count()==0
   page.get_by_role('button',name=label('Sort by {0}').replace('{0}','category'),exact=True).click();ready_table()
   assert len([r for r in requests if r['path'].endswith('/query')][-1]['body']['sort'])==2
   shot('01-table-sort.png')
   # Right-click numeric cell applies a typed server filter.
   cell=page.locator('td[data-cell-column="0"]').filter(has_text='1.13').first
   if not cell.count():cell=page.locator('td[data-cell-column="0"]').first
   cell.click(button='right');page.get_by_role('menuitem',name=label('Greater than this value'),exact=True).click();ready_table()
   assert [r for r in requests if r['path'].endswith('/query')][-1]['body']['table_filters'][-1]['operator']=='gt'
   shot('02-table-filter.png')
   page.get_by_role('button',name=label('Header summary'),exact=True).click();expect(page.locator('.header-summary-plot').first).to_be_visible(timeout=30000);expect(page.locator('.header-summary-loading')).to_have_count(0,timeout=30000)
   shot('03-header-summary.png')
   # Metadata is served from the dataset, without another source query.
   before=len(requests);tab('기술 통계');search=page.get_by_role('searchbox',name=label('Search columns'),exact=True);search.fill('amount')
   expect(page.get_by_role('gridcell').filter(has_text='amount')).to_have_count(1)
   expect(page.get_by_role('button',name=label('Sort by {0}').replace('{0}',label('Median')),exact=True)).to_have_count(1)
   expect(page.get_by_role('button',name=label('Sort by {0}').replace('{0}',label('Standard deviation')),exact=True)).to_have_count(1)
   shot('04-cached-statistics.png');assert len(requests)==before
   tab('컬럼 정보');expect(search).to_have_value('')
   search.fill('no-column-matches-this');panel=page.locator('.data-exploration [role=tabpanel]')
   expect(panel.locator('.exploration-empty [role=status]')).to_have_text(label('No matching columns.'))
   tab('기술 통계');expect(search).to_have_value('amount')
   tab('컬럼 정보');panel.get_by_role('button',name=label('Clear search')).click()
   expect(search).to_have_value('');expect(search).to_be_focused()
   search.fill('TIMESTAMP');expect(page.get_by_role('gridcell').filter(has_text='recorded_at')).to_have_count(1);shot('05-schema-search.png')
   # Arrow keys switch tabs with correct selected state.
   distribution_start=len(distributions())
   page.get_by_role('tab',name='컬럼 정보',exact=True).press('ArrowLeft');expect(page.get_by_role('tab',name='분포',exact=True)).to_have_attribute('aria-selected','true')
   expect(page.locator('.distribution-detail .explorer-histogram')).to_be_visible(timeout=30000);loaded()
   amount_requests=[r for r in distributions()[distribution_start:] if r['body']['column']=='amount']
   assert len(amount_requests)==1
   assert len({r['body']['column'] for r in distributions()[distribution_start:]})<12,'Hidden schema was eagerly requested'
   page.locator('.distribution-browser-list input[type=search]').fill('');shot('06-numeric-light.png')
   # Search/type filters, no-result recovery, and source-order final column keyboard navigation.
   search=page.locator('.distribution-browser-list input[type=search]');search.fill('not_a_column');expect(page.get_by_text(label('No matching columns.'),exact=True)).to_be_visible();page.get_by_role('button',name=label('Clear filters'),exact=True).click()
   page.locator('.distribution-column-card').first.press('End');expect(page.locator('.distribution-detail h3')).to_have_text('feature_293');loaded();expect(page.locator('.distribution-column-card[aria-pressed=true]')).to_be_focused()
   assert page.locator('.distribution-column-card').count()<15
   select('empty');loaded();expect(page.get_by_text(label('No valid values are available for this distribution.'),exact=True).last).to_be_visible();shot('07-empty.png')
   select('constant');loaded();expect(page.locator('.distribution-detail .explorer-bin')).to_have_count(1)
   select('binary');loaded();expect(page.get_by_text(label('Distributions require scalar values. Prepare binary or nested columns as text or numbers first.'),exact=True)).to_be_visible();shot('08-binary-guidance.png')
   # Changing scope is explicit, validated, and preserves the old coverage until Apply.
   select('category');loaded()
   scope=page.get_by_role('combobox',name=label('Distribution scope'),exact=True);scope.select_option('first')
   count=page.get_by_role('spinbutton',name=label('Number of rows'),exact=True);count.fill('0');expect(page.locator('.distribution-scope-error')).to_be_visible();expect(page.locator('.distribution-scope-controls button[type=submit]')).to_be_disabled();count.fill('200')
   expect(page.locator('.explorer-coverage')).to_contain_text('2,400 / 2,400');page.locator('.distribution-scope-controls button[type=submit]').click();expect(page.locator('.explorer-coverage')).to_contain_text('200 / 2,400',timeout=30000)
   shot('09-category-first.png')
   more=page.get_by_role('button',name=label('More distribution: {0}').replace('{0}','category'),exact=True);more.click()
   dialog=page.get_by_role('dialog');expect(dialog.locator('li')).to_have_count(50,timeout=30000);expect(dialog.locator('.category-distribution-search')).to_contain_text(label('First N rows'))
   assert dialog.get_by_role('checkbox').count()==0,'Exploration popup is read-only'
   shot('10-category-popup.png')
   dialog.get_by_role('button',name=label('Next category page'),exact=True).click();expect(dialog.locator('li')).to_have_count(25,timeout=30000)
   dialog.get_by_role('searchbox').fill('Category 74');expect(dialog.locator('li')).to_have_count(1,timeout=30000)
   dialog.press('Escape');expect(dialog).to_have_count(0);expect(more).to_be_focused()
   # A failed selected distribution is retried explicitly without losing the selected column.
   failed=[]
   # 500 avoids the intentional transient-capacity retry policy.
   def fail(route):
    if route.request.post_data_json.get('column')=='feature_290' and not failed:failed.append(True);route.fulfill(status=500,json={'detail':'fixture read failure'})
    else:route.continue_()
   page.route('**/api/datasets/*/distribution',fail);select('feature_290');expect(page.locator('.explorer-results').get_by_role('button',name='다시 시도',exact=True)).to_be_visible(timeout=30000);shot('11-retry.png')
   page.locator('.explorer-results').get_by_role('button',name='다시 시도',exact=True).click();loaded();expect(page.locator('.distribution-detail .explorer-histogram')).to_be_visible();page.unroute('**/api/datasets/*/distribution',fail)
   select('amount');loaded();page.locator('.distribution-browser-list input[type=search]').fill('')
   for theme in ['light','dark']:
    for width in [1600,780,390]:
     page.set_viewport_size({'width':width,'height':1100});page.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;document.documentElement.style.colorScheme=theme}',theme)
     page.evaluate("window.scrollTo({top:0,behavior:'instant'})");page.wait_for_timeout(150)
     shot(f'12-distribution-{theme}-{width}.png')
     if width==390:
      page.locator('.distribution-detail').scroll_into_view_if_needed();shot(f'12-detail-{theme}-390.png')
      page.get_by_role('button',name=label('Back to columns'),exact=True).click();expect(page.locator('.distribution-browser-list input[type=search]')).to_be_focused()
   # Exploration leads to immutable automatic/manual correction tools.
   page.set_viewport_size({'width':1600,'height':1100});page.evaluate("document.documentElement.dataset.theme='light'")
   page.get_by_role('button',name=label('Manage source and column types'),exact=True).click()
   page.get_by_role('button',name=label('Create corrected dataset'),exact=True).click()
   page.get_by_role('button',name=label('Auto-correct types'),exact=True).click()
   correction=page.get_by_role('dialog',name=label('Auto-correct types'),exact=True)
   correction.get_by_role('button',name=label('Preview type changes'),exact=True).click()
   expect(correction.get_by_role('grid',name=label('Type changes'),exact=True)).to_be_visible(timeout=60000);shot('13-auto-type-preview.png')
   correction.get_by_role('button',name=label('닫기'),exact=True).click()
   page.get_by_role('button',name=label('Change column type'),exact=True).click()
   correction=page.get_by_role('dialog',name=label('Change column type'),exact=True)
   correction.get_by_role('combobox',name=label('Column'),exact=True).fill('recorded_at')
   page.get_by_role('option',name='recorded_at · TIMESTAMP',exact=True).click()
   correction.get_by_role('combobox',name=label('Target type'),exact=True).select_option('date')
   correction.get_by_role('textbox',name=label('New dataset name'),exact=True).fill('Explorer corrected dates')
   correction.get_by_role('button',name=label('Preview type changes'),exact=True).click()
   expect(correction.get_by_role('grid',name=label('Type changes'),exact=True)).to_contain_text('DATE',timeout=60000);shot('14-manual-type-preview.png')
   correction.get_by_role('button',name=label('Save corrected dataset'),exact=True).click();expect(correction).to_have_count(0,timeout=60000)
   corrected=next(d for d in page.request.get(url+'/api/datasets').json() if d['name']=='Explorer corrected dates')
   original=page.request.get(url+'/api/datasets/'+identifier).json()
   assert next(c for c in original['columns'] if c['name']=='recorded_at')['dtype']=='TIMESTAMP'
   child=page.request.get(url+'/api/datasets/'+corrected['id']).json()
   assert next(c for c in child['columns'] if c['name']=='recorded_at')['dtype']=='DATE'
   assert corrected['lineage']['parents'][0]['id']==identifier
   text_file='Explorer categories only.csv'
   uploaded=page.request.post(url+'/api/datasets',multipart={'file':{'name':text_file,'mimeType':'text/csv','buffer':b'region,channel\nNorth,web\nSouth,phone\n'}})
   assert uploaded.ok,uploaded.text()
   page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
   page.locator('.dataset-list button').filter(has_text=text_file).click()
   navigation_item(page,'데이터 탐색').click();tab('기술 통계')
   panel=page.locator('.data-exploration [role=tabpanel]')
   expect(panel.get_by_text(label('This dataset has no numeric columns to summarize.'),exact=True)).to_be_visible()
   panel.get_by_role('button',name=label('View distributions')).click()
   expect(page.get_by_role('tab',name='분포',exact=True)).to_have_attribute('aria-selected','true')
   assert not errors,errors
   (out/'result.json').write_text(json.dumps({'rows':n,'columns':300,'lazy_unique_columns':len({r['body']['column'] for r in distributions()}),'source_order_keyboard':True,'decimal_distribution':True,'scope_validation':True,'category_paging_search':True,'popup_preserves_first_basis':True,'explicit_retry':True,'metadata_no_source_queries':True,'typed_cell_filter':True,'header_multi_sort':True,'auto_type_preview':True,'manual_type_roundtrip':True,'source_unchanged':True,'responsive_widths':[1600,780,390],'page_errors':errors},indent=2)+'\n')
   print('PASS: 300 columns; lazy distribution, decimal, cached metadata, table sorting/filtering, keyboard, scope, category paging/search, retry, light/dark responsive')
  except Exception:
   page.screenshot(path=str(out/'failure.png'),full_page=True);raise
  finally:browser.close()
 if RUN_EXTENDED:
  for tool in ['distribution_scope_browser.py','header_brush_acceptance.py','table_interactions_acceptance.py']:
   subprocess.run([sys.executable,str(harness.ROOT/'tools'/tool),'--url',url,'--output',str(out/tool.removesuffix('.py'))],env={**os.environ,'PRISM_CHROMIUM_PATH':'/usr/bin/chromium'},check=True)

if __name__=='__main__':
 if '--extended' in sys.argv:RUN_EXTENDED=True;sys.argv.remove('--extended')
 harness.run_browser=run;harness.main()
