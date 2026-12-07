from browser_navigation import navigation_item
"""Pre-submit analysis feedback and model discovery UI; disposable API only."""
import argparse,json,os,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
KO=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text())
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    rows='x,z,y,group\n'+''.join(f'{i/7 if i>10 else " "},{i%13+.2},{i/3+.7},{"A" if i%2 else "B"}\n' for i in range(80))
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'inferred-numbers.csv','mimeType':'text/csv','buffer':rows.encode()}})
    assert response.ok,response.text();dataset=response.json()
    assert next(c for c in dataset['columns'] if c['name']=='x')['numeric']
    page.goto(args.url.rstrip('/')+'/?view=work')
    navigation_item(page,'통계검정').click()

    page.locator('.method-picker:visible .picker-options button').filter(has=page.get_by_text('대응 t 검정',exact=True)).click()
    run=page.get_by_role('button',name='분석 실행',exact=True)
    expect(run).to_be_enabled(timeout=15000)
    page.get_by_role('checkbox',name='z',exact=True).uncheck()
    expect(page.locator('.analysis-preflight [data-preflight-severity=error]')).to_contain_text('두 컬럼을 하나의 대응',timeout=15000)
    expect(run).to_be_disabled()
    page.get_by_role('checkbox',name='z',exact=True).check()
    expect(run).to_be_enabled(timeout=15000)
    run.click();expect(page.locator('.analysis-meta')).to_be_visible(timeout=30000)
    page.get_by_role('button',name='설정 열기',exact=True).click()
    page.locator('.settings-dialog nav').get_by_role('button',name='AI 모델 설정',exact=True).click()
    base=page.get_by_label('OpenAI 호환 API 기본 주소',exact=False);base.fill('http://models.example/v1')
    assert base.evaluate('(n)=>n.checkValidity()')
    calls=[]
    def discover(route):
        calls.append(route.request.post_data_json)
        route.fulfill(json={'models':['local-text','local-vision']})
    page.route('**/api/ai-models/discover',discover)
    page.get_by_role('button',name='모델 목록 조회',exact=True).click()
    page.get_by_label(KO['Discovered models'],exact=True).select_option('local-text')
    expect(page.get_by_label('모델 ID',exact=True)).to_have_value('local-text')
    page.get_by_label('모델 ID',exact=True).fill('manual-model')
    assert 'api_key' not in calls[0]
    page.get_by_label('API 키 (필요한 경우)',exact=False).fill('synthetic-token')
    page.get_by_role('button',name='모델 목록 조회',exact=True).click()
    expect(page.get_by_label(KO['Discovered models'],exact=True)).to_be_visible()
    assert calls[-1]['api_key']=='synthetic-token'
    page.unroute('**/api/ai-models/discover')
    page.route('**/api/ai-models/discover',lambda route:route.fulfill(status=422,headers={'X-Prism-Error-Code':'ai_host_blocked'},json={'detail':'untrusted secret-token'}))
    page.get_by_role('button',name='모델 목록 조회',exact=True).click()
    expect(page.locator('.agent-models-message[role=alert]')).to_contain_text('PRISM_AI_ALLOWED_HOSTS')
    expect(page.locator('.agent-models-message[role=alert]')).not_to_contain_text('secret-token')
    assert not errors,errors
    browser.close()
    print('PASS: inferred DOUBLE features, pre-submit rejection/recovery, real paired test; HTTP URI, model discovery with/without token and manual model ID')
