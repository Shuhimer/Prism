import json
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
parser=argparse.ArgumentParser(description='Profile/settings QA against a disposable local API; changes its local profile.')
parser.add_argument('--url',default='http://127.0.0.1:18084')
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(locale='ko-KR',viewport={'width':1440,'height':1000})
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(args.url)
 page.get_by_role('button',name='설정 열기',exact=True).click()
 dialog=page.get_by_role('dialog',name='설정',exact=True)
 expected_name='데이터 분석가 QA' if dialog.get_by_label('표시 이름',exact=True).input_value()=='데이터 분석가' else '데이터 분석가'
 dialog.get_by_label('표시 이름',exact=True).fill(expected_name)
 dialog.get_by_role('button',name='변경사항 저장').click()
 dialog.get_by_text('설정을 저장했습니다.',exact=True).wait_for()
 for theme in ['dark','light']:
  response=page.request.get(args.url+'/api/me').json()
  response['preferences'].update(theme=theme,timezone='UTC',default_page='data')
  assert page.request.patch(args.url+'/api/me',data={k:response[k] for k in ['display_name','preferences','revision']}).ok
  page.reload()
  page.get_by_role('button',name='설정 열기',exact=True).click()
  dialog.get_by_label('표시 이름',exact=True).wait_for()
  assert dialog.get_by_label('표시 이름',exact=True).input_value()==expected_name
  assert page.locator('html').get_attribute('data-theme')==theme
  assert dialog.evaluate('(e)=>e.contains(document.activeElement)')
  page.screenshot(path=str(root/f'docs/images/settings-profile-{theme}.png'))
  dialog.get_by_role('button',name='계정 관리',exact=True).click()
  dialog.get_by_text('내 계정',exact=True).wait_for()
  dialog.get_by_role('button',name='연결·실행 환경',exact=True).click()
  dialog.get_by_text('격리 Python',exact=True).wait_for()
  dialog.get_by_role('button',name='화면·분석 설정',exact=True).click()
  page.screenshot(path=f'/tmp/settings-preferences-{theme}.png')
  page.keyboard.press('Escape')
  assert page.get_by_role('dialog').count()==0
  assert page.get_by_role('button',name='설정 열기',exact=True).evaluate('(e)=>e===document.activeElement')
 page.set_viewport_size({'width':390,'height':844})
 page.get_by_role('button',name='설정 열기',exact=True).click()
 dialog.get_by_role('button',name='화면·분석 설정',exact=True).click()
 assert dialog.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
 assert page.locator('.settings-content').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
 page.screenshot(path='/tmp/settings-mobile.png')
 assert not errors,errors
 print(json.dumps({'result':'pass','backend':'real local API','themes':2,'mobile':390,'errors':errors}))
 b.close()
