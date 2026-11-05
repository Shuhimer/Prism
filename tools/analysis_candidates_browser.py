"""Real server aggregates and queued, method-aware selection (no recommendation API mocks)."""
import argparse
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
 page=browser.new_page(viewport={'width':1440,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 me=page.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,navigation_position='top')
 assert page.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
 data='early_sparse,record_id,constant,binary,best_last\n'+'\n'.join(f'{i if i<5 else ""},{i},3,{i%2},{i%13+(i%7)*.2}' for i in range(100))
 response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Model-aware candidates.csv','mimeType':'text/csv','buffer':data.encode()}});assert response.ok,response.text()
 page.goto(args.url+'/?view=work');navigation_item(page,'기술통계·분포').click()
 page.locator('.method-picker>summary').click();page.locator('.picker-grid button').filter(has_text='정규성 검정').click()
 selector=page.locator('.feature-selector');selector.locator('.feature-recommendation>summary').click()
 selector.get_by_role('button',name='유효 후보 선택',exact=True).click()
 expect(selector.locator('.feature-toolbar')).to_contain_text('4 / 30',timeout=30000)
 helper=selector.locator('.feature-recommendation');expect(helper).to_contain_text('전체 5개 평가 · 4개 추천',timeout=30000)
 helper.get_by_text('추천·제외 근거',exact=True).click();expect(helper).to_contain_text('표준편차')
 expect(helper).to_contain_text('변동 없음');expect(helper).to_contain_text('식별자 의심')
 assert selector.locator('.feature-list input:checked').count()==4
 # Paired test policy chooses two instead of a generic 30.
 navigation_item(page,'통계검정').click()
 page.locator('.method-picker>summary').click();page.locator('.picker-grid button').filter(has_text='대응 t 검정').click()
 selector.locator('.feature-recommendation>summary').click();selector.get_by_role('button',name='유효 후보 선택',exact=True).click()
 expect(selector.locator('.feature-toolbar')).to_contain_text('2 / 2',timeout=30000)
 # The normality capture documents a real completed candidate assessment.
 navigation_item(page,'기술통계·분포').click()
 page.locator('.method-picker>summary').click();page.locator('.picker-grid button').filter(has_text='정규성 검정').click()
 selector.locator('.feature-recommendation>summary').click();selector.get_by_role('button',name='유효 후보 선택',exact=True).click()
 expect(selector.locator('.feature-recommendation')).to_contain_text('전체 5개 평가 · 4개 추천',timeout=30000)
 selector.get_by_text('추천·제외 근거',exact=True).click()
 expect(page.get_by_role('button',name='분석 실행',exact=True)).to_be_enabled(timeout=30000)
 page.screenshot(path='docs/images/guide/66-analysis-candidate-evidence.png',full_page=True)
 assert not errors,errors
 browser.close();print('PASS: real metadata job, method limit, recommendation explanation and exclusion evidence')
