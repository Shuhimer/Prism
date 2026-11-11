"""Data-management layout, drawer keyboard behavior and SQL registration on a seeded QA server."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--output',required=True);args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));base=args.url
 profile=page.request.get(base+'/api/me').json();original=profile['preferences'].copy()
 def prefs(**values):
  profile=page.request.get(base+'/api/me').json();profile['preferences'].update(values);assert page.request.patch(base+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 prefs(language='ko',theme='light',navigation_position='left')
 page.goto(base+'?view=work');navigation_item(page,'데이터 관리').click();expect(page.locator('.management-asset').first).to_be_visible();page.locator('.management-asset').first.click()
 expect(page.locator('.management-detail>h3')).to_be_visible();assert page.locator('.management-asset').first.bounding_box()['y']<500
 expect(page.locator('.management-technical')).not_to_have_attribute('open','')
 page.screenshot(path=str(out/'01-inventory-light.png'))
 opener=page.get_by_role('button',name='가져오기 / 연결',exact=True);opener.click();dialog=page.get_by_role('dialog',name='가져오기 / 연결',exact=True);expect(dialog).to_be_visible();expect(dialog.get_by_role('combobox',name='등록된 연결',exact=True)).to_be_visible()
 page.keyboard.press('Escape');expect(dialog).to_have_count(0);expect(opener).to_be_focused()
 opener.click();dialog.get_by_label('결과 데이터셋 이름',exact=True).fill('디자인 검증 SQL 데이터셋');page.keyboard.press('Escape');expect(dialog.get_by_role('button',name='계속 입력',exact=True)).to_be_visible();dialog.get_by_role('button',name='계속 입력',exact=True).click()
 connection=next(c for c in page.request.get(base+'/api/connectors').json() if c['kind']=='sqlite')
 select=dialog.get_by_role('combobox',name='등록된 연결',exact=True)
 if select.evaluate('(e)=>e.tagName')=='SELECT':select.select_option(connection['name'])
 else:select.fill(connection['name']);page.get_by_role('option',name=connection['name']+' · SQLITE',exact=True).click()
 dialog.get_by_role('textbox',name='SQL',exact=True).fill('SELECT * FROM '+connection['tables'][0]);dialog.get_by_role('button',name='SQL 테스트',exact=True).click();expect(dialog.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_enabled(timeout=30000)
 page.screenshot(path=str(out/'02-sql-drawer.png'))
 dialog.get_by_role('button',name='등록 내용 확인',exact=True).click();page.get_by_role('dialog',name='등록 내용 확인',exact=True).get_by_role('button',name='확정하여 등록',exact=True).click();expect(dialog.get_by_role('button',name='생성 데이터셋 확인',exact=True)).to_be_visible(timeout=30000);dialog.get_by_role('button',name='생성 데이터셋 확인',exact=True).click();expect(dialog).to_have_count(0);expect(page.locator('.management-detail>h3')).to_have_text('디자인 검증 SQL 데이터셋')
 page.get_by_text('갱신 상태 및 이력',exact=True).click();expect(page.get_by_text('정기 예약 없음 · 파일 교체 시 자동 반영',exact=True)).to_be_visible();page.get_by_text('갱신 상태 및 이력',exact=True).click()
 page.set_viewport_size({'width':390,'height':844});page.get_by_role('button',name='데이터 목록으로',exact=True).click();expect(page.locator('.management-asset').first).to_be_visible();assert page.locator('.management-asset').first.bounding_box()['y']<700;assert not page.evaluate('document.documentElement.scrollWidth>innerWidth');page.screenshot(path=str(out/'03-mobile-list.png'))
 page.locator('.management-asset').first.click();expect(page.locator('.management-detail')).to_be_visible();expect(page.locator('.management-catalog')).to_be_hidden();page.screenshot(path=str(out/'04-mobile-detail.png'))
 page.get_by_role('button',name='데이터 목록으로',exact=True).click();expect(page.locator('.management-asset').first).to_be_focused()
 page.set_viewport_size({'width':1440,'height':1000});prefs(theme='dark');page.reload();navigation_item(page,'데이터 관리').click();expect(page.locator('.management-asset').first).to_be_enabled(timeout=30000);expect(page.locator('.management-detail>h3')).to_be_visible();page.wait_for_timeout(500);page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");page.screenshot(path=str(out/'05-inventory-dark.png'))
 prefs(**original);assert not errors,errors;b.close();print(json.dumps({'passed':True,'screenshots':str(out),'page_errors':errors}))
