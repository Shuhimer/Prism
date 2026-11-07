"""Complete HTTP discovery -> encrypted registration -> reload against a local provider."""
import argparse,json,os,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--provider',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    def settings():
        page.goto(args.url.rstrip('/')+'/?view=work')
        page.get_by_role('button',name='설정 열기',exact=True).click()
        page.locator('.settings-dialog nav').get_by_role('button',name='AI 모델 설정',exact=True).click()
    settings()
    content=page.locator('.agent-models-content')
    content.get_by_label('이름',exact=True).fill('Registration QA')
    content.get_by_label('OpenAI 호환 API 기본 주소',exact=False).fill(args.provider+'/v1')
    content.get_by_label('API 키 (필요한 경우)',exact=False).fill('synthetic-registration-token')
    content.get_by_role('button',name='모델 목록 조회',exact=True).click()
    content.get_by_label(json.loads(Path('frontend/src/locales/ko.json').read_text())['Discovered models'],exact=True).select_option('synthetic-text-model')
    content.get_by_label('추론 강도 (Reasoning effort)',exact=True).select_option('high')
    content.get_by_label('추론 강도 (Reasoning effort)',exact=True).scroll_into_view_if_needed()
    page.screenshot(path='/tmp/model-reasoning-effort.png')
    content.get_by_role('button',name='모델 등록',exact=True).click()
    expect(content.get_by_role('heading',name='Registration QA',exact=True)).to_be_visible(timeout=15000)
    registry=page.request.get(args.url+'/api/ai-models').json()
    assert registry['credential_storage_ready'] is True
    model=next(m for m in registry['models'] if m['name']=='Registration QA')
    assert model['reasoning_effort']=='high'
    assert model['has_api_key'] and 'synthetic-registration-token' not in str(registry)
    settings();expect(content.get_by_role('heading',name='Registration QA',exact=True)).to_be_visible()
    content.get_by_role('button',name='수정 Registration QA',exact=True).click()
    effort=content.get_by_label('추론 강도 (Reasoning effort)',exact=True)
    expect(effort).to_have_value('high')
    effort.select_option('')
    content.get_by_role('button',name='변경 저장',exact=True).click()
    expect(content.get_by_role('heading',name='새 모델 등록',exact=True)).to_be_visible(timeout=15000)
    updated=next(m for m in page.request.get(args.url+'/api/ai-models').json()['models'] if m['id']==model['id'])
    assert updated['reasoning_effort'] is None and updated['has_api_key']
    assert page.request.delete(args.url+'/api/ai-models/'+model['id']).ok
    # Missing encryption configuration is visible before a user can submit a token.
    page.route('**/api/ai-models',lambda route:route.fulfill(json={'models':[],'is_admin':True,'credential_storage_ready':False}) if route.request.method=='GET' else route.continue_())
    settings();content.get_by_label('API 키 (필요한 경우)',exact=False).fill('synthetic-registration-token')
    expect(content.get_by_role('alert')).to_contain_text('PRISM_AI_ENCRYPTION_KEY')
    expect(content.get_by_role('button',name='모델 등록',exact=True)).to_be_disabled()
    content.get_by_label('API 키 (필요한 경우)',exact=False).fill('')
    expect(content.get_by_role('button',name='모델 등록',exact=True)).to_be_enabled()
    assert not errors,errors
    browser.close();print('PASS: real HTTP model discovery, token encryption/registration, reload, redaction and missing-key pre-submit guidance')
