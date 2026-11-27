"""Regression checks for settings hierarchy, modal scrolling and search recovery.

Run after ui_layout_browser.py against the same disposable local API.
"""
import argparse, json
from pathlib import Path
from urllib.parse import urlencode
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
 profile=page.request.get(args.url.rstrip('/')+'/api/me').json();workspace=profile.get('workspace') or 'local'
 work_query=urlencode({'view':'work','workspace':workspace,'board':'design-audit'})
 page.goto(args.url.rstrip('/')+'/?'+work_query)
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
 assert 'settings=profile' in page.url,page.url
 expect(page.locator('.settings-local-warning')).to_contain_text('로컬 모드에는 인증이 없습니다.')
 page.locator('.settings-local-warning').get_by_role('button',name='공유 배포 안내 · 도움말',exact=True).click()
 expect(page.get_by_role('tooltip')).to_contain_text('공유 배포에는 인증된 클러스터 모드를 사용하세요.')
 page.locator('.settings-nav-group').get_by_role('button',name='화면·분석 설정',exact=True).click()
 expect(page.locator('.settings-content h3').first).to_have_text('화면·분석 설정')
 assert 'settings=preferences' in page.url,page.url
 search=page.get_by_role('searchbox',name='설정 검색',exact=True)
 search.fill('기본 테마')
 expect(page.locator('.settings-nav-group').get_by_role('button',name='화면·분석 설정',exact=True)).to_be_visible()
 search.fill('')
 search.fill('nonexistent-setting')
 expect(page.get_by_text('일치하는 설정이 없습니다.',exact=True)).to_be_visible()
 page.get_by_role('button',name='검색 지우기',exact=True).click()
 expect(search).to_have_value('')
 for width in [1440,390]:
  page.set_viewport_size({'width':width,'height':1000})
  page.locator('.settings-content').evaluate('(e)=>e.scrollTop=0')
  action=page.locator('.settings-preference-actions')
  rect=action.bounding_box();assert rect and rect['y']>=0 and rect['y']+rect['height']<=1000,rect
  for theme in ['light','dark']:
   page.evaluate('(t)=>{document.documentElement.dataset.theme=t;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
   page.wait_for_timeout(450)
   page.screenshot(path=str(out/f'02-preferences-{theme}-{width}.png'))
  page.locator('.settings-content').evaluate('(e)=>e.scrollTop=e.scrollHeight')
  expect(page.get_by_text('성능 진단',exact=True)).to_be_visible()
 page.set_viewport_size({'width':1440,'height':1000})
 page.go_back()
 expect(page.locator('.settings-dialog')).to_have_count(0)
 assert 'settings=' not in page.url and f'workspace={workspace}' in page.url and 'board=design-audit' in page.url,page.url
 page.go_forward()
 expect(page.locator('.settings-dialog')).to_be_visible()
 expect(page.locator('.settings-content h3').first).to_have_text('화면·분석 설정')
 page.locator('.settings-nav-group').get_by_role('button',name='내 프로필',exact=True).click()
 display=page.get_by_label('표시 이름',exact=True)
 original_name=display.input_value()
 display.fill(original_name+' draft')
 page.go_back()
 confirm=page.get_by_role('alertdialog',name='저장하지 않은 설정')
 expect(confirm).to_be_visible()
 assert 'settings=profile' in page.url and f'workspace={workspace}' in page.url and 'board=design-audit' in page.url,page.url
 confirm.get_by_role('button',name='계속 편집',exact=True).click()
 expect(display).to_have_value(original_name+' draft')
 page.go_back()
 confirm=page.get_by_role('alertdialog',name='저장하지 않은 설정')
 expect(confirm).to_be_visible()
 confirm.get_by_role('button',name='변경사항 버리기',exact=True).click()
 expect(page.locator('.settings-dialog')).to_have_count(0)
 assert 'settings=' not in page.url and f'workspace={workspace}' in page.url and 'board=design-audit' in page.url,page.url
 page.go_forward()
 expect(page.locator('.settings-dialog')).to_be_visible()
 page.locator('.settings-nav-group').get_by_role('button',name='내 프로필',exact=True).click()
 display=page.get_by_label('표시 이름',exact=True)
 original_name=display.input_value()
 display.fill(original_name+' saved')
 page.get_by_role('button',name='변경사항 저장',exact=True).click()
 expect(page.get_by_role('status').filter(has_text='설정을 저장했습니다.')).to_be_visible()
 page.keyboard.press('Escape')
 expect(page.locator('.settings-dialog')).to_have_count(0)
 assert 'settings=' not in page.url and f'workspace={workspace}' in page.url and 'board=design-audit' in page.url,page.url
 saved=page.request.get(args.url.rstrip('/')+'/api/me').json()
 saved['display_name']=original_name
 assert page.request.patch(args.url.rstrip('/')+'/api/me',data={k:saved[k] for k in ['display_name','preferences','revision']}).ok
 direct_query=urlencode({'view':'work','workspace':workspace,'board':'design-audit','settings':'preferences'})
 page.goto(args.url.rstrip('/')+'/?'+direct_query)
 expect(page.locator('.settings-content h3').first).to_have_text('화면·분석 설정')
 page.get_by_role('button',name='설정 닫기',exact=True).click()
 expect(page.locator('.hierarchical-navigation')).to_be_visible()
 assert 'settings=' not in page.url and f'workspace={workspace}' in page.url and 'board=design-audit' in page.url,page.url
 malformed_query=urlencode({'view':'work','workspace':workspace,'board':'design-audit','settings':'bad-tab'})
 page.goto(args.url.rstrip('/')+'/?'+malformed_query)
 expect(page.locator('.settings-content h3').first).to_have_text('내 프로필')
 assert 'settings=profile' in page.url and f'workspace={workspace}' in page.url and 'board=design-audit' in page.url,page.url
 page.get_by_role('button',name='설정 닫기',exact=True).click()
 expect(page.locator('.hierarchical-navigation')).to_be_visible()
 page.get_by_role('button',name='설정 열기',exact=True).click()
 expect(page.locator('.settings-dialog')).to_be_visible()
 page.get_by_role('button',name='설정 닫기',exact=True).click()
 assert page.evaluate('document.documentElement.style.overflow')==original
 assert not errors,errors
 (out/'result.json').write_text(json.dumps({'search_recovery':True,'modal_scroll_restored':True,'preference_actions_visible':[1440,390],'errors':errors},indent=2))
 browser.close()
 print('PASS: search recovery, settings hierarchy, responsive save action, modal scroll restoration')
