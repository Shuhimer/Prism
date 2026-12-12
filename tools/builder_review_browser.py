"""Disposable chart builder UX and request lifecycle regression checks.

Uses the existing isolated server harness; no external model or user data needed.
"""
import io,json,shutil,re
from datetime import datetime,timedelta
import polars as pl
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
from browser_inputs import select_value
from browser_navigation import navigation_item

ROOT=harness.ROOT
LABELS=json.loads((ROOT/'frontend/src/locales/ko.json').read_text())
L=lambda text:LABELS.get(text,text)
KINDS=['line','area','bar','horizontal','stacked','scatter','bubble','histogram','box','pie','donut','heatmap','radar','funnel','treemap','waterfall','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo']

def run_browser(url,provider,output,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':1600,'height':1080})
  errors=[];requests=[];page.on('pageerror',lambda error:errors.append(str(error)))
  page.on('request',lambda request:requests.append(request.post_data_json) if '/chart' in request.url and request.method=='POST' else None)
  profile=page.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False,theme='light')
  assert page.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
  n=1440
  frame=pl.DataFrame({'category':['Product A','Product B','Product C']*(n//3),'region':['East','West']*(n//2),'time':[datetime(2026,1,1)+timedelta(hours=i) for i in range(n)],'value':[float(i%17+1) for i in range(n)],'other':[float(i%13+1) for i in range(n)],'low':[0.0]*n,'high':[100.0]*n,'target':[50.0]*n,'longitude':[float(i%340-170) for i in range(n)],'latitude':[float(i%150-75) for i in range(n)]})
  # Wide data tests searchable role selection and compact virtual source preview.
  frame=frame.with_columns([pl.lit(float(i)).alias(f'feature_{i:03}') for i in range(290)])
  buffer=io.BytesIO();frame.write_parquet(buffer)
  response=page.request.post(url+'/api/datasets',multipart={'file':{'name':'Builder review.parquet','mimeType':'application/octet-stream','buffer':buffer.getvalue()}})
  assert response.ok,response.text()
  page.goto(url+'/?view=work');navigation_item(page,'차트 빌더').click()
  expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  before=len(requests)
  for key in ['Chart input guide','How to read this chart','Calculation basis']:
   tip=page.get_by_role('button',name=L(key)+' · '+L('Help'),exact=True)
   tip.focus();expect(page.get_by_role('tooltip')).to_be_visible();tip.press('Escape')
   expect(page.get_by_role('tooltip')).to_have_count(0)
  review=page.get_by_role('button',name=L('Recommended columns'),exact=True)
  review.click();expect(page.locator('.chart-mapping-body dl')).to_be_visible();review.click()
  expect(page.locator('.chart-mapping-body dl')).not_to_be_visible()
  expect(page.locator('.distribution-data .virtual-table-container')).to_have_count(0)
  assert len(requests)==before,'Chart help and column review recomputed source'

  # Apply requires no secondary review, and updates the actual request mapping.
  with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.post_data_json.get('x')=='time'):
   select_value(page.get_by_label(L('Category'),exact=True),'time')
  auto=page.get_by_role('button',name=L('Auto configure'),exact=True)
  expect(auto).to_be_enabled();expect(review).to_have_attribute('aria-expanded','false')
  with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.post_data_json.get('x')!='time') as restored:
   auto.click()
  assert restored.value.ok
  expect(page.locator('.chart-preview canvas').first).to_be_visible()
  title=page.locator('.config-panel').get_by_label('차트 제목',exact=True)
  before=len(requests);title.fill('Verified custom report title');page.wait_for_timeout(650)
  assert len(requests)==before,'Title edit recomputed source'
  page.locator('.advanced-settings > summary').click()
  page.get_by_label('사용자 지정 색상',exact=True).fill('#245ca6');page.wait_for_timeout(650)
  assert len(requests)==before,'Color edit recomputed source'
  select_value(page.get_by_label(L('Category label angle'),exact=True),'45')
  gridlines=page.get_by_role('checkbox',name=L('Show chart gridlines'),exact=True)
  gridlines.uncheck();page.wait_for_timeout(400)
  expect(page.get_by_role('checkbox',name=L('Show chart legend'),exact=True)).to_have_count(0)
  limits=page.locator('.chart-presentation-controls .analysis-axis-limits:not(.chart-reference-line)')
  limits.get_by_text(L('Axis limits'),exact=True).click()
  expect(limits.get_by_label(L('X-axis minimum'))).to_have_count(0)
  minimum=limits.get_by_label(L('Y-axis minimum'));maximum=limits.get_by_label(L('Y-axis maximum'))
  minimum.fill('10');maximum.fill('5');limits.get_by_role('button',name=L('Apply axis limits')).click()
  expect(limits.get_by_role('alert')).to_be_visible()
  maximum.fill('20');limits.get_by_role('button',name=L('Apply axis limits')).click()
  expect(limits.get_by_role('alert')).to_have_count(0);expect(maximum).to_have_value('20')
  limits.get_by_role('button',name=L('Reset axis limits')).click()
  expect(minimum).to_have_value('');expect(maximum).to_have_value('')
  reference=page.locator('.chart-reference-line')
  reference.locator('summary').click();reference.get_by_label(L('Reference value'),exact=False).fill('1200')
  reference.get_by_label(L('Label (optional)'),exact=True).fill('목표 매출')
  reference.get_by_role('button',name=L('Apply'),exact=True).click()
  expect(reference.locator('summary')).to_contain_text('1200')
  reference.get_by_role('button',name=L('Remove reference line')).click()
  expect(reference.get_by_label(L('Reference value'),exact=False)).to_have_value('')
  page.wait_for_timeout(450)
  assert len(requests)==before,'Chart presentation edited the data query'
  gridlines.check();select_value(page.get_by_label(L('Category label angle'),exact=True),'')

  filter_column=page.get_by_label(L('필터 열'),exact=True)
  select_value(filter_column,'region')
  with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.post_data_json.get('filter_value')=='East') as east:
   page.get_by_placeholder(L('비어 있으면 전체 데이터'),exact=True).fill('East')
  assert east.value.json()['source_rows']==n//2
  expect(page.locator('.chart-row-scope')).to_contain_text(L('Rows matching filters: {0} of {1}').replace('{0}','720').replace('{1}','1,440'))
  before_reset=len(requests)
  select_value(filter_column,'')
  expect(page.locator('.chart-caption')).not_to_contain_text(L('Rows matching filters: {0} of {1}').split('{0}')[0])
  expect(page.locator('.chart-preview canvas').first).to_be_visible()
  page.wait_for_timeout(400)
  assert len(requests)==before_reset,'Removing a filter refetched the previously loaded unfiltered preview'
  page.locator('.advanced-settings > summary').click()
  search=page.get_by_label(L('Search chart types'),exact=True)
  for kind in KINDS:
   search.fill(kind)
   button=page.locator(f'.chart-gallery-grid [data-chart-kind="{kind}"]')
   expect(button).to_be_visible()
   with page.expect_response(lambda response: response.url.endswith('/chart') and response.request.post_data_json.get('kind')==kind) as computed:
    button.click()
   assert computed.value.ok,(kind,computed.value.text())
   expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
   assert requests[-1]['kind']==kind,(kind,requests[-1]['kind'])
   assert page.locator('.inline-error').count()==0,kind
   expect(title).to_have_value('Verified custom report title')
   if kind=='scatter':
    with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.post_data_json.get('max_points')==12) as limited:
     page.get_by_label(L('Maximum displayed points'),exact=True).fill('12')
    assert len(limited.value.json()['data'])==12
    sample_label=re.compile(re.escape(L('Sampled points: {0}').replace('{0}','12')))
    expect(page.locator('.chart-preview .chart-canvas')).to_have_attribute('aria-label',sample_label)
    page.get_by_role('button',name=L('Multiple charts'),exact=True).click()
    expect(page.locator('.batch-chart-card .chart-canvas').first).to_have_attribute('aria-label',sample_label)
    page.get_by_role('button',name=L('Single chart'),exact=True).click()
    expect(page.locator('.chart-preview .chart-canvas')).to_have_attribute('aria-label',sample_label)
  page.locator('.chart-gallery-disclosure').click();before=len(requests)
  page.locator('.chart-gallery-grid button[aria-pressed=true]').click();page.wait_for_timeout(650)
  assert len(requests)==before,'Reselect reset mapping'
  # Validate conditional role controls and reject invalid settings before an API call.
  search.fill('calendar')
  page.locator('.chart-gallery-grid button').click()
  expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  zone=page.get_by_label(L('Time zone (IANA)'),exact=True)
  before=len(requests);zone.fill('Not/A_Zone');page.wait_for_timeout(650)
  assert len(requests)==before,'Invalid timezone reached the server'
  expect(page.locator('[data-chart-guide=calendar]')).to_be_visible()
  expect(page.locator('.chart-input-issues')).to_contain_text(L('Use a valid IANA time zone.'))
  expect(page.get_by_role('button',name='대시보드로 보내기',exact=True)).to_be_disabled()
  zone.fill('Asia/Seoul');expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  search.fill('line')
  page.locator('.chart-gallery-grid button').filter(has=page.get_by_text(L('선'),exact=True)).click()
  expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  select_value(page.get_by_label(L('Ordered column'),exact=True),'time')
  aggregation=page.get_by_label(L('Time aggregation'),exact=True)
  # Calendar defaults can already carry daily buckets into this line chart.
  # Exercise a distinct aggregation first, then verify the daily control and plot.
  with page.expect_response(lambda response: response.url.endswith('/chart') and response.request.post_data_json.get('time_unit')=='week'):
   select_value(aggregation,'week')
  select_value(aggregation,'day')
  expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  expect(page.get_by_label(L('Category order'),exact=True)).to_have_count(0)
  page.evaluate('window.scrollTo(0,0)')
  page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
  page.get_by_role('button',name='차트 내보내기',exact=True).click()
  with page.expect_download() as download:page.get_by_role('menuitem',name='PNG 이미지',exact=True).click()
  assert download.value.suggested_filename.endswith('.png')
  page.evaluate('window.scrollTo(0,0)')
  page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
  page.get_by_role('button',name='차트 내보내기',exact=True).click()
  with page.expect_download() as download:page.get_by_role('menuitem',name='SVG 벡터 이미지',exact=True).click()
  assert download.value.suggested_filename.endswith('.svg')
  page.evaluate('window.scrollTo(0,0)')
  for theme in ['light','dark']:
   page.evaluate('(theme)=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
   for width in [1600,780,390]:
    page.set_viewport_size({'width':width,'height':1080});page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(200)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(theme,width)
    page.screenshot(path=str(output/f'builder-{theme}-{width}.png'))
  page.set_viewport_size({'width':1600,'height':1080})
  page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
  expect(page.locator('.toast')).to_contain_text('미배치',timeout=10000)
  assert not errors,errors
  (output/'result.json').write_text(json.dumps({'status':'passed','chart_kinds':len(KINDS),'rows':n,'columns':frame.width,'presentation_requests':0,'screenshots':6,'input_preflight':True,'downloads':['png','svg'],'dashboard_send':True,'console_errors':errors},indent=2))
  browser.close();print('PASS: 34 builder kinds, stable title/color/reselection, wide schema and six responsive captures')

if __name__=='__main__':
 harness.run_browser=run_browser
 harness.main()
