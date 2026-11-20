"""Data-management layout, drawer keyboard behavior and SQL registration on a seeded QA server."""
import argparse,json,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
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
 registration=page.locator('.management-import-actions')
 for label in ['데이터 업로드','데이터 붙여넣기','가져오기 / 연결']:
  expect(registration.get_by_role('button',name=label,exact=True)).to_be_visible()
 expect(page.locator('.management-catalog').get_by_role('heading',name='데이터셋 목록')).to_be_visible()

 page.screenshot(path=str(out/'01-inventory-light.png'))
 # Exercise the actual drop handler, then clipboard focus, validation recovery and real registration.
 qa_id=uuid.uuid4().hex[:8]
 drop_filename=f'drop-ui-regression-{qa_id}.csv'
 paste_name=f'붙여넣기 UI 회귀 {qa_id}'
 page.locator('.management-import').evaluate("""zone=>{
  const data=new DataTransfer();data.items.add(new File(['month,revenue\\nJan,12\\nFeb,18\\n'],DROP_FILENAME,{type:'text/csv'}));
  zone.dispatchEvent(new DragEvent('dragenter',{bubbles:true,dataTransfer:data}));
  zone.dispatchEvent(new DragEvent('dragover',{bubbles:true,dataTransfer:data}));
  zone.dispatchEvent(new DragEvent('drop',{bubbles:true,dataTransfer:data}));
 }""".replace('DROP_FILENAME',json.dumps(drop_filename)))
 drop_asset=page.locator('.management-asset').filter(has_text=drop_filename)
 expect(drop_asset).to_be_visible(timeout=30000);expect(drop_asset).to_contain_text('2 행 · 2 컬럼')
 paste_opener=page.get_by_role('button',name='데이터 붙여넣기',exact=True);paste_opener.click()
 paste_dialog=page.get_by_role('dialog',name='데이터 붙여넣기',exact=True);expect(paste_dialog).to_be_visible()
 textarea=paste_dialog.locator('textarea');expect(textarea).to_be_focused()
 page.context.grant_permissions(['clipboard-read','clipboard-write'],origin=base)
 page.evaluate("()=>navigator.clipboard.writeText('month\\tregion\\nJan\\tNorth\\nFeb\\tSouth\\textra')")
 page.keyboard.press('Control+V');expect(paste_dialog.get_by_role('alert')).to_contain_text('모든 행의 셀 수가 같아야 합니다.')
 page.evaluate("()=>navigator.clipboard.writeText('month\\tregion\\nJan\\tNorth\\nFeb\\tSouth')")
 textarea.fill('');page.keyboard.press('Control+V')
 paste_dialog.get_by_label('데이터셋 이름',exact=True).fill(paste_name)
 expect(paste_dialog.get_by_text('미리보기 · 2 행 · 2 컬럼',exact=True)).to_be_visible()
 paste_dialog.get_by_role('button',name='데이터셋 가져오기',exact=True).click()
 paste_asset=page.locator('.management-asset').filter(has_text=paste_name+'.csv')
 expect(paste_asset).to_be_visible(timeout=30000);expect(paste_asset).to_contain_text('2 행 · 2 컬럼')
 pasted=next(row for row in page.request.get(base+'/api/datasets').json() if row['name']==paste_name+'.csv')
 assert pasted['rows']==2 and pasted['column_count']==2,pasted
 # Entering correction tools and returning to source actions must work without a manual scroll.
 correction=page.locator('.management-detail').get_by_role('button',name='자료형 보정',exact=True)
 correction.click()
 expect(page.locator('.management-correction h3').first).to_be_focused()
 page.get_by_role('button',name='보정 도구 닫기').click()
 expect(correction).to_be_focused()

 opener=page.get_by_role('button',name='가져오기 / 연결',exact=True);opener.click();dialog=page.get_by_role('dialog',name='가져오기 / 연결',exact=True);expect(dialog).to_be_visible();expect(dialog.get_by_role('combobox',name='등록된 연결',exact=True)).to_be_visible()
 page.keyboard.press('Escape');expect(dialog).to_have_count(0);expect(opener).to_be_focused()
 opener.click();dialog.get_by_label('결과 데이터셋 이름',exact=True).fill('디자인 검증 SQL 데이터셋');page.keyboard.press('Escape');expect(dialog.get_by_role('button',name='계속 입력',exact=True)).to_be_visible();dialog.get_by_role('button',name='계속 입력',exact=True).click()
 connection=next(c for c in page.request.get(base+'/api/connectors').json() if c['kind']=='sqlite')
 select=dialog.get_by_role('combobox',name='등록된 연결',exact=True)
 select_value(select,connection['name'])
 dialog.get_by_role('textbox',name='SQL',exact=True).fill('SELECT * FROM '+connection['tables'][0]);dialog.get_by_role('button',name='SQL 테스트',exact=True).click();expect(dialog.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_enabled(timeout=30000)
 page.screenshot(path=str(out/'02-sql-drawer.png'))
 dialog.get_by_role('button',name='등록 내용 확인',exact=True).click();page.get_by_role('dialog',name='등록 내용 확인',exact=True).get_by_role('button',name='확정하여 등록',exact=True).click();expect(dialog.get_by_role('button',name='생성 데이터셋 확인',exact=True)).to_be_visible(timeout=30000);dialog.get_by_role('button',name='생성 데이터셋 확인',exact=True).click();expect(dialog).to_have_count(0);expect(page.locator('.management-detail>h3')).to_have_text('디자인 검증 SQL 데이터셋')
 page.get_by_text('갱신 상태 및 이력',exact=True).click();expect(page.get_by_text('정기 예약 없음 · 파일 교체 시 자동 반영',exact=True)).to_be_visible();page.get_by_text('갱신 상태 및 이력',exact=True).click()
 page.set_viewport_size({'width':390,'height':844});page.get_by_role('button',name='데이터 목록으로',exact=True).click();expect(page.locator('.management-asset').first).to_be_visible();assert page.locator('.management-asset').first.bounding_box()['y']<700;assert not page.evaluate('document.documentElement.scrollWidth>innerWidth');page.screenshot(path=str(out/'03-mobile-list.png'))
 page.locator('.management-asset').first.click();expect(page.locator('.management-detail')).to_be_visible();expect(page.locator('.management-catalog')).to_be_hidden();page.screenshot(path=str(out/'04-mobile-detail.png'))
 page.get_by_role('button',name='데이터 목록으로',exact=True).click();expect(page.locator('.management-asset').first).to_be_focused()
 page.set_viewport_size({'width':1440,'height':1000});prefs(theme='dark');page.reload();navigation_item(page,'데이터 관리').click();expect(page.locator('.management-asset').first).to_be_enabled(timeout=30000);expect(page.locator('.management-detail>h3')).to_be_visible();page.wait_for_timeout(500);page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");page.screenshot(path=str(out/'05-inventory-dark.png'))
 prefs(**original);assert not errors,errors;b.close();print(json.dumps({'passed':True,'screenshots':str(out),'page_errors':errors}))
