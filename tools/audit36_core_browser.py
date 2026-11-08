"""Complete domain-round browser checks on a disposable built local service.

--probe records observations before implementation changes. Every round reruns
normal flows and the additional boundary/failure hypothesis for that round.
"""
import argparse,json,os,subprocess,sys,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
import agent_questions_browser as harness
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(add_help=False);p.add_argument('--domain',type=int,default=1);p.add_argument('--round',type=int,default=1);p.add_argument('--probe',action='store_true');opts,remaining=p.parse_known_args();sys.argv=[sys.argv[0],*remaining]

def home_round(url,out):
 subprocess.run([sys.executable,str(ROOT/'tools/home_browser.py'),'--url',url],check=True,env={**os.environ,'PRISM_CHROMIUM_PATH':'/usr/bin/chromium'})
 for name in ['prism-home-light','prism-home-dark','prism-home-report-light','prism-home-report-dark']:
  shutil.copyfile(Path('/tmp')/(name+'.png'),out/(name+'.png'))
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1500,'height':1050},locale='ko-KR');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  me=page.request.get(url+'/api/me').json();me['preferences']['language']='ko';assert page.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  data=page.request.post(url+'/api/datasets',multipart={'file':{'name':'Navigation.csv','mimeType':'text/csv','buffer':b'x,y\n1,2\n3,4\n'}}).json()
  widgets=[{'id':str(i),'kind':'chart','datasetId':data['id'],'placed':i==0,'config':{'kind':'bar','x':'x','y':'y','title':'Placed' if i==0 else 'Unplaced'}} for i in range(2)]
  assert page.request.put(url+'/api/dashboards/mixed-layout',data={'name':'Mixed placement','widgets':widgets}).ok
  page.goto(url);expect(page.locator('.home-board').filter(has_text='Mixed placement')).to_be_visible();card=page.locator('.home-board').filter(has_text='Mixed placement');observed=card.locator('small').inner_text();page.screenshot(path=str(out/'01-home-placement.png'))
  (out/'observed.json').write_text(json.dumps({'visible_objects':1,'home_label':observed,'round':opts.round},ensure_ascii=False,indent=2)+'\n')
  if not opts.probe:assert '1 ' in observed and '2 ' not in observed,observed
  # Bounds and authorization are verified against the real API each round.
  assert page.request.post(url+'/api/workspaces',data={'name':' '}).status==422
  assert page.request.post(url+'/api/workspaces',data={'name':'local'}).status==409
  assert page.request.get(url+'/api/datasets?__workspace=../../invalid').status==403
  assert page.request.get(url+'/api/me?__workspace=local&__workspace=unknown').status==400
  page.goto(url+'/?view=work');navigation_item(page,'차트 빌더').click()
  # Every round checks menu/list preferences, keyboard navigation and restoration.
  page.get_by_role('button',name='목록 숨기기',exact=True).click();handle=page.get_by_role('button',name='데이터셋·대시보드 목록 표시',exact=True)
  expect(handle).to_be_visible();handle.click();expect(page.locator('.sidebar-library')).to_be_visible()
  # User-selected menu placement must be exclusive and persist across reloads.
  for position in ['left','top']:
   page.get_by_role('button',name='설정 열기',exact=True).click();settings=page.get_by_role('dialog',name='설정',exact=True);settings.locator('nav').get_by_role('button',name='화면·분석 설정',exact=True).click();select_value(settings.get_by_role('combobox',name='메뉴 위치',exact=True),position)
   save=settings.get_by_role('button',name='변경사항 저장',exact=True)
   if save.is_enabled():save.click();expect(settings.locator('.settings-success')).to_be_visible()
   settings.get_by_role('button',name='설정 닫기',exact=True).click();expect(page.locator('.navigation-'+position)).to_be_visible();expect(page.locator('.navigation-'+('top' if position=='left' else 'left'))).to_have_count(0)
  if opts.round==1:
   # Slow workspace responses must not expose the previous workspace's boards.
   page.goto(url);expect(page.locator('.home-board').filter(has_text='Mixed placement')).to_be_visible()
   space=next(x for x in page.request.get(url+'/api/workspaces').json()['workspaces'] if x['name']=='연구 프로젝트');held=[]
   pattern='**/api/dashboards?__workspace='+space['id'];page.route(pattern,lambda route:held.append(route))
   page.locator('.home-workspace-select').filter(has_text='연구 프로젝트').click();expect(page.locator('.home-board')).to_have_count(0);page.wait_for_timeout(200);assert held
   response=page.request.get(url+'/api/dashboards?__workspace='+space['id']);held[0].fulfill(response=response);page.unroute(pattern);expect(page.locator('.home-empty')).to_be_visible()
  elif opts.round==2:
   page.goto(url);page.get_by_label('대시보드 검색',exact=True).fill('No such dashboard');expect(page.locator('.home-board')).to_have_count(0);page.get_by_label('대시보드 검색',exact=True).fill('Mixed');expect(page.locator('.home-board')).to_have_count(1)
  elif opts.round==3:
   page.goto(url);page.get_by_role('button',name='새 워크스페이스',exact=True).click();page.get_by_label('워크스페이스 이름',exact=True).fill('local');page.get_by_role('button',name='워크스페이스 만들기',exact=True).click();expect(page.get_by_role('alert')).to_be_visible();expect(page.get_by_role('button',name='워크스페이스 만들기',exact=True)).to_be_enabled();page.get_by_label('워크스페이스 이름',exact=True).fill('Recovered creation');page.get_by_role('button',name='워크스페이스 만들기',exact=True).click();expect(page.locator('.home-workspaces')).to_contain_text('Recovered creation')
  else:
   page.set_viewport_size({'width':390,'height':844});page.goto(url);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');page.get_by_label('대시보드 검색',exact=True).focus();expect(page.get_by_label('대시보드 검색',exact=True)).to_be_focused()
  assert not errors,errors;b.close()
 print('PASS domain01 full flow + boundary/permissions/navigation and round hypothesis',opts.round)

def settings_round(url,out,datasets):
 from remaining_settings_browser import run_settings
 run_settings(url,out,datasets)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1500,'height':1050},locale='ko-KR');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url+'/?view=work');page.get_by_role('button',name='설정 열기',exact=True).click();d=page.get_by_role('dialog',name='설정',exact=True)
  d.get_by_role('textbox',name='표시 이름',exact=True).fill('   ');expect(d.get_by_role('button',name='변경사항 저장',exact=True)).to_be_disabled();d.get_by_role('textbox',name='표시 이름',exact=True).fill('Unsaved round '+str(opts.round));d.get_by_role('button',name='설정 닫기',exact=True).click()
  confirm=page.get_by_role('alertdialog',name='저장하지 않은 설정',exact=True);expect(confirm).to_be_visible();confirm.get_by_role('button',name='계속 편집',exact=True).click();expect(d.get_by_role('textbox',name='표시 이름',exact=True)).to_have_value('Unsaved round '+str(opts.round));d.press('Escape');confirm.get_by_role('button',name='변경사항 버리기',exact=True).click();expect(d).to_have_count(0)
  page.get_by_role('button',name='설정 열기',exact=True).click();expect(d.get_by_role('textbox',name='표시 이름',exact=True)).to_have_value('Review analyst')
  if opts.domain==30:
   d.locator('nav').get_by_role('button',name='화면·분석 설정',exact=True).click()
   if opts.round==1:
    select_value(d.get_by_role('combobox',name='기본 테마',exact=True),'dark');d.get_by_role('button',name='변경사항 저장',exact=True).click();expect(page.locator('html')).to_have_attribute('data-theme','dark')
   elif opts.round==2:
    select_value(d.get_by_role('combobox',name='화면 언어',exact=True),'en');d.get_by_role('button',name='변경사항 저장',exact=True).click();expect(page.locator('html')).to_have_attribute('lang','en');expect(page.get_by_role('dialog',name='Settings',exact=True)).to_be_visible()
   else:
    select_value(d.get_by_role('combobox',name='시간대',exact=True),'Europe/Berlin');d.get_by_role('button',name='변경사항 저장',exact=True).click();expect(d.locator('.settings-success')).to_be_visible();assert page.request.get(url+'/api/me').json()['preferences']['timezone']=='Europe/Berlin';page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
   expect(page.locator('.settings-dialog>header>.icon-button')).to_be_enabled();page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))');page.screenshot(path=str(out/'11-personal-round.png'))
  if opts.domain==31:
   def unavailable(route):route.fulfill(status=503,json={'detail':'Temporary language policy error'})
   page.route('**/api/admin/language',unavailable);d.locator('nav').get_by_role('button',name='언어·시간대',exact=True).click();expect(d.get_by_role('alert')).to_contain_text('Temporary language policy error');page.screenshot(path=str(out/'11-language-error.png'));count=d.get_by_role('button',name='다시 시도',exact=True).count();(out/'retry-observed.json').write_text(json.dumps({'retry_buttons':count,'round':opts.round})+'\n');page.unroute('**/api/admin/language',unavailable)
   if not opts.probe:
    d.get_by_role('button',name='다시 시도',exact=True).click();expect(d.get_by_role('combobox',name='기본 시간대',exact=True)).to_be_enabled();select_value(d.get_by_role('combobox',name='기본 시간대',exact=True),{2:'Europe/Paris',3:'Pacific/Honolulu',4:'Asia/Tokyo'}.get(opts.round,'Europe/Paris'));d.get_by_role('button',name='기본 언어·시간대 저장',exact=True).click();expect(d.get_by_role('status')).to_contain_text('기본 언어·시간대를 저장했습니다.');expect(page.locator('.settings-dialog>header>.icon-button')).to_be_enabled();page.screenshot(path=str(out/'12-language-recovered.png'));select_value(d.get_by_role('combobox',name='기본 시간대',exact=True),'UTC');d.locator('nav').get_by_role('button',name='계정 관리',exact=True).click();pending=page.get_by_role('alertdialog',name='저장하지 않은 설정',exact=True);expect(pending).to_be_visible();pending.get_by_role('button',name='계속 편집',exact=True).click();expect(d.get_by_role('combobox',name='기본 시간대',exact=True)).to_have_value('UTC');d.locator('nav').get_by_role('button',name='계정 관리',exact=True).click();pending.get_by_role('button',name='변경사항 버리기',exact=True).click();expect(d.locator('.account-list')).to_be_visible()
  if opts.domain==35:
   d.locator('nav').get_by_role('button',name='자산 보존·복구',exact=True).click();field=d.get_by_role('spinbutton',name='자산별 최근 변경 보관 건수 N',exact=True);expect(field).to_be_enabled();field.fill('23');d.get_by_role('button',name='설정 닫기',exact=True).click()
   pending=page.get_by_role('alertdialog',name='저장하지 않은 설정',exact=True)
   page.screenshot(path=str(out/'11-asset-unsaved-close.png'));(out/'asset-draft-observed.json').write_text(json.dumps({'guarded':pending.count()>0})+'\n')
   if not opts.probe:
    expect(pending).to_be_visible();pending.get_by_role('button',name='계속 편집',exact=True).click();expect(field).to_have_value('23');d.get_by_role('button',name='휴지통',exact=True).click();expect(field).to_have_value('23');page.screenshot(path=str(out/'12-asset-draft-preserved.png'))
    d.locator('nav').get_by_role('button',name='로그 보존 정책',exact=True).click();pending.get_by_role('button',name='변경사항 버리기',exact=True).click();logfield=d.get_by_role('spinbutton',name='수행 이력 보존 기간 (일)',exact=True);expect(logfield).to_be_enabled();logfield.fill('71');d.get_by_role('button',name='설정 닫기',exact=True).click();expect(pending).to_be_visible();pending.get_by_role('button',name='계속 편집',exact=True).click();expect(logfield).to_have_value('71')
  if opts.domain==35 and not opts.probe:
   d.locator('nav').get_by_role('button',name='자산 보존·복구',exact=True).click();pending.get_by_role('button',name='변경사항 버리기',exact=True).click();expect(d.get_by_role('spinbutton',name='자산별 최근 변경 보관 건수 N',exact=True)).to_be_enabled()
   if opts.round>=3:
    d.locator('nav').get_by_role('button',name='내 프로필',exact=True).click()
    def unavailable_policy(route):route.fulfill(status=503,json={'detail':'Temporary asset policy error'})
    page.route('**/api/assets/policy',unavailable_policy);d.locator('nav').get_by_role('button',name='자산 보존·복구',exact=True).click();expect(d.get_by_role('alert')).to_contain_text('Temporary asset policy error');page.screenshot(path=str(out/'13-policy-error.png'));page.unroute('**/api/assets/policy',unavailable_policy);d.get_by_role('button',name='다시 시도',exact=True).click();expect(d.get_by_role('spinbutton',name='자산별 최근 변경 보관 건수 N',exact=True)).to_be_enabled();page.screenshot(path=str(out/'14-policy-recovered.png'))
  if opts.domain==36:
   d.get_by_role('button',name='설정 닫기',exact=True).click();page.get_by_role('button',name='사용 가이드',exact=True).click();guide=page.get_by_role('dialog',name='데이터에서 대시보드까지',exact=True);expect(guide).to_be_visible();text=guide.inner_text();(out/'guide-observed.json').write_text(json.dumps({'browser_only_storage_claim':'대시보드 설정은 현재 브라우저' in text})+'\n')
   if not opts.probe:assert '대시보드 설정은 현재 브라우저' not in text and '데이터셋과 대시보드는 워크스페이스 서버에 보관합니다.' in text
   if opts.round==3:page.set_viewport_size({'width':390,'height':844})
   if opts.round==2:page.evaluate("document.documentElement.dataset.theme='dark'")
   page.screenshot(path=str(out/'11-install-help.png'));guide.get_by_role('button',name='가이드 닫기',exact=True).click();assert page.request.get(url+'/api/ready').ok;assert page.request.get(url+'/api/health').ok;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  assert page.request.patch(url+'/api/me',data={'display_name':'X','preferences':{'timezone':'Not/Azone'},'revision':0}).status==422
  assert not errors,errors;b.close()
 print('PASS domain',opts.domain,'fullsettings + round hypothesis',opts.round)

def run(url,provider,out,rows):
 if opts.domain==1:home_round(url,out)
 elif opts.domain==32:
  from remaining_features_review import seed
  seed(url,out)
  from audit36_builds_browser import run_builds
  run_builds(url,out,opts.round,opts.probe)
 elif opts.domain>=30:
  from remaining_features_review import seed
  settings_round(url,out,seed(url,out))
  if opts.domain==36:
   subprocess.run([sys.executable,'-m','pytest','-q','backend/tests/infrastructure'],cwd=ROOT,check=True,env={**os.environ,'PRISM_HELM_BIN':str(ROOT/'.tools/linux-amd64/helm')})
   subprocess.run([sys.executable,str(ROOT/'tools/check_dependency_locks.py')],check=True)
  if opts.domain==35:
   subprocess.run([sys.executable,'-m','pytest','-q','backend/tests/accounts/test_assets.py','backend/tests/accounts/test_activity.py','backend/tests/accounts/test_model_cascade.py'],cwd=ROOT,check=True)
   subprocess.run([sys.executable,str(ROOT/'tools/dataset_delete_browser.py'),'--url',url],check=True,env={**os.environ,'PRISM_CHROMIUM_PATH':'/usr/bin/chromium'})
   shutil.copyfile('/tmp/dataset-disconnect.png',out/'15-cascade-delete.png')
 else:raise ValueError('Unsupported domain')

if __name__=='__main__':harness.run_browser=run;harness.main()
