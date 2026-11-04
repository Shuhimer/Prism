"""Run only against a disposable local API. Creates then deletes a disabled test schedule."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from browser_inputs import select_value
parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18084');args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(locale='ko-KR',viewport={'width':1440,'height':1100});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(args.url)
 page.get_by_role('button',name='설정 열기',exact=True).click()
 d=page.get_by_role('dialog',name='설정',exact=True)
 d.get_by_role('button',name='내 보고서 예약',exact=True).click()
 d.get_by_label('보고서 제목',exact=True).fill('QA 예약 · 자동 발송 안 함')
 select=d.get_by_label('발송할 대시보드',exact=True)
 select_value(select,page.request.get(args.url+'/api/dashboards').json()[0]['id'])
 d.get_by_label('수신 메일 주소 (최대 20개)',exact=True).fill('test@example.invalid')
 d.get_by_label('예약 발송 사용',exact=True).uncheck()
 with page.expect_response(lambda r:'/api/report-schedules/' in r.url and r.request.method=='PUT') as response:
  d.get_by_role('button',name='보고서 예약 저장',exact=True).click()
 created_id=response.value.json()['id']
 d.get_by_text('보고서 예약을 저장했습니다.',exact=True).wait_for()
 d.get_by_role('button',name='수정',exact=True).last.click()
 d.get_by_role('button',name='보고서 예약 저장',exact=True).click()
 d.get_by_text('보고서 예약을 저장했습니다.',exact=True).wait_for()
 page.locator('.settings-content').evaluate('(e)=>e.scrollTop=0')
 page.screenshot(path=str(root/'docs/images/report-schedule-light.png'))
 for name in ['SMTP·보고서 운영','데이터 빌드 현황','자산 보존·복구','로그 보존 정책','사용자 수행 이력']:
  d.get_by_role('button',name=name,exact=True).click()
  page.wait_for_timeout(500)
  assert d.locator('[role=alert]').count()==0,(name,d.inner_text())
  assert d.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')
 assert page.request.delete(args.url+'/api/report-schedules/'+created_id).ok
 assert not errors,errors
 print('pass: schedule create/edit disabled; admin tabs; no errors')
 b.close()
