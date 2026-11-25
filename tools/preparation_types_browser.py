from browser_navigation import navigation_item
from browser_inputs import open_node_properties, select_value
"""Actual GUI date conversion round trip; disposable local API only."""
import argparse, json, os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000});errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'date-format-qa.csv','mimeType':'text/csv','buffer':b'day,amount\n20261015135204,10\n20261016140205,20\n'}})
    assert response.ok,response.text();source=response.json()
    page.goto(args.url.rstrip('/')+'/?view=work')
    navigation_item(page,'데이터 연결·준비').click()
    select_value(page.get_by_label('전처리 원본 데이터셋',exact=True),source['id'])
    page.locator('.preparation-palette').get_by_role('button',name='자료형 변환',exact=True).click()
    select_value(page.get_by_label('1단계 대상 컬럼',exact=True),'day')
    select_value(page.get_by_label('변환 자료형',exact=True),'datetime')
    page.get_by_label('입력 날짜 형식 (선택)',exact=True).fill('')
    open_node_properties(page);page.get_by_label('출력 데이터셋 이름 (비우면 중간 노드)',exact=True).fill('QA parsed dates')
    for width in [1440,780,390]:
        page.set_viewport_size({'width':width,'height':1000})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
        for control in page.locator('.prepare-steps input:not([type=checkbox]),.prepare-steps select').all():
            assert control.evaluate('(n)=>{const r=n.getBoundingClientRect(),p=n.closest(".prepare-steps").getBoundingClientRect();return r.width>=80 && r.left>=p.left && r.right<=p.right+1}'),width
        page.get_by_label('입력 날짜 형식 (선택)',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=f'/tmp/prism-date-cast-{width}.png')
    page.set_viewport_size({'width':1440,'height':1000})
    page.get_by_role('button',name='설정 적용',exact=True).click()
    page.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click()
    expect(page.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_contain_text('2026-10-15T13:52:04',timeout=30000)
    expect(page.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_contain_text('2026-10-16T14:02:05')
    page.get_by_role('button',name='모든 출력 데이터셋 생성',exact=True).click()
    expect(page.locator('.dag-created')).to_have_count(1,timeout=30000)
    rows=page.request.get(args.url+'/api/datasets').json()
    result=next(d for d in rows if d['name']=='QA parsed dates')
    detail=page.request.get(args.url+'/api/datasets/'+result['id']).json()
    assert next(c for c in detail['columns'] if c['name']=='day')['dtype']=='TIMESTAMP'
    query=page.request.post(args.url+'/api/datasets/'+result['id']+'/query',data={}).json()
    assert [row['day'] for row in query['rows']]==['2026-10-15T13:52:04','2026-10-16T14:02:05'],query
    assert not errors,errors
    browser.close()
    print('PASS: GUI date format at three widths; actual preview, workflow materialization and TIMESTAMP table query; no browser errors')
