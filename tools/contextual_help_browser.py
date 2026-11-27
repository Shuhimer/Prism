"""Exercise contextual help and capture changed screens against a disposable local API.
Seed with ui_layout_browser.py; no external model, mail or production catalog is used.
"""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_help import verify_help
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
ko=json.loads(Path('frontend/src/locales/ko.json').read_text());L=lambda text:ko.get(text,text)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
 context=browser.new_context(locale='ko-KR',has_touch=True,viewport={'width':1440,'height':1000})
 page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
 page.goto(args.url+'/?view=work',wait_until='networkidle')
 page.evaluate("document.documentElement.dataset.theme='light'")
 def snap(name):
  page.wait_for_timeout(200)
  expect(page.locator('.dashboard-widget .loading')).to_have_count(0,timeout=30000)
  page.screenshot(path=str(args.output/(name+'.png')))
  print('Captured',name,flush=True)
 def nav(name):
  assert navigation_item(page,name).aria_snapshot();navigation_item(page,name).click()
  page.wait_for_timeout(250)
 # Existing filters/sort/summary stay available; idle table has no standalone help row.
 nav('데이터 탐색');expect(page.locator('.table-controls-toolbar .help-tip-trigger')).to_be_visible()
 expect(page.locator('.dataset-viewport .chart-caption')).to_have_count(0)
 snap('explorer')
 verify_help(page, '화면 안내', '분포와 결측값', args.output, 'page', outside='.page-intro h1')
 page_help=page.locator('.page-intro .help-tip-trigger')
 page_help.click()
 page.keyboard.press('Tab')
 expect(page.get_by_role('tooltip')).to_have_count(0)
 nav('대시보드 빌더');expect(page.locator('.dashboard-links')).to_be_visible()
 snap('dashboard')
 verify_help(page,L('Interactive filters'),'AND',args.output,'dashboard',outside='.canvas-controls')
 # One tooltip at a time, including switching from a keyboard-focused trigger.
 page.get_by_role('button',name='설정 열기',exact=True).click()
 page.locator('.settings-nav-group').get_by_role('button',name='AI 모델 설정',exact=True).click()
 snap('ai-models-light')
 verify_help(page,L('Maximum context window'),'1M',args.output,'context-window',outside='.agent-models-heading h2')
 expect(page.locator('.settings-dialog')).to_be_visible()
 first=page.get_by_role('button',name=L('Reasoning effort')+' · 도움말',exact=True)
 second=page.get_by_role('button',name=L('Maximum context window')+' · 도움말',exact=True)
 first.focus();expect(page.get_by_role('tooltip')).to_be_visible();second.hover()
 expect(page.get_by_role('tooltip')).to_have_count(1);expect(first).to_have_attribute('aria-expanded','false')
 page.keyboard.press('Escape');expect(page.locator('.settings-dialog')).to_be_visible()
 for theme in ['light','dark']:
  page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
  second.scroll_into_view_if_needed();snap('ai-response-'+theme)
 page.get_by_role('button',name='설정 닫기',exact=True).click()
 nav('차트 빌더')
 help_button=page.get_by_role('button',name=L('Dashboard placement')+' · 도움말',exact=True)
 help_button.scroll_into_view_if_needed();snap('builder-placement')
 verify_help(page,L('Dashboard placement'),'미배치',args.output,'placement',outside='.config-panel input:visible')
 nav(L('Regression models'))
 page.get_by_role('button',name=L('Predictors')+' · 도움말',exact=True).scroll_into_view_if_needed()
 snap('analysis-prediction')
 nav(L('Cluster analysis'))
 verify_help(page,L('Input preprocessing'),L('Standardizes features and excludes missing rows. Row counts and parameters appear in results.'),args.output,'analysis',outside='.config-panel input:visible')
 nav('데이터 전처리')
 page.get_by_role('button',name='결합 (Join)',exact=True).click()
 snap('join')
 verify_help(page,L('Join behavior'),'NULL',args.output,'join',outside='.modeler-settings input:visible')
 assert not errors,errors
 (args.output/'result.json').write_text(json.dumps({'keyboard_focus_escape':True,'hover':True,'pinned_click_outside':True,'touch_width':390,'popup_bounds':True,'parent_dialog_preserved':True,'single_help_at_a_time':True,'table_toolbar_help':True,'browser_errors':errors},ensure_ascii=False,indent=2)+'\n')
 browser.close()
print('PASS: contextual help keyboard, hover, touch, modal isolation, bounds and changed-screen captures.')
