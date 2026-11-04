"""Real UI panel placement, popup continuity and persistent library sizing."""
import argparse,os,shutil
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    assert page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Panel QA.csv','mimeType':'text/csv','buffer':b'group,x,y\nA,1,2\nB,3,4\n'}}).ok
    page.goto(args.url.rstrip('/')+'/?view=work');page.locator('#library-data-tab').click();page.locator('.dataset-list button').filter(has_text='Panel QA').click()
    library=page.locator('.sidebar-library');initial=library.bounding_box()['height']
    separator=page.get_by_role('separator',name='목록 영역 높이 조절',exact=True)
    separator.focus();separator.press('ArrowDown')
    assert library.bounding_box()['height']<initial
    saved=page.evaluate("JSON.parse(localStorage.getItem('prism.library.layout')).height")
    page.get_by_role('button',name='목록 숨기기',exact=True).click();expect(page.locator('#library-body')).not_to_be_visible()
    page.reload();expect(page.locator('#library-body')).not_to_be_visible()
    page.get_by_role('button',name='데이터·대시보드 목록 펼치기',exact=True).click()
    assert page.evaluate("JSON.parse(localStorage.getItem('prism.library.layout')).height")==saved
    page.get_by_role('button',name='AI 에이전트',exact=True).click();agent=page.locator('.agent-panel')
    expect(agent.locator('form')).to_be_visible()
    expect(agent.get_by_role('button',name='Model suggestion for builder',exact=True)).to_be_visible(timeout=20000)
    assert page.locator('.workspace-body').bounding_box()['x']+page.locator('.workspace-body').bounding_box()['width']<=agent.bounding_box()['x']+1
    assert agent.locator('.agent-prompts').evaluate('(n)=>getComputedStyle(n).position')=='absolute'
    assert agent.locator('.agent-prompts').evaluate('(n)=>getComputedStyle(n).overflowY')=='visible'
    assert agent.locator('.agent-prompts').evaluate('(n)=>n.scrollHeight<=n.clientHeight+1')
    page.screenshot(path='/tmp/agent-docked.png')
    composer=agent.get_by_label('에이전트에게 질문',exact=True);composer.fill('Draft retained')
    expect(agent.locator('.agent-prompts')).to_have_count(0)
    agent.get_by_label('에이전트 표시 방식',exact=True).select_option('float');expect(composer).to_have_value('Draft retained')
    with page.expect_popup() as opened:agent.get_by_label('에이전트 표시 방식',exact=True).select_option('window')
    popup=opened.value;popup.on('pageerror',lambda error:errors.append(str(error)))
    expect(popup.get_by_label('에이전트에게 질문',exact=True)).to_have_value('Draft retained')
    popup.get_by_label('에이전트에게 질문',exact=True).fill('차트 구현해줘')
    popup.get_by_role('button',name='보내기',exact=True).click()
    expect(page.get_by_label('차트 제목',exact=True)).to_have_value('Agent requested chart',timeout=30000)
    expect(popup.get_by_text('현재 작업 화면에 적용했습니다.',exact=True)).to_be_visible()
    popup.close(run_before_unload=True);expect(agent).to_be_visible();expect(agent.get_by_label('에이전트 표시 방식',exact=True)).to_have_value('dock')
    expect(agent.get_by_text('차트 구현해줘',exact=True)).to_be_visible()
    page.evaluate('window.originalOpen=window.open;window.popupCalls=0;window.open=()=>{window.popupCalls++;return null}')
    agent.get_by_label('에이전트 표시 방식',exact=True).select_option('window')
    expect(agent.get_by_role('alert')).to_contain_text('팝업이 차단되었습니다.')
    expect(agent.get_by_label('에이전트 표시 방식',exact=True)).to_have_value('dock')
    page.evaluate('window.open=window.originalOpen')
    agent.get_by_label('에이전트 표시 방식',exact=True).select_option('float')
    agent.get_by_label('에이전트 표시 방식',exact=True).select_option('dock')
    page.set_viewport_size({'width':390,'height':844})
    expect(composer).to_be_in_viewport();assert page.locator('.workspace-body').bounding_box()['y']+page.locator('.workspace-body').bounding_box()['height']<=agent.bounding_box()['y']+1
    page.screenshot(path='/tmp/agent-docked-mobile.png')
    assert not errors,errors
    browser.close();print('PASS: persistent library resize/collapse, non-overlapping dock, transient prompts, floating/popup draft continuity, popup tool application and dock return, mobile split')
