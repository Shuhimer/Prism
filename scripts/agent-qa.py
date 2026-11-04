"""Deterministic DEMO report + browser QA against mocked APIs (never production data).
Run a frontend server first, then: python scripts/agent-qa.py --url http://127.0.0.1:5178
Requires Python playwright and Chromium; generates AI chat/report example captures in docs/images/.
"""
import base64
import argparse
import json
from collections import defaultdict
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://127.0.0.1:5178')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
config = dict(kind='bar', title='', x='월', y='매출', group='', size='', aggregation='sum', bins=15, color='#6c5ce7', filter_column='', filter_op='contains', filter_value='')
# 1,440 synthetic transactions: 12 months × 4 regions × 3 channels × 10 orders.
rows = [dict(월=f'{month:02d}월', 지역=region, 채널=channel,
             매출=round((55 + month * 4 + ri * 5 + ci * 8 + order * 2) * (1.14 if month >= 10 else 1), 1),
             이익=round((55 + month * 4 + ri * 5 + ci * 8 + order * 2) * (1.14 if month >= 10 else 1) * (.22 + ci * .025), 1))
        for month in range(1, 13) for ri, region in enumerate(['수도권', '충청', '영남', '호남'])
        for ci, channel in enumerate(['온라인', '직영', '파트너']) for order in range(10)]
widgets = []
def add(id, kind, title, x, y, w, h, **extra):
    widgets.append(dict(id=id, kind=kind, datasetId='demo', placed=True,
                        config=dict(config, title=title), layout=dict(x=x,y=y,w=w,h=h,z=len(widgets)+1), **extra))
def note(id, content, x,y,w,h): add(id,'markdown',id,x,y,w,h,content=content)
total = sum(r['매출'] for r in rows)
profit = sum(r['이익'] for r in rows)
note('kpi-sales', f'누적 매출 · 데모\n# {total/100:,.1f}억원\n12개월 · 거래 1,440건의 합계',0,0,464,112)
note('kpi-profit', f'누적 이익 · 데모\n# {profit/100:,.1f}억원\n평균 이익률 {profit/total:.1%}',480,0,464,112)
note('kpi-q4', f'4분기 매출 비중 · 데모\n# {sum(r["매출"] for r in rows if r["월"] >= "10월")/total:.1%}\n성수기 계수 1.14 적용 · 합성 데이터',960,0,464,112)
for id, title, kind, xcol,ycol,x,y,w,h,color in [
    ('trend','월별 매출 추이 · 백만원','line','월','매출',0,128,704,280,'#6c5ce7'),
    ('region','지역별 매출 비교','bar','지역','매출',720,128,344,280,'#38b9a0'),
    ('channel','채널별 매출 구성','donut','채널','매출',1080,128,344,280,'#68a6f1'),
    ('profit','월별 이익 추이 · 백만원','area','월','이익',0,424,464,280,'#38b9a0')]:
    add(id,'chart',title,x,y,w,h)
    widgets[-1]['config'].update(kind=kind,x=xcol,y=ycol,color=color)
add('details','table','거래 상세 · 합성 데이터',480,424,624,280,tableColumns=['월','지역','채널','매출','이익'])
note('insights','### 검토 포인트 · DEMO\n**범위** 2026.01–12 · 합성 거래 1,440건 · **출처** 이 스크립트의 결정적 생성식\n4분기 성수기 계수 1.14 반영 · 채널 선택 시 추세와 거래 표 연동 · 실제 사업 성과를 의미하지 않습니다.',0,720,1424,120)
board = dict(id='rich-demo',name='2026 사업 성과 보고 · DEMO',widgets=widgets)
dataset = dict(id='demo',name='DEMO · 합성 거래 1,440건',rows=len(rows),column_count=5,
               columns=[dict(name=name,dtype='DOUBLE' if name in ['매출','이익'] else 'VARCHAR',numeric=name in ['매출','이익'],unique=len(set(r[name] for r in rows)),missing=0) for name in rows[0]],summary=[])
queries = []
chart_queries = []
def filtered(conditions):
    return [row for row in rows if all(c.get('operator') != 'in' or row.get(c['column']) in c.get('values',[]) for c in conditions)]
def route(route):
    path = route.request.url.split('/api')[-1]
    body = route.request.post_data_json if route.request.method == 'POST' else {}
    if path == '/capabilities': result = dict(mode='local')
    elif path == '/datasets': result = [dataset]
    elif path == '/datasets/demo': result = dataset
    elif path.endswith('/query'):
        queries.append(body)
        selected = filtered(body.get('filters',[])); start=body.get('offset',0)
        result = dict(rows=[{c:r[c] for c in body['columns']} for r in selected[start:start+body.get('limit',20)]],total_rows=len(selected),columns=body['columns'])
    elif path.endswith('/chart'):
        chart_queries.append(body)
        selected = filtered(body.get('cross_filters',[])); totals=defaultdict(float)
        for r in selected: totals[r[body['x']]] += r[body['y']]
        result = dict(kind=body['kind'],data=[dict(label=k,value=round(v,1)) for k,v in sorted(totals.items())],
                      source_rows=len(selected),total_rows=len(rows),note='DEMO · 합성 데이터',empty=not selected,
                      selections=[dict(label=k,conditions=[dict(column=body['x'],operator='in',values=[k])]) for k in sorted(totals)])
    elif path == '/ai-models': result=dict(is_admin=False,models=[dict(id='text-model',name='빠른 텍스트',scope='personal',model='text-demo',tags=['fast'],text_only=True,vision_status='unsupported',has_api_key=False),dict(id='vision-model',name='이미지 지원',scope='workspace',model='vision-demo',tags=['general'],text_only=False,vision_status='supported',has_api_key=False)])
    elif path == '/agent/status': result = dict(enabled=True,model='DEMO mock provider',timeout_seconds=60)
    elif path == '/jobs/analysis-demo': result=dict(id='analysis-demo',kind='analysis',status='succeeded',result=dict(analysis=dict(parameters={},method='descriptive',source_rows=1440,used_rows=1440,dropped_rows=0,tables=[dict(title='기술 통계',columns=['column','mean'],rows=[dict(column='매출',mean=109.8)])],metrics=[],notes=['DEMO 분석 결과'],plot=None)),error=None)
    elif path == '/agent/chat':
        chat_requests.append(body)
        kind='update_dashboard' if '배치 수정' in body['message'] else 'set_filters' if '수도권' in body['message'] else 'update_chart' if '수정' in body['message'] else 'dashboard'
        proposal=dict(type=kind,title='AI DEMO 성과 보고',reason='합성 데이터로 검증하는 UI 제안입니다.',dataset_id='demo',charts=[] if kind=='set_filters' else [dict(config,title='AI 제안 차트',x='지역',y='매출')],board_id=body['context'].get('board_id'),revision=None)
        if kind=='update_dashboard':
            proposal['charts']=[]
            proposal['widget_updates']=[dict(widget_id='trend',layout=dict(x=0,y=128,w=640,h=280,z=4))]
        if kind=='set_filters': proposal['filters']=[dict(column='지역',operator='in',values=['수도권'])]
        if kind=='update_chart': proposal['widget_id']=body['context'].get('widget_id')
        result=dict(message='**DEMO 응답** · UI 검증용 mock입니다.',proposals=[] if '분석 실행' in body['message'] else [proposal],tools=[dict(name='dataset_metadata',summary='합성 데이터 메타데이터')],model='DEMO mock provider',model_rationale='DEMO: explicit or automatic routing',analysis_jobs=[dict(id='analysis-demo',kind='analysis',status='queued',dataset_id='demo',method='descriptive')] if '분석 실행' in body['message'] else [])
    elif path.endswith('/agent-insight'):
        insight_requests.append(body)
        if path.startswith('/shared-dashboards/'): shared_requests.append(body)
        if hold_insight[0]:
            hold_insight[0]=False
            held_insights.append(route)
            return
        result=dict(text='## DEMO AI 인사이트\n' + ('수도권 필터 범위' if body.get('filters') else '전체 데이터 범위'),metadata=dict(filtered_rows=len(filtered(body.get('filters',[]))),columns=[dict(median_approximate=False)],approximation=dict(median='bounded only for large populations')),model='DEMO mock provider',generated_at='2026-11-02T12:00:00Z')
    else: result = {}
    route.fulfill(json=result)

shared_requests=[]
hold_insight=[False]
held_insights=[]
chat_requests=[]
insight_requests=[]
add('ai-insight','agent','AI 인사이트 · DEMO',1120,424,304,280,agentColumns=['매출','이익'],agentPrompt='주요 패턴 설명')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport=dict(width=1600,height=1100))
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/api/**',route)
    page.add_init_script('localStorage.setItem("prism.boards.v1", '+json.dumps(json.dumps([board],ensure_ascii=False))+')')
    page.goto(args.url+'/?board=rich-demo')
    page.get_by_text('전체 데이터 범위',exact=True).wait_for()
    page.get_by_role('button',name='지역별 매출 비교 AI에게 질문',exact=True).click()
    suggestions=page.get_by_role('group',name='추천 프롬프트').get_by_role('button')
    assert 1 <= suggestions.count() <= 3
    suggestion=suggestions.first.inner_text()
    requests_before=len(chat_requests)
    suggestions.first.click()
    assert page.get_by_label('에이전트에게 질문').input_value()==suggestion
    assert len(chat_requests)==requests_before
    page.get_by_label('에이전트에게 질문').fill('이 차트를 수정해 주세요')
    page.get_by_role('button',name='보내기',exact=True).click()
    page.get_by_role('button',name='수정 적용',exact=True).wait_for()
    assert chat_requests[-1]['context']['widget_id']=='region'
    assert chat_requests[-1]['context']['dataset_id']=='demo'
    page.get_by_role('button',name='수정 적용',exact=True).click()
    page.get_by_role('button',name='에이전트 닫기',exact=True).click()
    assert page.locator('.canvas-item').count()==10
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    page.get_by_label('에이전트에게 질문').fill('수도권 데이터만 보여주세요')
    page.get_by_role('button',name='보내기',exact=True).click()
    hold_insight[0]=True
    page.get_by_role('button',name='연동 필터 적용',exact=True).click()
    page.get_by_role('button',name='에이전트 닫기',exact=True).click()
    page.wait_for_timeout(650)
    assert held_insights, 'older request should be held'
    assert page.locator('.agent-widget').get_by_role('status').count()==1
    assert '전체 데이터 범위' not in page.locator('.agent-insight-body').inner_text()
    assert page.locator('.filter-chip').count()==1
    assert insight_requests[-1]['filters'][0]['values']==['수도권']
    assert '근사 통계 포함' not in page.locator('.agent-widget').inner_text()
    page.get_by_role('button',name='전체 초기화',exact=True).click()
    page.get_by_text('전체 데이터 범위',exact=True).wait_for()
    try: held_insights[0].fulfill(json=dict(text='STALE RESPONSE MUST NOT DISPLAY',metadata={},model='mock',generated_at='2026-11-02T12:00:00Z'))
    except Exception: pass
    page.wait_for_timeout(200)
    assert 'STALE RESPONSE' not in page.locator('.agent-widget').inner_text()
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    page.get_by_label('에이전트에게 질문').fill('배치 수정')
    page.get_by_role('button',name='보내기',exact=True).click()
    page.get_by_role('button',name='수정 적용',exact=True).click()
    page.get_by_role('button',name='에이전트 닫기',exact=True).click()
    assert page.locator('.canvas-item').count()==10
    saved=json.loads(page.evaluate('localStorage.getItem("prism.boards.v1")'))[0]
    assert next(w for w in saved['widgets'] if w['id']=='trend')['layout']['w']==640
    target=root/'docs/images';target.mkdir(parents=True,exist_ok=True)
    page.get_by_role('button',name='보고 보기',exact=True).click()
    page.wait_for_timeout(500)
    if page.get_by_role('button',name='알림 닫기',exact=True).count(): page.get_by_role('button',name='알림 닫기',exact=True).click()
    page.screenshot(path=str(target/'agent-report-light.png'))
    page.keyboard.press('Escape')
    page.get_by_role('button',name='다크 테마',exact=True).click()
    page.get_by_role('button',name='보고 보기',exact=True).click()
    page.wait_for_timeout(400)
    if page.get_by_role('button',name='알림 닫기',exact=True).count(): page.get_by_role('button',name='알림 닫기',exact=True).click()
    page.screenshot(path=str(target/'agent-report-dark.png'))
    page.keyboard.press('Escape')
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    page.get_by_label('에이전트에게 질문').fill('기술 통계 분석 실행')
    page.get_by_role('button',name='보내기',exact=True).click()
    page.get_by_text('DEMO 분석 결과',exact=True).wait_for()
    page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
    page.get_by_label('에이전트에게 질문').fill('새 대시보드를 생성해 주세요')
    page.get_by_role('button',name='보내기',exact=True).click()
    assert 'analysis-demo' in chat_requests[-1]['context']['analysis_job_ids']
    page.get_by_role('button',name='새 대시보드 만들기',exact=True).last.click()
    page.get_by_role('button',name='에이전트 닫기',exact=True).click()
    assert page.get_by_role('textbox',name='대시보드 이름').input_value()=='AI DEMO 성과 보고'
    assert page.locator('.canvas-item').count()==1
    page.locator('#library-boards-tab').click()
    page.locator('.board-list button').first.click()
    # Explicit multimodal model is valid even for a text-only question.
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    page.get_by_role('button',name='AI 모델 관리',exact=True).click()
    page.get_by_role('dialog',name='AI 모델 설정',exact=True).wait_for()
    page.keyboard.press('Escape')
    if page.locator('.agent-settings').get_attribute('open') is None:page.locator('.agent-settings>summary').click()
    page.get_by_label('AI 응답 모델').select_option('vision-model')
    page.get_by_label('에이전트에게 질문').fill('텍스트로 현재 차트를 설명해 주세요')
    page.get_by_role('button',name='보내기',exact=True).click()
    page.get_by_text('DEMO: explicit or automatic routing',exact=False).first.wait_for()
    assert chat_requests[-1]['model_id']=='vision-model'
    assert chat_requests[-1]['images']==[]
    # Upload is the sole source of images. The no-key confirmed model remains usable.
    page.get_by_label('AI 응답 모델').select_option('text-model')
    page.get_by_label('채팅 이미지 첨부').set_input_files(dict(name='demo.png',mimeType='image/png',buffer=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jN1cAAAAASUVORK5CYII=')))
    page.get_by_alt_text('첨부 이미지 1',exact=True).wait_for()
    assert page.get_by_label('AI 응답 모델').input_value()==''
    assert page.locator('option[value="text-model"]').evaluate('(option) => option.disabled')
    if page.locator('.agent-settings').get_attribute('open') is None:page.locator('.agent-settings>summary').click()
    page.get_by_label('AI 응답 모델').select_option('vision-model')
    page.get_by_role('button',name='보내기',exact=True).click()
    page.get_by_alt_text('사용자가 첨부한 이미지 1',exact=True).wait_for()
    page.wait_for_timeout(100)
    assert chat_requests[-1]['images'][0].startswith('data:image/png;base64,')
    assert chat_requests[-1]['message']
    assert 'preview' not in json.dumps(chat_requests[-1]['context'])
    page.locator('.shelf-toggle-row button').click()
    page.locator('.agent-conversation').evaluate('(e) => e.scrollTop=e.scrollHeight')
    page.wait_for_timeout(150)
    if page.get_by_role('button',name='알림 닫기',exact=True).count(): page.get_by_role('button',name='알림 닫기',exact=True).click()
    page.screenshot(path=str(target/'agent-chat-model-images-dark.png'))
    page.get_by_role('button',name='에이전트 닫기',exact=True).click()
    page.get_by_role('button',name='AI 에이전트',exact=True).click()
    page.get_by_alt_text('사용자가 첨부한 이미지 1',exact=True).wait_for()
    viewer=browser.new_page(viewport=dict(width=1440,height=1000))
    viewer.route('**/api/**',route)
    viewer.add_init_script('localStorage.setItem("prism.boards.v1", '+json.dumps(json.dumps([dict(board,role='viewer')],ensure_ascii=False))+')')
    viewer.goto(args.url+'/?board=rich-demo')
    viewer.get_by_role('button',name='AI 에이전트',exact=True).click()
    viewer.get_by_label('에이전트에게 질문').fill('새 대시보드 생성')
    viewer.get_by_role('button',name='보내기',exact=True).click()
    assert viewer.get_by_role('button',name='새 대시보드 만들기',exact=True).is_disabled()
    external=browser.new_page(viewport=dict(width=1440,height=1000))
    external.route('**/api/**',route)
    shared_widget=dict(widgets[-1],datasetId='opaque-dataset',sharedBoardId='grant-demo')
    shared_widget.pop('agentColumns',None);shared_widget.pop('agentPrompt',None)
    shared_board=dict(id='grant-demo',name='외부 공유',role='viewer',shared=True,widgets=[shared_widget])
    external.add_init_script('localStorage.setItem("prism.boards.v1", '+json.dumps(json.dumps([shared_board],ensure_ascii=False))+')')
    external.goto(args.url+'/?shared=grant-demo')
    external.locator('.agent-widget .agent-insight-body').get_by_text('전체 데이터 범위',exact=True).wait_for()
    assert external.get_by_role('button',name='AI 에이전트',exact=True).is_disabled()
    assert shared_requests and set(shared_requests[-1])=={'filters'}
    assert not errors,errors
    print(json.dumps(dict(result='pass',provider='mock only',screenshots=['agent-report-light.png','agent-report-dark.png'],chat_requests=len(chat_requests),insight_requests=len(insight_requests),page_errors=errors),ensure_ascii=False))
    browser.close()
