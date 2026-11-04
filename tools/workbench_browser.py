"""Real chart and analysis workflows after compact toolbar changes."""
import argparse,os,shutil,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text());L=lambda x:labels.get(x,x)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1600,'height':1080});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 rows='region,x,y\n'+''.join(f'{["서울","부산","대전","광주"][i%4]},{i%70+10},{(i%70)*2+i%7+20}\n' for i in range(1200))
 assert page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Workbench QA.csv','mimeType':'text/csv','buffer':rows.encode()}}).ok
 page.goto(args.url.rstrip('/')+'/?view=work');expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=20000)
 page.get_by_role('button',name='차트 이미지 내보내기',exact=True).click()
 with page.expect_download() as download:page.get_by_role('menuitem',name='PNG 이미지',exact=True).click()
 assert download.value.suggested_filename.endswith('.png')
 for theme in ['light','dark']:
  page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);page.wait_for_timeout(250)
  page.screenshot(path=f'/tmp/workbench-builder-{theme}.png')
 page.locator('.analysis-navigation').evaluate('(n)=>n.open=true')
 page.locator('.analysis-navigation').get_by_role('button',name=L('Descriptive statistics & distributions'),exact=True).click()
 history=page.locator('.toolbar-disclosure');expect(history).not_to_have_attribute('open','')
 expect(page.get_by_text('Model parameters and evaluation',exact=True)).not_to_be_visible()
 run=page.get_by_role('button',name='분석 실행',exact=True);expect(run).to_be_enabled(timeout=15000);run.click()
 expect(page.locator('.analysis-meta')).to_be_visible(timeout=30000)
 page.get_by_role('button',name='분석 결과 더보기',exact=True).click()
 with page.expect_download() as download:page.get_by_role('menuitem',name='JSON 내보내기',exact=True).click()
 assert download.value.suggested_filename.endswith('.json')
 with page.expect_download() as download:page.get_by_role('button',name='선택 테이블 CSV 내보내기',exact=True).click()
 assert download.value.suggested_filename.endswith('.csv')
 page.get_by_label('대시보드 결과 종류',exact=True).select_option('table');page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
 expect(page.locator('.toast')).to_contain_text('미배치',timeout=10000)
 history.locator('summary').click();expect(page.get_by_role('combobox',name='저장된 분석 실행',exact=True)).to_be_visible()
 identifier=page.get_by_role('combobox',name='저장된 분석 실행',exact=True).locator('option').nth(1).get_attribute('value')
 with page.expect_response(lambda r:r.url.endswith('/api/analysis-runs/'+identifier) and r.status==200):page.get_by_role('combobox',name='저장된 분석 실행',exact=True).select_option(identifier)
 page.keyboard.press('Escape');expect(history).not_to_have_attribute('open','');expect(history.locator('summary')).to_be_focused()
 page.evaluate('window.scrollTo(0,0)')
 for theme in ['light','dark']:
  page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);page.wait_for_timeout(250)
  page.screenshot(path=f'/tmp/workbench-analysis-{theme}.png')
 for width in [1600,780,390]:
  page.set_viewport_size({'width':width,'height':1080});page.evaluate('window.scrollTo(0,0)')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
  history.locator('summary').click();box=history.locator('.toolbar-disclosure-body').bounding_box();assert box['x']>=0 and box['x']+box['width']<=width+1,(width,box)
  page.keyboard.press('Escape')
 page.set_viewport_size({'width':1600,'height':1080})
 page.locator('.analysis-navigation').get_by_role('button',name=L('Regression & classification'),exact=True).click()
 page.locator('.method-picker summary').click();page.locator('.picker-options button').filter(has=page.get_by_text('Ridge 회귀',exact=True)).click()
 page.get_by_text('Model parameters and evaluation',exact=True).click();page.get_by_label('Holdout fraction',exact=True).fill('0.3');expect(page.get_by_label('Holdout fraction',exact=True)).to_have_value('0.3')
 assert not errors,errors
 browser.close();print('PASS: chart PNG, real analysis, JSON/CSV downloads, dashboard send, history restore, keyboard close, parameter editing and responsive layouts')
