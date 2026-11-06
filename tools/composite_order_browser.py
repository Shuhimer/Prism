"""Verify ordered multi-column editor against a disposable API."""
import argparse
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value
p=argparse.ArgumentParser();p.add_argument('--url',required=True);args=p.parse_args()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1440,'height':1000});url=args.url
 me=page.request.get(url+'/api/me').json();me['preferences'].update(language='ko',auto_recommend=False);page.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']})
 data='time,sequence,reading\n'+''.join(f'{i//4},{i%4},{i/10}\n' for i in range(100))
 r=page.request.post(url+'/api/datasets',multipart={'file':{'name':'composite-order.csv','mimeType':'text/csv','buffer':data.encode()}});assert r.ok
 page.goto(url+'/?view=work');navigation_item(page,'시계열·변화 탐지').click()
 panel=page.locator('.order-columns:visible');expect(panel).to_be_visible()
 select_value(panel.get_by_role('combobox',name='1. 순서 컬럼',exact=True),'time')
 panel.get_by_role('button',name='순서 컬럼 추가',exact=True).click()
 select_value(panel.get_by_role('combobox',name='2. 순서 컬럼',exact=True),'sequence')
 panel.get_by_role('button',name='위로 2',exact=True).click()
 expect(panel.get_by_role('combobox',name='1. 순서 컬럼',exact=True)).to_have_value('sequence · BIGINT')
 panel.get_by_role('button',name='아래로 1',exact=True).click()
 expect(panel.get_by_role('combobox',name='1. 순서 컬럼',exact=True)).to_have_value('time · BIGINT')
 panel.get_by_role('button',name='순서 컬럼 삭제 2',exact=True).click()
 expect(panel.locator('.order-column-row')).to_have_count(1)
 b.close();print('PASS: add, search/select, reorder and remove order columns')
