"""Deterministic DEMO report + browser QA against mocked APIs (never production data).
Run a frontend server first, then: python scripts/report-rich-qa.py --url http://127.0.0.1:5178
Requires Python playwright and Chromium; generates docs/images/report-rich-{light,dark}.png.
"""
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
note('insights','## 검토 포인트 · 데모\n- 4분기는 성수기 계수를 반영했습니다.\n- 채널 구성을 선택하면 추세와 거래 표가 함께 바뀝니다.\n- 실제 사업 성과를 의미하지 않습니다.\n\n**범위** 2026.01–12 / 합성 거래 1,440건\n**출처** 이 스크립트의 결정적 생성식',1120,424,304,280)
board = dict(id='rich-demo',name='2026 사업 성과 보고 · DEMO',widgets=widgets)
dataset = dict(id='demo',name='DEMO · 합성 거래 1,440건',rows=len(rows),column_count=5,
               columns=[dict(name=name,dtype='DOUBLE' if name in ['매출','이익'] else 'VARCHAR',numeric=name in ['매출','이익'],unique=len(set(r[name] for r in rows)),missing=0) for name in rows[0]],summary=[])
profile = dict(subject='local',workspace='local',display_name='보고서 작성자',role='admin',status='active',revision=1,mode='local',authentication='local',can_manage_accounts=True,bootstrap_admin=True,preferences=dict(theme='light',timezone='Asia/Seoul',default_page='builder',auto_recommend=False))
queries = []
chart_queries = []
def filtered(conditions):
    return [row for row in rows if all(c.get('operator') != 'in' or row.get(c['column']) in c.get('values',[]) for c in conditions)]
def route(route):
    path = route.request.url.split('/api')[-1]
    body = route.request.post_data_json if route.request.method in {'POST','PUT','PATCH'} else {}
    if path == '/me':
        if route.request.method == 'PATCH': profile.update(route.request.post_data_json)
        result = profile
    elif path == '/capabilities': result = dict(mode='local')
    elif path == '/dashboards': result = [board]
    elif path.startswith('/dashboards/') and route.request.method=='PUT':
        board.update(body);board['revision']=(board.get('revision') or 0)+1;result=board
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
    else: result = {}
    route.fulfill(json=result)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page = browser.new_page(locale='ko-KR',viewport=dict(width=1600,height=1000))
    page.route('**/api/**',route)
    page.add_init_script('localStorage.setItem("prism.boards.v1", '+json.dumps(json.dumps([board],ensure_ascii=False))+')')
    errors=[]
    page.on('pageerror',lambda error: errors.append(str(error)))
    page.goto(args.url+'/?board=rich-demo')
    page.get_by_role('button',name='보고 보기',exact=True).wait_for()
    # Search recovery and precision geometry.
    page.get_by_role('searchbox',name='위젯 검색').fill('no-such-object')
    page.get_by_role('button',name='검색 조건 초기화',exact=True).click()
    assert page.locator('.shelf-card').count()==9
    page.locator('.canvas-item-bar').first.click()
    coordinate=page.get_by_role('spinbutton',name='X 위치',exact=True)
    coordinate.fill('')
    assert not coordinate.evaluate('(e)=>e.checkValidity()')
    width=page.get_by_role('spinbutton',name='너비',exact=True)
    width.fill('179')
    assert not width.evaluate('(e)=>e.checkValidity()')
    width.fill('20001')
    assert not width.evaluate('(e)=>e.checkValidity()')
    width.fill('464')
    coordinate.fill('1000001')
    assert not coordinate.evaluate('(e)=>e.checkValidity()')
    coordinate.fill('-20')
    page.get_by_role('button',name='적용',exact=True).click()
    assert page.locator('.canvas-item.selected').evaluate('(e)=>parseFloat(e.style.left)')==-20
    coordinate.fill('0')
    page.get_by_role('button',name='적용',exact=True).click()
    assert page.locator('.canvas-item.selected').count()==1
    # Content dialog: initial focus, Tab containment, Esc and exact trigger restoration.
    trigger=page.locator('.canvas-content-actions button').first
    trigger.click()
    assert page.get_by_role('dialog').evaluate('(e)=>e.contains(document.activeElement)')
    page.keyboard.press('Shift+Tab')
    assert page.get_by_role('dialog').evaluate('(e)=>e.contains(document.activeElement)')
    page.keyboard.press('Escape')
    assert page.get_by_role('dialog').count()==0
    assert trigger.evaluate('(e)=>e===document.activeElement')
    page.get_by_role('button',name='보고 보기',exact=True).click()
    page.locator('.chart-canvas canvas').first.wait_for()
    page.wait_for_function('[...document.querySelectorAll(".chart-canvas")].length === 4 && [...document.querySelectorAll(".chart-canvas")].every(e=>e.querySelector("canvas"))')
    page.wait_for_timeout(450)
    assert page.locator('.canvas-item').count()==9
    assert page.locator('.canvas-item-bar,.canvas-resize,.canvas-geometry,.object-shelf,.canvas-content-actions').count()==0
    stage=page.locator('.canvas-stage').bounding_box()
    for item in page.locator('.canvas-item').all():
        b=item.bounding_box()
        assert b['x']>=stage['x'] and b['y']>=stage['y'] and b['x']+b['width']<=stage['x']+stage['width']+1 and b['y']+b['height']<=stage['y']+stage['height']+1
    target=root/'docs/images'; target.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(target/'report-rich-light.png'))
    page.locator('td.selectable-cell').first.click()
    assert page.locator('.filter-chip').count()==1
    page.wait_for_timeout(350)
    assert any(q.get('cross_filters') for q in chart_queries), 'cross-filter request was not sent'
    page.keyboard.press('Escape')
    assert page.get_by_role('button',name='보고 보기',exact=True).evaluate('(e)=>e===document.activeElement')
    assert page.locator('.filter-chip').count()==1
    page.get_by_role('button',name='전체 초기화',exact=True).click()
    page.get_by_role('button',name='다크 테마',exact=True).click()
    page.get_by_role('button',name='보고 보기',exact=True).click()
    page.wait_for_timeout(450)
    page.screenshot(path=str(target/'report-rich-dark.png'))
    # Compact 1440px view must still show every object and preserve readable 90%+ scale.
    page.set_viewport_size(dict(width=1440,height=1000))
    page.wait_for_timeout(150)
    zoom=int(page.locator('.canvas-controls>span').nth(1).inner_text().rstrip('%'))
    assert zoom >= 90, zoom
    page.keyboard.press('Escape')
    for name in ['차트 편집', '표 편집']:
        button=page.get_by_role('button',name=name,exact=True).first
        button.click()
        assert page.get_by_role('dialog').evaluate('(e)=>e.contains(document.activeElement)')
        page.keyboard.press('Escape')
        assert page.get_by_role('dialog').count()==0
        assert button.evaluate('(e)=>e===document.activeElement')
    # Viewer has no geometry or editing controls; selection/filtering remains available.
    viewer=browser.new_page(locale='ko-KR',viewport=dict(width=1440,height=1000))
    viewer.route('**/api/**',route)
    viewer.route('**/api/dashboards',lambda r:r.fulfill(json=[dict(board,role='viewer')]))
    viewer.add_init_script('localStorage.setItem("prism.boards.v1", '+json.dumps(json.dumps([dict(board,role='viewer')],ensure_ascii=False))+')')
    viewer.goto(args.url+'/?board=rich-demo')
    viewer.get_by_role('button',name='보고 보기',exact=True).wait_for()
    assert viewer.locator('.canvas-item-bar,.canvas-resize,.canvas-geometry,.canvas-content-actions').count()==0
    assert viewer.get_by_role('textbox',name='대시보드 이름').get_attribute('readonly') is not None
    viewer.get_by_role('button',name='보고 보기',exact=True).click()
    viewer.locator('td.selectable-cell').first.click()
    assert viewer.locator('.filter-chip').count()==1
    assert not errors,errors
    print(json.dumps(dict(result='pass',api='mock',objects=9,charts=4,synthetic_rows=len(rows),table_queries=len(queries),page_errors=errors),ensure_ascii=False))
    browser.close()
