"""Real oversized analysis -> explicit bounded sample, with visible scope guidance."""
import argparse
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1100});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 me=page.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,navigation_position='top')
 assert page.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
 r=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Analysis scope QA.csv','mimeType':'text/csv','buffer':('x,y\n'+''.join(f'{i},{i%13}\n' for i in range(12000))).encode()}});assert r.ok,r.text()
 page.goto(args.url+'/?view=work');navigation_item(page,'기술통계·분포').click()
 page.locator('.method-picker:visible .picker-grid button').filter(has_text='정규성 검정').click()
 scope=page.locator('.analysis-execution-scope')
 expect(scope).to_contain_text('10,000',timeout=15000);expect(scope).to_contain_text('5,000')
 expect(page.get_by_role('button',name='분석 실행',exact=True)).to_be_enabled(timeout=15000)
 select_value(scope.get_by_label('처리 범위',exact=True),'exact')
 expect(page.get_by_role('button',name='분석 실행',exact=True)).to_be_disabled()
 select_value(scope.get_by_label('처리 범위',exact=True),'sample')
 size=scope.locator('input[type=number]');expect(size).to_have_value('10000');expect(size).to_have_attribute('max','10000')
 expect(scope).to_contain_text('관측 행 전체')
 run=page.get_by_role('button',name='분석 실행',exact=True);expect(run).to_be_enabled(timeout=15000);run.click()
 expect(page.locator('.analysis-results')).to_contain_text('Shapiro',timeout=30000)
 expect(page.locator('.analysis-results')).to_contain_text('정확도가 낮아질 수')
 page.screenshot(path='/tmp/analysis-scope-normality.png',full_page=True)
 assert not errors,errors
 browser.close();print('PASS: oversized whole-data blocked, sample capped at 10,000, scope and accuracy warnings visible, real analysis succeeds.')
