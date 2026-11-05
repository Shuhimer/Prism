"""Real wide descriptive analysis, independent column results and dashboard actions."""
import argparse
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
 p=b.new_page(viewport={'width':1440,'height':1100});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 me=p.request.get(args.url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,navigation_position='top')
 assert p.request.patch(args.url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
 csv=','.join(f'feature_{i:02}' for i in range(36))+',category,date\n'+'\n'.join(','.join(str((r+i)%17+(r%7)*.12) for i in range(36))+f',region_{r%2},2026-01-{r%28+1:02}' for r in range(60))
 response=p.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Analysis semantics QA.csv','mimeType':'text/csv','buffer':csv.encode()}},timeout=90000);assert response.ok,response.text()
 p.goto(args.url+'/?view=work');navigation_item(p,'기술통계·분포').click()
 selector=p.locator('.feature-selector');selector.get_by_role('button',name='전체 선택',exact=True).click()
 expect(selector.locator('.feature-toolbar')).to_contain_text('38 / 38')
 execute=p.get_by_role('button',name='분석 실행',exact=True);expect(execute).to_be_enabled(timeout=30000);execute.click()
 expect(p.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000)
 jobs=p.request.get(args.url+'/api/jobs').json();job=next(j for j in jobs if j['kind']=='analysis')
 result=p.request.get(args.url+'/api/jobs/'+job['id']).json()['result']['analysis']
 assert len(result['tables'][0]['rows'])==38
 assert next(row for row in result['tables'][0]['rows'] if row['column']=='category')['count']==60
 selector.get_by_role('button',name='전체 해제',exact=True).click()
 for i in range(3):selector.locator('.feature-list input').nth(i).check()
 p.locator('.method-picker>summary').click();p.locator('.picker-grid button').filter(has_text='정규성 검정').click()
 expect(execute).to_be_enabled(timeout=30000);execute.click()
 expect(p.locator('.column-analysis-result')).to_have_count(3,timeout=30000)
 expect(p.locator('.column-analysis-result').first).to_contain_text('Holm 보정')
 p.evaluate('window.scrollTo(0,0)');p.screenshot(path='docs/images/guide/67-analysis-per-column.png',full_page=True)
 p.locator('.column-analysis-result').first.get_by_role('button',name='대시보드로 보내기').click()
 # The action may navigate or remain in analysis; saved definition must retain column selection.
 p.wait_for_timeout(800)
 boards=p.request.get(args.url+'/api/dashboards').json()
 if isinstance(boards,dict):boards=boards.get('dashboards',[boards])
 assert any(w.get('columnIndex')==0 for board in boards for w in board.get('widgets',[])),boards
 assert not errors,errors
 b.close();print('PASS: 38-column mixed-type descriptive result, three independent normality results, Holm values, per-column dashboard save')
