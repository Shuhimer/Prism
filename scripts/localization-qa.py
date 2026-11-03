"""Browser checks against a disposable local workspace; saves its profile preferences."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright
parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18085');parser.add_argument('--languages',nargs='+');args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
langs=args.languages or ['ko','en','ja','zh-CN','de','es','fr','pt','ru','ar','hi','it']
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=browser.new_page(locale='ko-KR',timezone_id='America/New_York',viewport={'width':1440,'height':1000})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 profile=page.request.get(args.url+'/api/me').json()
 profile['preferences'].update(language='ko',timezone='default',default_page='builder')
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 uploaded=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'설정.csv','mimeType':'text/csv','buffer':'설정,대시보드\n원본,10\n데이터,20\n'.encode()}})
 assert uploaded.ok
 page.goto(args.url)
 page.get_by_label('차트 제목',exact=True).fill('대시보드 — user draft')
 page.wait_for_function("localStorage.getItem('prism.timezone')==='America/New_York'")
 page.get_by_role('button',name='설정 열기',exact=True).click()
 page.get_by_role('button',name='화면·분석 설정',exact=True).click()
 for language in langs:
  # Select by stable value after preceding live translation, preserving the dialog.
  select=page.locator('select').filter(has=page.locator('option[value="zh-CN"]'))
  if language=='ko':continue
  select.select_option(language)
  page.locator('.settings-actions button[type="submit"], .settings-content form button.primary').first.click()
  page.wait_for_function('(lang)=>document.documentElement.lang===lang',arg=language)
  assert page.get_by_role('dialog').count()==1
  assert page.locator('html').get_attribute('dir')==('rtl' if language=='ar' else 'ltr')
  assert page.evaluate("localStorage.getItem('prism.timezone')")=='America/New_York'
  assert page.locator('.settings-content').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1'),language
  page.set_viewport_size({'width':390,'height':844})
  assert page.get_by_role('dialog').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1'),language
  assert page.locator('.settings-content').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1'),language
  page.set_viewport_size({'width':1440,'height':1000})
  if language in ['ko','en','ar','ja']:page.screenshot(path=f'/tmp/prism-locale-{language}.png')
 page.keyboard.press('Escape')
 assert page.locator('input').evaluate_all("els=>els.some(e=>e.value==='대시보드 — user draft')")
 assert page.get_by_text('설정.csv',exact=True).count()>0
 assert not errors,errors
 # Simulate a failed language download: English must keep the UI usable.
 profile=page.request.get(args.url+'/api/me').json();profile['preferences']['language']='ja'
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 fallback=browser.new_page(locale='ja-JP',timezone_id='Asia/Tokyo')
 fallback.on('pageerror',lambda e:errors.append(str(e)))
 fallback.route('**/ja-*.js',lambda route:route.abort())
 fallback.goto(args.url)
 fallback.get_by_role('button',name='Open settings',exact=True).click()
 assert fallback.locator('html').get_attribute('lang')=='ja'
 assert fallback.get_by_role('dialog',name='Settings',exact=True).count()==1
 assert not errors,errors
 browser.close()
print(f'{len(langs)} locales: system time zone, live switching, English fallback, RTL and responsive layouts passed')
