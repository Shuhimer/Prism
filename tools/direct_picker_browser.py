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
 r=p.request.post(args.url+'/api/datasets',multipart={'file':{'name':'picker.csv','mimeType':'text/csv','buffer':('group,x,y\n'+''.join(f'{i%4},{i%100},{100+i%100*2+i%17}\n' for i in range(2400))).encode()}});assert r.ok
 p.goto(args.url+'/?view=work');navigation_item(p,'차트 빌더').click()
 gallery=p.locator('.chart-gallery');expect(gallery.locator('.chart-gallery-grid')).to_be_visible()
 buttons=gallery.locator('.chart-gallery-grid button');assert buttons.count()==34
 preview=p.locator('.chart-preview');top=preview.bounding_box()['y']
 gallery.get_by_role('button',name='산점도',exact=True).click()
 expect(gallery.get_by_role('button',name='산점도',exact=True)).to_have_attribute('aria-pressed','true')
 expect(p.locator('.builder-layout .chart-canvas canvas').first).to_be_visible(timeout=30000)
 assert abs(preview.bounding_box()['y']-top)<1
 gallery.get_by_role('group',name='목적별 분류',exact=True).get_by_role('button',name='관계',exact=True).click()
 assert buttons.count()==7
 assert abs(preview.bounding_box()['y']-top)<1
 gallery.get_by_role('searchbox').fill('no-such-chart')
 expect(gallery.get_by_role('status')).to_be_visible()
 gallery.get_by_role('button',name='검색·분류 초기화',exact=True).click()
 expect(buttons).to_have_count(34)
 gallery.get_by_role('button',name='선',exact=True).focus();p.keyboard.press('Enter')
 expect(gallery.get_by_role('button',name='선',exact=True)).to_have_attribute('aria-pressed','true')
 expect(p.locator('.builder-layout .chart-canvas canvas').first).to_be_visible(timeout=30000)
 p.screenshot(path=str(out/'01-charts.png'))
 for width in [780,390]:
  p.set_viewport_size({'width':width,'height':1000});p.wait_for_timeout(300)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  assert preview.bounding_box()['y']<gallery.bounding_box()['y']
  p.screenshot(path=str(out/f'01-charts-{width}.png'))
 p.set_viewport_size({'width':1440,'height':1000})
 p.get_by_role('button',name='다크 테마',exact=True).click();p.wait_for_timeout(350)
 p.screenshot(path=str(out/'01-charts-dark.png'))
 p.get_by_role('button',name='다크 테마',exact=True).click()
 navigation_item(p,'기술통계·분포').click();picker=p.locator('.method-picker:visible');expect(picker.locator('.picker-grid')).to_be_visible()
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
