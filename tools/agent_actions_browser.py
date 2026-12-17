"""Real agent tools and current-workspace application with a deterministic provider."""
from browser_navigation import navigation_item
import argparse,os,shutil,time
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    rows='group,x,y\n'+''.join(f'{"A" if i%2 else "B"},{i+1},{i+2}\n' for i in range(12))
    assert page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Agent action QA.csv','mimeType':'text/csv','buffer':rows.encode()}}).ok
    page.goto(args.url.rstrip('/')+'/?view=work');page.locator('#library-data-tab').click();page.locator('.library-search input').fill('Agent action QA');page.locator('.dataset-list button').filter(has_text='Agent action QA').click()
    # The workspace opens on data management; the agent edits the chart builder's chart.
    navigation_item(page,'차트 빌더').click()
    expect(page.get_by_label('차트 제목',exact=True)).to_be_visible()
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    agent=page.locator('.agent-panel')
    expect(agent.locator('.agent-settings')).to_have_count(0)
    expect(agent.locator('form').get_by_role('combobox',name='AI 응답 모델',exact=True)).to_be_visible()
    expect(agent.locator('form')).to_be_visible()
    if agent.locator('.agent-prompts').count()==0:agent.get_by_role('button',name='다음 질문',exact=True).click(timeout=20000)
    expect(agent.get_by_role('button',name='Model suggestion for builder',exact=True)).to_be_visible(timeout=20000)
    assert agent.locator('.agent-conversation').evaluate('(n)=>n.clientHeight')>agent.evaluate('(n)=>n.clientHeight')*.5
    def send(command):
        agent.get_by_label('에이전트에게 질문',exact=True).fill(command)
        agent.get_by_role('button',name='보내기',exact=True).click()
    composer=agent.get_by_label('에이전트에게 질문',exact=True)
    assert composer.evaluate('(n)=>n.clientHeight')<=50
    composer.fill('first');composer.press('Shift+Enter');composer.type('second');composer.press('Alt+Enter');composer.type('third')
    expect(composer).to_have_value('first\nsecond\nthird')
    composer.fill('\n'.join(['line']*8))
    assert composer.evaluate('(n)=>n.clientHeight')<=136
    assert composer.evaluate('(n)=>getComputedStyle(n).overflowY')=='auto'
    composer.fill('차트 구현해줘')
    composer.dispatch_event('keydown',{'key':'Enter','isComposing':True,'keyCode':229,'bubbles':True})
    expect(composer).to_have_value('차트 구현해줘')
    page.route('**/api/agent/runs/*/complete',lambda route:route.fulfill(status=503,json={'detail':'fixture receipt unavailable'}),times=1)
    composer.press('Enter')
    expect(agent.get_by_text('현재 작업 화면에 적용했습니다.',exact=True)).to_have_count(1,timeout=20000)
    expect(page.get_by_label('차트 제목',exact=True)).to_have_value('Agent requested chart')
    expect(agent.get_by_text('화면에는 적용되었지만 작업 이력을 기록하지 못했습니다.',exact=False)).to_be_visible()
    expect(agent.locator('.agent-turn-error')).to_have_count(0)
    def allow_replacement():
        dialog = page.locator('.chart-draft-dialog')
        expect(dialog).to_be_visible(timeout=20000)
        dialog.get_by_role('button', name='변경사항 버리기', exact=True).click()
        expect(dialog).to_have_count(0)

    send('차트 제목을 변경해줘')
    allow_replacement()
    expect(page.get_by_label('차트 제목',exact=True)).to_have_value('Agent edited chart',timeout=20000)
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=20000)
    expect(agent.locator('.agent-prompts')).to_have_count(0)
    agent.get_by_role('button',name='다음 질문',exact=True).click(timeout=20000)
    expect(agent.get_by_role('button',name='Model suggestion for builder',exact=True)).to_be_visible(timeout=20000)
    assert agent.locator('.agent-prompts').evaluate('(e)=>e.scrollHeight<=e.clientHeight+1')
    agent.get_by_role('button',name='추천 알림 닫기',exact=True).click()
    expect(agent.locator('.agent-prompts')).to_have_count(0)
    agent.get_by_role('button',name='다음 질문',exact=True).click()
    expect(agent.get_by_role('button',name='Model suggestion for builder',exact=True)).to_be_visible()
    page.screenshot(path='/tmp/agent-composer.png')
    send('qa:new dashboard')
    allow_replacement()
    expect(page.get_by_role('textbox',name='대시보드 이름',exact=True)).to_have_value('Agent requested dashboard',timeout=20000)
    expect(page.locator('.canvas-item')).to_have_count(2)
    widget=page.locator('.canvas-item').first
    expect(widget.locator('canvas').first).to_be_visible(timeout=20000)
    widget.scroll_into_view_if_needed();page.wait_for_timeout(150)
    widget.focus();widget.press('Shift+F10')
    menu=page.get_by_role('menu',name='객체 작업',exact=True)
    expect(menu.get_by_role('menuitem',name='위젯 편집',exact=True)).to_be_enabled()
    page.screenshot(path='/tmp/object-context-menu.png')
    menu.press('End');expect(menu.get_by_role('menuitem',name='위젯 삭제',exact=True)).to_be_focused()
    menu.press('Escape');expect(menu).not_to_be_visible()
    widget.locator('.canvas-item-bar').click(button='right')
    menu.get_by_role('menuitem',name='미배치 목록으로 이동',exact=True).click()
    expect(page.locator('.canvas-item')).to_have_count(1)
    shelf=page.locator('.shelf-card').filter(has_text='Agent requested chart')
    shelf.click(button='right')
    menu.get_by_role('menuitem',name='배치',exact=True).click()
    expect(page.locator('.canvas-item')).to_have_count(2)
    # Dashboard suggestions are scoped to a selected chart (agent_prompts_browser covers that path);
    # with no chart selected the board offers none instead of generic page prompts.
    if agent.locator('.agent-prompts').count()==0:agent.get_by_role('button',name='다음 질문',exact=True).click(timeout=20000)
    expect(agent.locator('.agent-prompts')).to_contain_text('추천할 다음 질문이 없습니다.',timeout=20000)
    expect(agent.get_by_role('button',name='Model suggestion for dashboard',exact=True)).to_have_count(0)
    expect(agent.get_by_text('차트 구현해줘',exact=True)).to_be_visible()
    send('qa:add chart');expect(page.locator('.canvas-item')).to_have_count(3,timeout=20000)
    expect(agent.get_by_text('현재 작업 화면에 적용했습니다.',exact=True)).to_have_count(4)
    for _ in range(100):
        boards=page.request.get(args.url+'/api/dashboards').json()
        saved=next((b for b in boards if b['name']=='Agent requested dashboard'),None)
        if saved and len(saved['widgets'])==3:break
        time.sleep(.1)
    else:raise AssertionError('Applied dashboard was not saved')
    send('qa:update dashboard')
    expect(page.get_by_role('textbox',name='대시보드 이름',exact=True)).to_have_value('Agent renamed dashboard',timeout=20000)
    # Off-screen widgets render lazily; fit the board so every widget's content mounts.
    fit=page.get_by_role('button',name='전체 위젯 맞춤',exact=True)
    if fit.count():fit.click()
    expect(page.locator('.canvas-item').get_by_role('heading',name='Updated dashboard chart',exact=True)).to_be_visible()
    # Explicit filtering also works after the user disabled widget linking.
    agent.get_by_role('button',name='에이전트 닫기',exact=True).click()
    page.get_by_role('button',name='위젯 연동 ON',exact=True).click()
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    send('qa:filter')
    expect(page.locator('.filter-chip').filter(has_text='AI 조건')).to_be_visible(timeout=20000)
    expect(page.get_by_role('button',name='위젯 연동 ON',exact=True)).to_be_visible()
    send('qa:suggest');expect(agent.get_by_text('qa:suggest',exact=True)).to_be_visible()
    expect(agent.locator('.agent-thinking')).not_to_be_visible(timeout=20000)
    expect(page.locator('.canvas-item')).to_have_count(3)
    draft=agent.locator('.agent-proposal').filter(has=page.get_by_role('button',name='미배치 위젯에 추가',exact=True)).last
    draft.get_by_role('button',name='미배치 위젯에 추가',exact=True).click()
    expect(draft.get_by_role('button',name='미배치 위젯에 추가',exact=True)).to_have_count(0)
    expect(page.locator('.canvas-item')).to_have_count(3)
    with page.expect_request(lambda request:request.method=='POST' and request.url.endswith('/api/agent/runs')):send('qa:stale')
    expect(agent.get_by_role('button',name='AI 모델 관리',exact=True)).to_be_disabled()
    expect(agent.get_by_role('combobox',name='AI 응답 모델',exact=True)).to_be_disabled()
    navigation_item(page,'데이터 탐색').click()
    expect(agent.get_by_text('요청 후 화면이 변경되었거나 자동 적용할 수 없습니다. 제안을 확인한 뒤 직접 적용하세요.',exact=True)).to_be_visible(timeout=20000)
    held=[]
    page.route('**/api/datasets/*',lambda route:held.append(route) if route.request.method=='GET' and '/table' not in route.request.url else route.continue_())
    send('qa:create chart')
    for _ in range(200):
        if held:break
        page.wait_for_timeout(50)
    assert held,'Expected dataset loading before chart application'
    navigation_item(page,'차트 빌더').click()
    for route in held:route.continue_()
    page.unroute('**/api/datasets/*')
    expect(agent.locator('.agent-thinking')).not_to_be_visible(timeout=20000)
    expect(agent.get_by_text('요청 후 화면이 변경되었거나 자동 적용할 수 없습니다. 제안을 확인한 뒤 직접 적용하세요.',exact=True)).to_have_count(2)
    send('qa:autonomous report')
    expect(agent.locator('.agent-execution').last).to_be_visible(timeout=20000)
    expect(page.get_by_role('textbox',name='대시보드 이름',exact=True)).to_have_value('Autonomous computed report',timeout=30000)
    expect(page.locator('.canvas-item')).to_have_count(3)
    expect(agent.locator('.agent-thinking')).not_to_be_visible(timeout=20000)
    for _ in range(100):
        saved=next((b for b in page.request.get(args.url+'/api/dashboards').json() if b['name']=='Autonomous computed report'),None)
        if saved and len(saved['widgets'])==3:break
        time.sleep(.1)
    else:raise AssertionError('Autonomous report not persisted')
    analysis=next(w for w in saved['widgets'] if w['kind']=='analysis')
    job=page.request.get(args.url+'/api/jobs/'+analysis['runId']).json()
    assert job['status']=='succeeded' and job['result']['analysis']['tables']
    assert analysis['view']=='table' and analysis['placed']
    assert len([w for w in saved['widgets'] if w['kind']=='chart'])==2
    execution=agent.locator('.agent-execution').last
    execution.locator('summary').click()
    expect(execution.get_by_text('Inspect dataset metadata',exact=True).first).to_be_visible()
    assert 'PRIVATE_TEST_REASONING' not in agent.inner_text()
    assert execution.locator('[data-phase=verified]').count()>=4
    page.screenshot(path='/tmp/agent-execution-progress.png')
    execution.locator('summary').click()
    page.screenshot(path='/tmp/agent-autonomous-report.png')
    for width,height in [(1440,700),(390,844)]:
        page.set_viewport_size({'width':width,'height':height})
        expect(agent.get_by_role('button',name='에이전트 닫기',exact=True)).to_be_in_viewport()
        expect(agent.get_by_label('에이전트에게 질문',exact=True)).to_be_in_viewport()
        assert agent.locator('.agent-conversation').evaluate('(n)=>n.clientHeight')>agent.evaluate('(n)=>n.clientHeight')*.3
        page.screenshot(path=f'/tmp/agent-chat-{width}.png')
    assert not errors,errors
    browser.close();print('PASS: Enter send, Shift/Alt+Enter newlines, IME guard, 1–5-line scrolling, text-to-action recovery, real tool chart create/edit, dashboard create/update/persistence, linking-OFF filter application, manual apply deduplication, response/load stale-context protection, retained chat, responsive composer, autonomous real analysis → charts + analysis dashboard persistence')
