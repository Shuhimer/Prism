"""Report settings UI regression with intercepted local schedule/SMTP receipts.
No email is sent. Actual SMTP rendering/delivery is covered by separate sink tests.
"""
import os,json,argparse,sys
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--round',type=int,default=1);args,rest=parser.parse_known_args();sys.argv=[sys.argv[0],*rest]
def run(url,provider,out,rows):
 labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text());L=lambda s:labels.get(s,s)
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=b.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False,theme='dark' if args.round==6 else 'light');assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  schedule={'id':'schedule-ui','name':'Executive daily report','board_id':'board-ui','recipients':['sink@example.test'],'frequency':'daily','interval_minutes':1440,'time_of_day':'09:00','timezone':'Asia/Seoul' if args.round%2 else 'America/New_York','theme':'light','enabled':True,'revision':1,'owner':'local','next_due_at':'2026-12-01T00:00:00Z'}
  savefail=[args.round>=4];smtp={'host':'sink.example.test','port':587,'security':'starttls','username':'sink','sender':'sink@example.test','timeout_seconds':60,'revision':1,'password_set':True};writes=[];fails=[True]
  p.route('**/api/dashboards',lambda r:r.fulfill(json=[{'id':'board-ui','name':'Executive dashboard','widgets':[],'role':'owner'}]))
  def schedules(r):
   if r.request.method=='GET':
    if fails[0]:fails[0]=False;r.fulfill(status=503,json={'detail':'Schedule fixture unavailable'});return
    r.fulfill(json=[schedule]);return
   value=r.request.post_data_json;writes.append(value);r.fulfill(json={**schedule,**value,'revision':schedule['revision']+1})
  p.route('**/api/report-schedules*',schedules);p.route('**/api/report-schedules/*',schedules)
  pending_deliveries=[];hold_deliveries=[False]
  def delivery(r):
   if hold_deliveries[0]:pending_deliveries.append(r)
   else:r.fulfill(json=[])
  p.route('**/api/report-deliveries?*',delivery)
  def smtp_route(r):
   if r.request.method=='GET':r.fulfill(json=smtp)
   else:
    value=r.request.post_data_json;
    if savefail[0]:savefail[0]=False;r.fulfill(status=409,json={'detail':'SMTP fixture conflict'});return
    writes.append(value);smtp.update({k:v for k,v in value.items() if k!='password'});smtp['revision']+=1;r.fulfill(json=smtp)
  p.route('**/api/admin/smtp',smtp_route)
  p.route('**/api/directory/units?*',lambda r:r.fulfill(json={'items':[], 'next_cursor':None}))
  p.route('**/api/directory/people?*',lambda r:r.fulfill(json={'items':[{'subject':'owner2','display_name':'Reviewer'}], 'next_cursor':None}))
  transfers=[]
  def transfer(r):transfers.append(r.request.post_data_json);r.fulfill(json={'transferred':True})
  p.route('**/api/admin/report-schedules/*/transfer',transfer)
  p.goto(url+'/?view=work');p.get_by_role('button',name='설정 열기',exact=True).click();nav=p.locator('.settings-dialog nav');nav.get_by_role('button',name='내 보고서 예약',exact=True).click();content=p.locator('.settings-content');expect(content.get_by_role('alert')).to_contain_text('Schedule fixture unavailable');p.screenshot(path=str(out/'01-load-error-retry.png'));content.get_by_role('button',name='다시 시도',exact=True).click();expect(content.get_by_text('Executive daily report',exact=False)).to_be_visible()
  if args.round>=5:
   hold_deliveries[0]=True;p.wait_for_timeout(10100);assert len(pending_deliveries)==1,len(pending_deliveries);hold_deliveries[0]=False;pending_deliveries[0].fulfill(json=[])
  title=content.get_by_label('보고서 제목',exact=True);title.fill('Unsaved schedule');nav.get_by_role('button',name='내 프로필',exact=True).click();confirm=p.get_by_role('alertdialog',name=L('Unsaved settings'));expect(confirm).to_be_visible();confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(title).to_have_value('Unsaved schedule')
  content.get_by_role('button',name='새 예약',exact=True).click();expect(confirm).to_be_visible();p.screenshot(path=str(out/'02-schedule-draft-confirm.png'));confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(title).to_have_value('Unsaved schedule');content.get_by_role('button',name='수정',exact=True).click();confirm.get_by_role('button',name=L('Discard changes'),exact=True).click();expect(title).to_have_value(schedule['name'])
  title.fill('Saved UI report')
  if args.round>=5:
   content.get_by_role('combobox',name='발송 주기',exact=True).select_option('interval');interval=content.get_by_label('발송 간격 (분)',exact=True);interval.fill('0');content.get_by_role('button',name='보고서 예약 저장',exact=True).click();assert not writes;interval.fill('5')
  content.get_by_role('button',name='보고서 예약 저장',exact=True).evaluate('(button)=>{button.click();button.click();}');expect(content.get_by_role('status').filter(has_text='보고서 예약을 저장했습니다.')).to_be_visible();assert len(writes)==1,writes;assert writes[0]['timezone']==schedule['timezone'] and writes[0]['recipients']==['sink@example.test']
  nav.get_by_role('button',name='SMTP·보고서 운영',exact=True).click();host=content.get_by_label('SMTP 호스트',exact=True);expect(host).to_have_value('sink.example.test');host.fill('edited.example.test');expect(content.get_by_role('button',name='저장된 연결 확인',exact=True)).to_be_disabled();nav.get_by_role('button',name='내 프로필',exact=True).click();expect(confirm).to_be_visible();confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(host).to_have_value('edited.example.test');expect(content.get_by_role('button',name='SMTP 설정 저장',exact=True)).to_be_disabled();expect(content.get_by_role('alert')).to_contain_text(L('Changing the SMTP server or account requires entering the password again.'));content.get_by_label('새 SMTP 비밀번호',exact=True).fill('replacement-fixture-password');content.get_by_role('button',name='SMTP 설정 저장',exact=True).click()
  if args.round>=4:
   expect(content.get_by_role('alert')).to_contain_text('SMTP fixture conflict');content.get_by_role('alert').get_by_role('button',name='다시 시도',exact=True).click();expect(confirm).to_be_visible();confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(host).to_have_value('edited.example.test');expect(content.get_by_label('새 SMTP 비밀번호',exact=True)).to_have_value('replacement-fixture-password');content.get_by_role('button',name='SMTP 설정 저장',exact=True).click()
  expect(content.get_by_role('status')).to_contain_text('SMTP 설정을 저장했습니다.');assert len(writes)==2 and writes[1]['password']=='replacement-fixture-password';expect(content.get_by_role('button',name='저장된 연결 확인',exact=True)).to_be_enabled()
  p.screenshot(path=str(out/'03-smtp-saved.png'))
  if args.round>=2:
   content.get_by_text(L('Transfer report schedule ownership'),exact=True).click();selector=content.get_by_role('combobox',name=L('Report schedule'),exact=True);selector.click();p.get_by_role('option').filter(has_text='Executive daily report').click();owner=content.get_by_role('button',name=L('New owner'),exact=True);owner.click();content.get_by_role('button',name='Reviewer · owner2',exact=True).click();agree=content.get_by_role('checkbox',name=L('I reviewed the recipients and the new owner must have dashboard edit access.'),exact=True);agree.check();nav.get_by_role('button',name='내 프로필',exact=True).click();expect(confirm).to_be_visible();confirm.get_by_role('button',name=L('Keep editing'),exact=True).click();expect(agree).to_be_checked();content.get_by_role('button',name=L('Transfer ownership'),exact=True).evaluate('(button)=>{button.click();button.click();}');expect(content.get_by_role('status').filter(has_text=L('Schedule ownership transferred. Historical deliveries were not resent.'))).to_be_visible();assert len(transfers)==1 and transfers[0]=={'owner':'owner2','revision':1,'recipients_confirmed':True,'resume':False},transfers;p.screenshot(path=str(out/'05-owner-transfer.png'))
  p.set_viewport_size({'width':390,'height':844});p.screenshot(path=str(out/'04-reports-mobile.png'));assert not errors,errors;b.close();print('PASS reports: failure retry, unsaved settings/tab/New/Edit keep-discard, revision save once, timezone/recipients, stored SMTP credential preservation, responsive UI. No email sent.')
harness.run_browser=run
if __name__=='__main__':harness.main()
