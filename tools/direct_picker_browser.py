"""One-click chart/model switching, visible discovery and responsive picker checks."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
out=Path('docs/images/direct-picker');out.mkdir(exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 p=b.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 me=p.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,theme='light');p.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']})
 r=p.request.post(args.url+'/api/datasets',multipart={'file':{'name':'picker.csv','mimeType':'text/csv','buffer':b'group,x,y\na,1,2\nb,2,3\na,3,5\nb,4,6\n'}});assert r.ok
 p.goto(args.url+'/?view=work');navigation_item(p,'차트 빌더').click()
 picker=p.locator('.method-picker:visible');expect(picker.locator('.picker-grid')).to_be_visible();assert picker.locator('summary').count()==0
 buttons=picker.locator('.picker-grid button');assert buttons.count()>20
 buttons.filter(has_text='산점도').first.click();expect(picker.locator('.picker-selected')).to_contain_text('산점도');expect(picker.locator('.picker-grid')).to_be_visible()
 expect(p.locator('.builder-layout .chart-canvas canvas').first).to_be_visible(timeout=30000)
 p.screenshot(path=str(out/'01-charts.png'))
 navigation_item(p,'기술통계·분포').click();expect(picker.locator('.picker-grid')).to_be_visible()
 picker.get_by_role('searchbox').fill('normality');expect(picker.locator('.picker-grid button')).to_have_count(1)
 picker.locator('.picker-grid button').click();expect(picker.locator('.picker-selected')).to_contain_text('정규성')
 picker.get_by_role('searchbox').fill('no-such-method');expect(picker.locator('.picker-empty')).to_be_visible()
 picker.get_by_role('button',name='검색·분류 초기화',exact=True).click();expect(picker.locator('.picker-grid')).to_be_visible()
 for width in [1440,780,390]:
  p.set_viewport_size({'width':width,'height':1000});p.wait_for_timeout(300)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  expect(picker.locator('.picker-selected')).to_contain_text('정규성')
  p.screenshot(path=str(out/f'02-analysis-{width}.png'))
 assert not errors,errors
 b.close();print('PASS: visible catalog, one-click selection retained, search/reset, 1440/780/390 layout')
