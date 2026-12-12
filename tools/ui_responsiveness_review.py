"""Measure a real 300-column UI at 4x CPU throttling and verify retained settings.

Uses a disposable local API, synthetic data, and no route mocks. Wall-clock
edit-to-frame timings are indicative; setOption and request counts are exact.
"""
import sys,json,time,csv,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chart_analysis_review.runtime import Review,chromium
from chart_analysis_followup_review.helpers import open_dataset
from browser_navigation import navigation_item
from playwright.sync_api import sync_playwright,expect
import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--dist',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--expect-optimized',action='store_true')
args=parser.parse_args();dist=args.dist.resolve();out=args.output.resolve()
r=Review(0,dist,out);r.report['review']='ui-responsiveness'
with r.server() as url,r.client(url) as client:
 r.profile(client)
 buf=io.StringIO();w=csv.writer(buf);w.writerow(['category']+[f'feature_{i:03}' for i in range(299)])
 for row in range(1000):w.writerow(['ABC'[row%3]]+[(row*(i+1))%10007 for i in range(299)])
 r.upload(client,'Wide UI performance.csv',buf.getvalue().encode())
 with sync_playwright() as pw:
  browser,page=chromium(pw,r);requests=[]
  page.on('request',lambda req:requests.append(req.url.split('/api/')[-1]) if '/api/' in req.url else None)
  cdp=page.context.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
  open_dataset(page,url,'Wide UI performance.csv');navigation_item(page,'Chart builder').click()
  catalog=page.get_by_role('button',name='All types',exact=True)
  expect(catalog).to_have_attribute('aria-expanded','false')
  catalog.click()
  expect(page.locator('.chart-gallery-grid button')).to_have_count(47)
  choices=page.locator('.chart-gallery-grid button')
  chosen=page.locator('.chart-gallery-grid button[aria-pressed="true"]')
  chosen.focus()
  for key in ('ArrowRight','ArrowDown','End'):
   page.keyboard.press(key)
  expect(choices.last).to_be_focused()
  expect(choices.first).to_have_attribute('aria-pressed','true')
  page.keyboard.press('Home')
  expect(choices.first).to_be_focused()
  expect(page.locator('.chart-gallery-grid button[tabindex="0"]')).to_have_count(1)
  choices.first.press('Escape')
  expect(catalog).to_be_focused()
  expect(catalog).to_have_attribute('aria-expanded','false')
  assert not page.locator('.chart-gallery-grid :focus').count()
  page.wait_for_timeout(1000)
  r.report['hidden_analysis_nodes']=page.locator('.analysis-layout').count()
  r.report['analysis_requests_before_visit']=[x for x in requests if 'analysis' in x or 'feature-recommend' in x]
  r.report['initial_dom_nodes']=page.locator('*').count()
  r.report['first_chart_choices']=page.locator('.chart-gallery-shortcuts button').all_text_contents()
  title=page.locator('.config-section label').filter(has_text='Chart title').locator('input')
  # Measure edit-to-next-frame wall latency on an identical throttled browser.
  page.evaluate('''() => { const el=document.querySelector('.chart-canvas'); if(!el)return;const key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));for(let f=el[key];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const chart=h.memoizedState?.current;if(chart?.getDom?.()===el&&chart.setOption){window.__chart=chart;window.__submissions=0;const original=chart.setOption;chart.setOption=function(...args){window.__submissions++;return original.apply(this,args)};return}}}''')
  values=[]
  for i in range(12):
   start=time.perf_counter();title.fill('Performance title '+str(i));page.evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))');values.append(round((time.perf_counter()-start)*1000,2))
  r.report['title_edit_next_frame_ms']=values
  r.report['title_chart_submissions']=page.evaluate('window.__submissions ?? null')
  if args.expect_optimized:
   page.locator('.advanced-settings > summary').click()
   page.locator('.color-swatches button').nth(1).click()
   page.wait_for_function('window.__submissions>0')
   r.report['color_chart_submissions']=page.evaluate('window.__submissions')
   r.check('Color edits still submit a fresh chart option')
   page.locator('.advanced-settings > summary').click()
  r.capture(page,'builder.png')
  navigation_item(page,'Descriptive statistics & distributions').click()
  expect(page.locator('.analysis-layout')).to_be_visible()
  r.check('All 47 chart choices remain available and analysis opens successfully')
  r.report['first_analysis_methods']=page.locator('.picker-options button').all_text_contents()[:6]
  r.capture(page,'analysis.png')
  page.locator('.picker-search input').fill('ecdf')
  expect(page.locator('.picker-options button')).to_have_count(1)
  page.locator('.picker-options button').click()
  navigation_item(page,'Chart builder').click()
  expect(page.locator('.chart-gallery-shortcuts')).to_be_visible()
  title.fill('Changed while analysis is hidden')
  navigation_item(page,'Descriptive statistics & distributions').click()
  expect(page.locator('.analysis-layout')).to_be_visible()
  expect(page.locator('.picker-options button[aria-pressed=true]')).to_contain_text('ECDF')
  expect(page.locator('.picker-search input')).to_have_value('ecdf')
  r.check('Analysis selection and search survive navigation and edits on another screen')
  if args.expect_optimized:
   assert r.report['hidden_analysis_nodes']==0,r.report
   assert r.report['title_chart_submissions']==0,r.report
   assert r.report['analysis_requests_before_visit']==['analysis-runs/catalog?view=navigation'],r.report
   r.check('No unvisited analysis tree, no hidden analysis preflight/history requests, no chart resubmission for 12 title edits')
  browser.close()
r.finish();print(f'UI responsiveness checks passed; report: {out / "browser-report.json"}')
