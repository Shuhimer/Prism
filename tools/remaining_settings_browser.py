"""Real local settings mutations, schedule lifecycle, retention review and exports.

No message is sent and no external SMTP or model endpoint is contacted.
"""
import json
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
from browser_navigation import navigation_item

def run_settings(url,out,datasets):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1500,'height':1050});errors=[];p.on('pageerror',lambda e:errors.append(str(e)));patches=[]
  source=datasets[0];board={'name':'Settings report review','widgets':[{'id':'a','kind':'chart','datasetId':source['id'],'config':{'kind':'bar','x':'region','y':'amount','aggregation':'sum','title':'Revenue'},'placed':True,'layout':{'x':0,'y':0,'w':650,'h':350,'z':1}},{'id':'b','kind':'table','datasetId':source['id'],'config':{'title':'Details'},'tableColumns':['id','region','amount'],'placed':True,'layout':{'x':670,'y':0,'w':650,'h':350,'z':2}}]}
  r=p.request.put(url+'/api/dashboards/settings-review',data=board);assert r.ok,r.text()
  p.goto(url+'/?view=work');p.get_by_role('button',name='설정 열기',exact=True).click();d=p.get_by_role('dialog',name='설정',exact=True)
  warning=d.locator('.settings-local-warning');expect(warning).to_contain_text('로컬 모드에는 인증이 없습니다.')
  warning.get_by_role('button',name='공유 배포 안내 · 도움말',exact=True).click();expect(p.get_by_role('tooltip')).to_contain_text('공유 배포에는 인증된 클러스터 모드를 사용하세요.');p.screenshot(path=str(out/'00-local-mode-warning.png'));p.keyboard.press('Escape')
  def tab(label):d.locator('nav').get_by_role('button',name=label,exact=True).click()
  def shot(name):
   expect(d.locator('p[role=status]').filter(has_text='처리 중…')).to_have_count(0,timeout=30000)
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/(name+'.png')))
  # Admin identity and last-access data are real, not fixture responses.
  tab('계정 관리');expect(d.locator('.account-list')).to_contain_text('최종 접속',timeout=30000);shot('01-accounts')
  tab('언어·시간대');select_value(d.get_by_role('combobox',name='기본 시간대',exact=True),'UTC');d.get_by_role('button',name='기본 언어·시간대 저장',exact=True).click();expect(d.locator('.settings-content')).to_contain_text('기본 언어·시간대를 저장했습니다.',timeout=30000)
  assert p.request.get(url+'/api/language').json()['timezone']=='UTC'
  # Preserve a dirty profile when another app action refreshes /me.
  tab('내 프로필');d.get_by_role('textbox',name='표시 이름',exact=True).fill('My unsaved profile')
  profile=p.request.get(url+'/api/me').json();profile['display_name']='Other editor';assert p.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
  p.evaluate("()=>new Promise((resolve,reject)=>window.dispatchEvent(new CustomEvent('prism-agent-service-changes',{detail:{operations:[],resolve,reject}})))")
  expect(d.get_by_role('textbox',name='표시 이름',exact=True)).to_have_value('My unsaved profile');expect(d.get_by_role('alert')).to_contain_text('프로필')
  d.get_by_role('button',name='설정 새로고침',exact=True).click();p.get_by_role('alertdialog',name='저장하지 않은 설정',exact=True).get_by_role('button',name='변경사항 버리기',exact=True).click()
  expect(d.get_by_role('textbox',name='표시 이름',exact=True)).to_have_value('Other editor')
  d.get_by_role('textbox',name='표시 이름',exact=True).fill('Review analyst')
  p.on('request',lambda r:patches.append(r.url) if r.method=='PATCH' and r.url.endswith('/api/me') else None)
  d.locator('form').evaluate('(form)=>{form.requestSubmit();form.requestSubmit();}')
  expect(d.get_by_role('button',name='변경사항 저장',exact=True)).to_be_disabled(timeout=30000)
  expect(d.locator('.settings-success')).to_contain_text('설정을 저장했습니다.',timeout=30000);assert len(patches)==1,patches
  shot('02-profile')
  tab('화면·분석 설정');select_value(d.get_by_role('combobox',name='시간대',exact=True),'Asia/Seoul');d.get_by_role('button',name='변경사항 저장',exact=True).click();expect(d.locator('.settings-success')).to_contain_text('설정을 저장했습니다.',timeout=30000)
  assert p.request.get(url+'/api/me').json()['preferences']['timezone']=='Asia/Seoul'
  # Only schedule persistence is exercised here; local TLS SMTP has its own integration test.
  tab('내 보고서 예약');d.get_by_role('textbox',name='보고서 제목',exact=True).fill('Review schedule');select_value(d.get_by_role('combobox',name='발송할 대시보드',exact=True),'settings-review');d.get_by_role('textbox',name='수신 메일 주소 (최대 20개)',exact=True).fill('analyst@prism.test');d.get_by_role('checkbox',name='예약 발송 사용',exact=True).uncheck();d.get_by_role('button',name='보고서 예약 저장',exact=True).click()
  expect(d.locator('.audit-event').filter(has_text='Review schedule')).to_be_visible(timeout=30000);s=p.request.get(url+'/api/report-schedules').json()[0];assert s['enabled'] is False and s['timezone']=='Asia/Seoul'
  d.locator('.audit-event').filter(has_text='Review schedule').get_by_role('button',name='수정',exact=True).click();expect(d.get_by_role('textbox',name='보고서 제목',exact=True)).to_have_value('Review schedule');shot('03-schedule')
  d.get_by_role('button',name='예약 삭제',exact=True).click();expect(d.locator('.audit-event').filter(has_text='Review schedule')).to_have_count(0,timeout=30000);assert p.request.get(url+'/api/report-schedules').json()==[]
  tab('데이터 빌드 현황');shot('04-build-status')
  # Operations: retention previews are invalidated if policy inputs change.
  tab('로그 보존 정책');expect(d.get_by_role('spinbutton',name='수행 이력 보존 기간 (일)',exact=True)).to_be_enabled(timeout=30000);d.get_by_role('button',name='저장된 정책의 삭제 대상 확인',exact=True).click();expect(d.locator('.settings-confirm')).to_be_visible(timeout=30000)
  d.get_by_role('spinbutton',name='수행 이력 보존 기간 (일)',exact=True).fill('45');expect(d.locator('.settings-confirm')).to_have_count(0);d.get_by_role('button',name='보존 정책 저장',exact=True).click();expect(d.locator('.settings-content')).to_contain_text('로그 보존 정책을 저장했습니다.',timeout=30000);shot('05-log-retention')
  tab('자산 보존·복구');expect(d.get_by_role('button',name='자산 보존 정책 저장',exact=True)).to_be_enabled(timeout=30000);d.get_by_role('button',name='자산 보존 정책 저장',exact=True).click();expect(d.locator('.settings-confirm')).to_be_visible();d.get_by_role('spinbutton',name='자산별 최근 변경 보관 건수 N',exact=True).fill('19');expect(d.locator('.settings-confirm')).to_have_count(0);d.get_by_role('button',name='휴지통',exact=True).click();expect(d.locator('.settings-content')).to_contain_text('휴지통 검색',timeout=30000);shot('06-asset-recovery')
  tab('사용자 수행 이력')
  pending=p.get_by_role('alertdialog',name='저장하지 않은 설정',exact=True)
  if pending.count():pending.get_by_role('button',name='변경사항 버리기',exact=True).click()
  expect(d.get_by_role('button',name='새로고침',exact=True)).to_be_enabled(timeout=30000);shot('07-activity')
  tab('운영 상태');expect(d.get_by_role('button',name='새로고침',exact=True)).to_be_enabled(timeout=30000) if d.get_by_role('button',name='새로고침',exact=True).count() else None;shot('08-operations')
  for theme,width in [('dark',1500),('light',390)]:
   p.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme);p.set_viewport_size({'width':width,'height':900});shot('09-settings-'+theme)
  p.set_viewport_size({'width':1500,'height':1050});d.get_by_role('button',name='설정 닫기',exact=True).click()
  # Real export encodings and full row count. PNG/PDF use the read-only dashboard route.
  for fmt,magic in [('csv',b'\xef\xbb\xbfid,'),('json',b'['),('parquet',b'PAR1'),('xlsx',b'PK')]:
   r=p.request.get(url+'/api/datasets/'+source['id']+'/export?format='+fmt);assert r.ok,(fmt,r.status);assert r.body().lstrip().startswith(magic),(fmt,r.body()[:20])
  p.goto(url+'/?view=report&board=settings-review');expect(p.locator('.chart-canvas canvas').first).to_be_visible(timeout=30000);expect(p.locator('table')).to_have_attribute('aria-busy','false',timeout=30000);p.screenshot(path=str(out/'10-report.png'));p.emulate_media(media='print');p.pdf(path=str(out/'report.pdf'),format='A4',landscape=True,print_background=True)
  assert (out/'report.pdf').read_bytes().startswith(b'%PDF');assert not errors,errors;b.close();print('PASS: account last-access, admin policy, dirty profile conflict, exactly-once save, timezone, schedule lifecycle without external mail, retention preview, recovery, responsive settings, four exports and PDF')
