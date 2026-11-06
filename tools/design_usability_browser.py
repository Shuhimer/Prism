"""Regression checks for settings hierarchy, modal scrolling and search recovery.

Run after ui_layout_browser.py against the same disposable local API.
"""
import argparse, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--url',required=True)
parser.add_argument('--output',default='/tmp/prism-design-usability')
args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
 page=browser.new_page(viewport={'width':1440,'height':1000},locale='ko-KR')
 page.add_init_script("localStorage.setItem('prism.language','ko')")
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(args.url.rstrip('/')+'/?view=work&board=design-audit')
 expect(page.locator('.hierarchical-navigation')).to_be_visible()
 navigation_item(page,'데이터 관리').click()
 search=page.locator('.management-filters input[type=search]')
 search.fill('no-such-dataset-design-audit')
 expect(page.get_by_text('조건에 맞는 데이터셋이 없습니다.',exact=True)).to_be_visible()
 page.get_by_role('button',name='필터 초기화',exact=True).click()
 expect(search).to_have_value('')
 expect(page.locator('.management-asset').first).to_be_visible()
 page.screenshot(path=str(out/'01-management.png'))
 original=page.evaluate('document.documentElement.style.overflow')
 page.get_by_role('button',name='설정 열기',exact=True).click()
 expect(page.locator('html')).to_have_css('overflow','hidden')
 page.locator('.settings-nav-group').get_by_role('button',name='화면·분석 설정',exact=True).click()
 expect(page.locator('.settings-content h3').first).to_have_text('화면·분석 설정')
 search=page.get_by_role('searchbox',name='설정 검색',exact=True)
 search.fill('nonexistent-setting')
 expect(page.get_by_text('일치하는 설정이 없습니다.',exact=True)).to_be_visible()
 page.get_by_role('button',name='검색 지우기',exact=True).click()
 expect(search).to_have_value('')
 for width in [1440,390]:
  page.set_viewport_size({'width':width,'height':1000})
  page.locator('.settings-content').evaluate('(e)=>e.scrollTop=0')
  action=page.locator('.settings-preference-actions')
  rect=action.bounding_box();assert rect and rect['y']>=0 and rect['y']+rect['height']<=1000,rect
  assert page.locator('.settings-local-note').get_attribute('open') is None
  page.locator('.settings-local-note summary').click()
  expect(page.locator('.settings-local-note p')).to_be_visible()
  page.locator('.settings-local-note summary').click()
  for theme in ['light','dark']:
   page.evaluate('(t)=>{document.documentElement.dataset.theme=t;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
   page.wait_for_timeout(450)
   page.screenshot(path=str(out/f'02-preferences-{theme}-{width}.png'))
  page.locator('.settings-content').evaluate('(e)=>e.scrollTop=e.scrollHeight')
  expect(page.get_by_text('성능 진단',exact=True)).to_be_visible()
 page.get_by_role('button',name='설정 닫기',exact=True).click()
 assert page.evaluate('document.documentElement.style.overflow')==original
 assert not errors,errors
 (out/'result.json').write_text(json.dumps({'search_recovery':True,'modal_scroll_restored':True,'preference_actions_visible':[1440,390],'errors':errors},indent=2))
 browser.close()
 print('PASS: search recovery, settings hierarchy, responsive save action, modal scroll restoration')
