"""Current local service UX: navigation, metric editing and operational forms.

Use a disposable loopback API only. Provider/SMTP calls are never made. The
owner-change consent test injects two dropdown candidates; actual transfer uses
an existing real account and the real API. It does not certify external ACLs.
"""
import argparse,json,os,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value


def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--url',required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
 base=args.url.rstrip('/')
 if not base.startswith(('http://127.0.0.1:','http://localhost:')):parser.error('Disposable loopback API required')
 args.output.mkdir(parents=True,exist_ok=True)
 labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or pw.chromium.executable_path,args=['--no-sandbox'])
  p=b.new_page(viewport={'width':1440,'height':1000});errors=[];shots=[];p.on('pageerror',lambda e:errors.append(str(e)))
  profile=p.request.get(base+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  assert p.request.patch(base+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
  stamp=str(time.time_ns());filename='영업 실적 · UI 점검.csv';rows='region,revenue,cost\n'+''.join(f'{["서울","부산","도쿄"][i%3]},{i+100},{i+50}\n' for i in range(1200))
  upload=p.request.post(base+'/api/datasets',multipart={'file':{'name':filename,'mimeType':'text/csv','buffer':rows.encode()}});assert upload.ok,upload.text();dataset=upload.json()
  p.goto(base+'/?view=work');p.locator('#library-data-tab').click();p.locator('.dataset-list button').filter(has_text=filename).first.click()
  def go(label):navigation_item(p,L(label)).click()
  def shot(name):
   expect(p.locator('.loading:visible')).to_have_count(0,timeout=30000)
   p.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
   p.screenshot(path=str(args.output/(name+'.png')))
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),name
   shots.append({'file':name+'.png','width':p.viewport_size['width'],'theme':p.evaluate('document.documentElement.dataset.theme')})
  go('차트 빌더');expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  p.get_by_label('차트 제목',exact=True).fill('사용자 차트 초안')
  # A tall desktop can fit the entire builder. Establish real overflow before testing navigation.
  desktop = p.viewport_size
  p.set_viewport_size({**desktop, 'height': 720})
  p.wait_for_function('document.documentElement.scrollHeight > innerHeight', timeout=10000)
  p.evaluate("window.scrollTo({top:document.documentElement.scrollHeight, behavior:'instant'})")
  p.wait_for_function('window.scrollY > 0', timeout=5000)
  go('Descriptive statistics & distributions')
  expect(p.locator('.page-heading')).to_be_in_viewport()
  expect(p.locator('#main-content')).to_be_focused()
  p.wait_for_function('window.scrollY === 0', timeout=5000)
  p.set_viewport_size(desktop)
  shot('00-navigation-restored')
  # Before a result, analysis settings are already open in the page flow (no jump control).
  expect(p.locator('.analysis-layout .config-panel').first).to_be_visible();shot('01-analysis-settings')
  go('차트 빌더');expect(p.get_by_label('차트 제목',exact=True)).to_have_value('사용자 차트 초안')
  panel=p.locator('.metric-picker');panel.locator('summary').first.click();panel.get_by_role('button',name=L('Save current measure as a metric'),exact=True).click()
  expect(panel.locator('.metric-optional')).not_to_have_attribute('open','')
  select_value(panel.get_by_label(L('Metric calculation'),exact=True),'distinct_count');select_value(panel.get_by_label(L('Metric measure'),exact=True),'region')
  expect(panel.get_by_label(L('Aggregation'),exact=True)).to_have_count(0);expect(panel.locator('.metric-formula')).to_contain_text('COUNT DISTINCT(region)')
  panel.get_by_label(L('Metric name'),exact=True).fill('지역 고유값 수')
  save=panel.get_by_role('button',name=L('Save metric'),exact=True);expect(save).to_be_disabled()
  panel.locator('.metric-snapshot-consent input').check();save.click();expect(panel.locator('.metric-definition')).to_contain_text('COUNT DISTINCT(region)',timeout=10000)
  assert 'SUM(region)' not in panel.locator('.metric-definition').inner_text()
  panel.get_by_role('button',name=L('Use this version'),exact=True).click();expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
  panel.locator('.metric-definition').scroll_into_view_if_needed();shot('02-distinct-definition')
  panel.get_by_role('button',name=L('Save current measure as a metric'),exact=True).click()
  select_value(panel.get_by_label(L('Metric calculation'),exact=True),'ratio')
  select_value(panel.get_by_label(L('Metric calculation'),exact=True),'');expect(panel.get_by_label(L('Metric calculation'),exact=True)).to_have_value('ratio')
  expect(panel.get_by_role('button',name=L('Save metric'),exact=True)).to_be_disabled()
  expect(panel.get_by_role('status')).to_contain_text(L('This aggregation requires a numeric column.'))
  select_value(panel.get_by_label(L('Numerator column'),exact=True),'revenue')
  select_value(panel.get_by_label(L('Denominator aggregation'),exact=True),'count');select_value(panel.get_by_label(L('Denominator column'),exact=True),'region')
  select_value(panel.get_by_label(L('Denominator aggregation'),exact=True),'sum')
  select_value(panel.get_by_label(L('Denominator aggregation'),exact=True),'');expect(panel.get_by_label(L('Denominator aggregation'),exact=True)).to_have_value('sum')
  expect(panel.get_by_role('status')).to_contain_text(L('Select a valid denominator column.'))
  expect(panel.get_by_role('button',name=L('Save metric'),exact=True)).to_be_disabled()
  select_value(panel.get_by_label(L('Denominator column'),exact=True),'cost')
  expect(panel.locator('.metric-formula')).to_contain_text('SUM(revenue) ÷ SUM(cost)')
  panel.locator('.metric-optional>summary').click();panel.get_by_label(L('Unit'),exact=True).fill('배');panel.locator('.metric-optional>summary').click()
  panel.get_by_label(L('Metric name'),exact=True).fill('매출·비용 비율');panel.locator('.metric-snapshot-consent input').check()
  expect(panel.get_by_role('button',name=L('Save metric'),exact=True)).to_be_enabled();panel.locator('.metric-editor').scroll_into_view_if_needed();shot('03-ratio-editor')
  panel.get_by_role('button',name=L('Save metric'),exact=True).click();expect(panel.locator('.metric-definition')).to_contain_text('SUM(revenue) ÷ SUM(cost)')
  # Create a real preparation output and inspect renewable controls in its context.
  response=p.request.post(base+f'/api/datasets/{dataset["id"]}/prepare',data={'name':'영업 이익 전처리','expected_version':dataset['id'],'steps':[{'kind':'calculate','output':'margin','expression':'col("revenue")-col("cost")'}]});assert response.ok,response.text();job=response.json()
  for _ in range(400):
   result=p.request.get(base+'/api/jobs/'+job['id']).json()
   if result['status'] in ['succeeded','failed']:break
   time.sleep(.05)
  assert result['status']=='succeeded',result
  output=result['result'];output_id=output.get('id') or output['dataset_id'];p.reload();go('데이터 관리');p.locator(f'.management-asset[data-dataset-id="{output_id}"]').click()
  renewable=p.locator('.management-detail .action-disclosure');renewable.locator('summary').click()
  heading=p.locator('.management-detail>h3');assert heading.bounding_box()['y']<renewable.bounding_box()['y']
  interval=renewable.get_by_label(L('Input check interval (seconds)'),exact=True);interval.fill('59');expect(interval).to_have_attribute('aria-invalid','true');expect(renewable.get_by_role('button')).to_be_disabled();interval.fill('60')
  renewable.get_by_role('checkbox').check()
  with p.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/managed-sources/from-preparation')) as created:
   renewable.get_by_role('button',name=L('Create renewable dataset'),exact=True).click()
  renewed_id=created.value.json()['id']
  expect(p.get_by_role('status').filter(has_text=L('Renewable preparation dataset created. The original snapshot is unchanged.'))).to_be_visible(timeout=30000)
  inventory=p.request.get(base+'/api/datasets').json();renewed=next(item for item in inventory if item['id']==renewed_id)
  assert renewed['classification']=='derived' and renewed['lineage']['operation']=='preparation'
  assert [parent['id'] for parent in renewed['lineage']['parents']]==[dataset['id']]
  go('데이터 관리');expect(p.locator(f'.management-asset[data-dataset-id="{renewed["id"]}"] .management-origin-tag')).to_have_text(L('Derived'));renewable=p.locator('.management-detail .action-disclosure');renewable.locator('summary').click();shot('04-renewable-context')
  # Recipient review must be repeated after changing the intended owner.
  board='ux-acceptance-'+stamp
  assert p.request.put(base+'/api/dashboards/'+board,data={'name':'영업 성과 보고서','widgets':[]}).ok
  schedule='ux-schedule-'+stamp
  assert p.request.put(base+'/api/report-schedules/'+schedule,data={'name':'주간 영업 보고서','board_id':board,'recipients':['reports@example.test'],'enabled':False}).ok
  def account_choices(route):
   response=route.fetch();value=response.json();value['items']+= [{'subject':'ui-fixture-a','display_name':'후보 A','status':'active'},{'subject':'ui-fixture-b','display_name':'후보 B','status':'active'}];route.fulfill(response=response,json=value)
  p.route('**/api/directory/people?*',account_choices)
  p.get_by_role('button',name='설정 열기',exact=True).click();p.locator('.settings-nav-group button').filter(has_text='SMTP').click()
  ownership=p.locator('.settings-content .action-disclosure');ownership.locator('summary').click()
  assert p.locator('.settings-pane>h3').bounding_box()['y']<ownership.bounding_box()['y']
  expect(ownership.locator('.action-disclosure-body')).to_have_attribute('aria-busy','false')
  def choose_owner(subject):
   ownership.get_by_role('button',name=L('New owner'),exact=True).click()
   ownership.locator('.principal-result-page li button').filter(has_text=subject).click()
  select_value(ownership.get_by_label(L('Report schedule'),exact=True),schedule);choose_owner('ui-fixture-a')
  review=ownership.get_by_role('checkbox').nth(0);resume=ownership.get_by_role('checkbox').nth(1);review.check();resume.check()
  choose_owner('ui-fixture-b');expect(review).not_to_be_checked();expect(resume).not_to_be_checked()
  expect(ownership.get_by_role('button',name=L('Transfer ownership'),exact=True)).to_be_disabled()
  choose_owner(profile['subject']);review.check()
  for width,theme in [(1440,'light'),(1440,'dark'),(390,'light')]:
   p.set_viewport_size({'width':width,'height':1000});p.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme);ownership.scroll_into_view_if_needed();shot(f'05-report-ownership-{theme}-{width}')
   assert ownership.bounding_box()['width']<=width
  p.set_viewport_size({'width':1440,'height':1000});choose_owner(profile['subject']);review.check()
  ownership.get_by_role('button',name=L('Transfer ownership'),exact=True).click();expect(ownership.get_by_role('status')).to_contain_text(L('Schedule ownership transferred. Historical deliveries were not resent.'),timeout=10000)
  saved=p.request.get(base+'/api/report-schedules?all_users=true').json();actual=next(s for s in saved if s['id']==schedule);assert actual['owner']==profile['subject'] and not actual['enabled']
  assert not errors,errors
  (args.output/'manifest.json').write_text(json.dumps({'screenshots':shots,'page_errors':errors,'owner_fixture':'Two dropdown-only candidates for consent reset; actual transfer uses existing local owner; no mail sent.'},ensure_ascii=False,indent=2)+'\n')
  b.close();print('PASS: scroll/focus and draft preservation; actual distinct/ratio saves; invalid inputs; renewable creation; transfer review reset; paused ownership transfer; responsive layouts.')


if __name__=='__main__':main()
