"""Run after ui_layout_browser.py on the same disposable API."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--board',default='design-audit');parser.add_argument('--output',default='/tmp/prism-layout-interactions');args=parser.parse_args();Path(args.output).mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 p=b.new_page(viewport={'width':1440,'height':1000},locale='ko-KR');p.add_init_script("localStorage.setItem('prism.language',JSON.stringify({user:'ko',workspace:{language:'system',revision:0}}));")
 errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(args.url.rstrip('/')+'/?view=work&board='+args.board)
 expect(p.locator('.canvas-item')).to_have_count(9)
 fit=p.get_by_role('button',name='가로폭 맞춤',exact=True);expect(fit).to_have_attribute('aria-pressed','true')
 def bounds_ok():
  p.wait_for_timeout(250)
  assert p.locator('.canvas-stage').evaluate('(stage)=>{const s=stage.getBoundingClientRect();return [...stage.querySelectorAll(".canvas-item")].every(e=>{const r=e.getBoundingClientRect();return r.left>=s.left-1&&r.right<=s.right+1})}')
 bounds_ok()
 p.get_by_role('button',name='AI 에이전트',exact=True).click();bounds_ok()
 p.get_by_role('button',name='에이전트 닫기',exact=True).click();bounds_ok()
 p.get_by_role('button',name='확대',exact=True).click();expect(fit).to_have_attribute('aria-pressed','false')
 transform=p.locator('.canvas-world').first.get_attribute('style')
 p.set_viewport_size({'width':1280,'height':1000});p.wait_for_timeout(300)
 assert p.locator('.canvas-world').first.get_attribute('style')==transform
 fit.click();bounds_ok()
 # Check graph zoom and container-dependent stacking at tablet width.
 navigation_item(p,'데이터 전처리').click();p.set_viewport_size({'width':780,'height':1000})
 expect(p.locator('.dag-card')).to_be_visible();p.wait_for_timeout(500)
 assert p.locator('.react-flow__viewport').evaluate('(el)=>new DOMMatrix(getComputedStyle(el).transform).a<=1.01')
 palette=p.locator('.preparation-palette').bounding_box();canvas=p.locator('.dag-canvas').bounding_box()
 assert canvas['y']>=palette['y']+palette['height']-1
 p.screenshot(path=str(Path(args.output)/'preparation-tablet.png'))
 # Every explorer tab has a functioning surface.
 navigation_item(p,'데이터 탐색').click()
 for name in ['데이터','분포','컬럼 정보','기술 통계']:
  p.locator('main .segmented').get_by_role('button',name=name,exact=True).click();p.wait_for_timeout(300)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 assert not errors,errors
 b.close();print('PASS: default fit, agent resize, manual zoom preservation, graph scale/stacking, explorer tabs.')
