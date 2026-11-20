"""Disposable acceptance: exclusive navigation placement, keyboard and hidden-library access."""
import argparse, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/navigation-ui');args=parser.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1680,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def preferences(**values):
  profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(values)
  response=page.request.patch(args.url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']});assert response.ok,response.text()
 preferences(language='ko',theme='light',default_page='builder')
 response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'2026 판매 실적.csv','mimeType':'text/csv','buffer':('month,region,category,revenue,orders\n'+''.join(f'2026-{i%12+1:02d}-01,{["서울","부산","대전","인천"][i%4]},{["플랫폼","분석","지원"][i%3]},{10000+i%750*10},{1+i%20}\n' for i in range(4800))).encode()}});assert response.ok,response.text();dataset=response.json()['id']
 # Delay the first personal-profile response. Navigation must not be interactive
 # under a provisional page/layout that saved preferences will replace.
 preferences(navigation_position='top',show_library=True,default_page='builder')
 profile_payload=page.request.get(args.url+'/api/me').json()
 held_profile=[]
 def hold_initial_profile(route):
  if route.request.method=='GET' and not held_profile:
   held_profile.append(route);page.evaluate('window.__prismProfileHeld = true')
  else:route.continue_()
 page.route('**/api/me',hold_initial_profile)
 page.add_init_script('window.__prismProfileHeld = false')
 with page.expect_request(lambda request:request.method=='GET' and request.url.rstrip('/').endswith('/api/me')):
  page.goto(args.url+'?view=work',wait_until='domcontentloaded')
 page.wait_for_function('window.__prismProfileHeld === true')
 assert held_profile,'Expected the browser profile request to be held'
 expect(page.locator('.hierarchical-navigation')).to_have_count(0)
 held_profile[0].fulfill(status=200,json=profile_payload)
 page.unroute('**/api/me',hold_initial_profile)
 expect(page.locator('.navigation-top')).to_be_visible()
 expect(page.get_by_role('heading',name='차트 빌더',exact=True)).to_be_visible()
 ready_root=page.locator('.navigation-top').get_by_role('button',name='데이터',exact=True)
 ready_root.focus();ready_root.press('ArrowDown')
 expect(page.locator('#workspace-navigation-popup button').first).to_be_focused()
 page.wait_for_timeout(250)
 expect(page.locator('#workspace-navigation-popup')).to_be_visible()
 for position in ['left','top']:
  for visible in [True,False]:
   preferences(navigation_position=position,show_library=visible)
   page.goto(args.url+'?view=work')
   expect(page.locator('.hierarchical-navigation')).to_have_count(1)
   expect(page.locator('.navigation-'+position)).to_be_visible()
   expect(page.locator('.navigation-'+('top' if position=='left' else 'left'))).to_have_count(0)
   expect(page.locator('.sidebar-library')).to_have_count(1 if visible else 0)
   if visible:
    expect(page.locator('.sidebar-library .upload-sidebar')).to_have_count(0)
    expect(page.locator('.sidebar-library .library-toolbar button')).to_have_count(0)
   if position=='top':expect(page.locator('.sidebar-bottom')).to_have_count(0)
   expect(page.get_by_role('button',name='데이터 탐색',exact=True)).to_have_count(0)
   root=page.locator('.hierarchical-navigation').get_by_role('button',name='데이터',exact=True)
   root.hover();expect(page.get_by_role('button',name='데이터 탐색',exact=True)).to_be_visible()
   root.focus();root.press('ArrowRight' if position=='top' else 'ArrowDown')
   adjacent=page.locator('.hierarchical-navigation').get_by_role('button',name='시각화',exact=True)
   expect(adjacent).to_be_focused()
   adjacent.press('Home');expect(root).to_be_focused()
   root.press('ArrowDown' if position=='top' else 'ArrowRight')
   expect(page.locator('#workspace-navigation-popup button').first).to_be_focused()
   page.mouse.move(1600,1000);page.wait_for_timeout(250)
   expect(page.locator('#workspace-navigation-popup')).to_be_visible()
   page.keyboard.press('End');expect(page.get_by_role('button',name='데이터 관계 모델',exact=True)).to_be_focused()
   page.keyboard.press('Escape');expect(root).to_be_focused();expect(page.locator('#workspace-navigation-popup')).to_have_count(0)
   root.click();expect(page.locator('#workspace-navigation-popup')).to_be_visible()
   root.click();expect(page.locator('#workspace-navigation-popup')).to_have_count(0)
   root.click();page.get_by_role('button',name='데이터 탐색',exact=True).click()
   expect(page.locator('.hierarchical-navigation button.active')).to_have_text('데이터')
   if not visible:
    expect(page.locator('.workspace-resource-picker').get_by_role('combobox')).to_be_visible()
   expect(page.get_by_text('서울',exact=True).first).to_be_visible()
   root.hover();page.screenshot(path=str(out/f'{position}-library-{visible}.png'))
   page.reload();expect(page.locator('.navigation-'+position)).to_be_visible();expect(page.locator('.sidebar-library')).to_have_count(1 if visible else 0)
 # Hidden library is recoverable with a single edge-handle click, without settings.
 page.locator('.library-edge-handle').click()
 expect(page.locator('.sidebar-library')).to_be_visible()
 page.locator('.sidebar-library .library-toggle').click()
 expect(page.locator('.sidebar-library')).to_have_count(0)
 expect(page.locator('.library-edge-handle')).to_be_visible()
 page.reload();expect(page.locator('.library-edge-handle')).to_be_visible()
 # Small screens still expose all four categories without horizontal document scrolling.
 preferences(navigation_position='top',show_library=False)
 page.set_viewport_size({'width':390,'height':844});page.reload()
 expect(page.locator('.navigation-top')).to_be_visible()
 assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'mobile horizontal overflow'
 page.locator('.navigation-top').get_by_role('button',name='분석',exact=True).click()
 box=page.locator('#workspace-navigation-popup').bounding_box();assert box and box['x']>=0 and box['x']+box['width']<=390
 page.keyboard.press('Escape')
 page.locator('.library-edge-handle').click();expect(page.locator('.sidebar-library')).to_be_visible()
 expect(page.locator('.hierarchical-navigation')).to_have_count(1)
 page.screenshot(path=str(out/'mobile-top.png'))
 page.set_viewport_size({'width':1680,'height':1100})
 page.get_by_role('button',name='설정 열기',exact=True).click();dialog=page.get_by_role('dialog',name='설정',exact=True)
 dialog.get_by_role('button',name='화면·분석 설정',exact=True).click();dialog.get_by_role('combobox',name='메뉴 위치',exact=True).select_option('left')
 dialog.get_by_role('checkbox',name='데이터셋·대시보드 목록 표시',exact=True).uncheck()
 save=dialog.get_by_role('button',name='변경사항 저장',exact=True)
 close_settings=dialog.get_by_role('button',name='설정 닫기',exact=True)
 save.click();close_settings.focus();expect(page.locator('.navigation-left')).to_have_count(1)
 expect(dialog.locator('.settings-success')).to_be_visible()
 # Saving the preference must keep focus in the settings dialog instead of
 # redirecting to the hidden library or its edge handle.
 expect(close_settings).to_be_focused()
 close_settings.click();expect(page.locator('.sidebar-library')).to_have_count(0)
 expect(page.get_by_role('button',name='설정 열기',exact=True)).to_be_focused()
 expect(page.locator('.library-edge-handle')).to_be_visible()
 assert page.request.get(args.url+'/api/me').json()['preferences']['navigation_position']=='left'
 # Explicit show/hide moves focus into the library and back to its edge handle.
 edge=page.locator('.library-edge-handle')
 edge.click();expect(page.locator('.sidebar-library')).to_be_visible()
 expect(page.locator('.sidebar-library input[type=search]')).to_be_focused()
 page.locator('.sidebar-library .library-toggle').click()
 expect(page.locator('.sidebar-library')).to_have_count(0)
 expect(edge).to_be_focused()
 # Search regression uses disposable local records and the accessible
 # dialog/listbox contract, not implementation class names.
 from workspace_search_browser import check_workspace_search
 check_workspace_search(page,args.url)
 assert not errors,errors
 browser.close();print('PASS: exclusive top/left, independent library, persisted profile, hover/click/keyboard menus, hidden-library selection, mobile bounds')
