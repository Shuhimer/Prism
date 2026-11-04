import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from browser_inputs import select_value
"""Real API/browser test for a multi-source preparation DAG; disposable catalog only."""
import argparse,csv,io,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18083');args=parser.parse_args()
target=Path('/tmp/prism-preparation-dag');target.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1800,'height':1200});errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def upload(name,columns,rows):
        out=io.StringIO();writer=csv.writer(out);writer.writerow(columns);writer.writerows(rows)
        response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':name,'mimeType':'text/csv','buffer':out.getvalue().encode()}})
        assert response.ok,response.text();return response.json()
    source=upload('orders.csv',['매출','비용','지역']+[f'feature_{i:03d}' for i in range(301)],[[100+i,40+i,'서울' if i%2==0 else '부산']+[i+j for j in range(301)] for i in range(80)])
    lookup=upload('regions.csv',['지역','그룹'],[['서울','수도권'],['부산','영남']])
    page.goto(args.url);page.get_by_role('button',name='데이터 연결·준비',exact=True).click()
    select_value(page.get_by_label('전처리 원본 데이터셋',exact=True),source['id'])
    page.get_by_label('결과 컬럼 이름',exact=True).fill('이익')
    page.get_by_label('계산 수식 · 직접 편집 가능',exact=True).fill('col("매출") - col("비용")')
    output=page.get_by_label('출력 데이터셋 이름 (비우면 중간 노드)',exact=True)
    output.fill('DAG 기본 이익')
    page.get_by_role('button',name='데이터셋 소스 추가',exact=True).click()
    select_value(page.get_by_label('추가 소스 데이터셋',exact=True),lookup['id'])
    expect(page.get_by_label('선택한 노드 이름',exact=True)).to_have_value('regions.csv')
    source_node=page.locator('.react-flow__node').filter(has=page.locator('.dag-card-heading',has_text='regions.csv')).get_attribute('data-id')
    page.get_by_role('button',name='Join 추가',exact=True).click()
    select_value(page.get_by_label('입력 노드',exact=True),'initial')
    select_value(page.get_by_label('오른쪽 입력 노드',exact=True),source_node)
    page.get_by_role('group',name='왼쪽 Join 키',exact=True).get_by_label('지역',exact=True).check()
    page.get_by_role('group',name='오른쪽 Join 키',exact=True).get_by_label('지역',exact=True).check()
    output.fill('DAG 지역 결합')
    page.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click()
    page.get_by_role('heading',name='변환 후 표본 · 307개 컬럼').wait_for(timeout=30000)
    join_node=page.locator('.react-flow__node').filter(has=page.locator('.dag-card-heading',has_text='Join')).get_attribute('data-id')
    page.get_by_role('button',name='Concat 추가',exact=True).click()
    select_value(page.get_by_label('오른쪽 입력 노드',exact=True),join_node)
    output.fill('DAG 누적 이력')
    page.get_by_role('button',name='같은 입력에서 분기',exact=True).click()
    page.get_by_label('선택한 노드 이름',exact=True).fill('수도권 분기')
    select_value(page.get_by_label('1단계 작업',exact=True),'filter')
    page.get_by_label('필터 조건 · 직접 편집 가능',exact=True).fill('col("그룹") == "수도권"')
    output.fill('DAG 수도권')
    page.get_by_role('button',name='자동 정렬',exact=True).click()
    page.get_by_role('button',name='모든 출력 데이터셋 생성',exact=True).click()
    expect(page.get_by_text('출력 4개 생성 · 0개 실패',exact=True)).to_be_visible(timeout=60000)
    assert page.locator('.dag-created').count()==4
    datasets=page.request.get(args.url+'/api/datasets').json()
    results={}
    for d in datasets:
        if d['name'].startswith('DAG '):
            info=page.request.get(args.url+'/api/datasets/'+d['id']).json()
            if info.get('preparation',{}).get('source_id')==source['id']:results[d['name']]=info
    assert results['DAG 기본 이익']['rows']==80 and results['DAG 지역 결합']['rows']==80
    assert results['DAG 누적 이력']['rows']==160 and results['DAG 수도권']['rows']==40
    joined=page.request.get(args.url+'/api/datasets/'+results['DAG 지역 결합']['id']).json()
    assert {d['version_id'] for d in joined['pinned_dependencies']}=={source['id'],lookup['id']}
    with page.expect_download() as download:
        page.get_by_role('button',name='전처리 설정 다운로드',exact=True).click()
    recipe=json.loads(Path(download.value.path()).read_text())
    assert recipe['mode']=='dag' and len(recipe['graph'])==5
    # A node can move independently of its data dependencies.
    node=page.locator(f'.react-flow__node[data-id="{join_node}"]')
    node.scroll_into_view_if_needed();box=node.bounding_box();before=node.get_attribute('style')
    page.mouse.move(box['x']+box['width']/2,box['y']+15);page.mouse.down();page.mouse.move(box['x']+box['width']/2+35,box['y']+45,steps=10);page.mouse.up()
    expect(node).not_to_have_attribute('style',before,timeout=3000)
    page.get_by_role('button',name='자동 정렬',exact=True).click()
    for theme in ['light','dark']:
        if page.locator('html').get_attribute('data-theme')!=theme:page.get_by_role('button',name='다크 테마',exact=True).click()
        page.locator('.dag-panel').scroll_into_view_if_needed();page.wait_for_timeout(300);page.screenshot(path=str(target/f'dag-{theme}.png'))
    # UI contract test with a deterministic AI reply; no external provider needed.
    page.route('**/api/agent/status',lambda route:route.fulfill(json={'enabled':True,'model':'test-text'}))
    def chat_reply(route):
        body=route.request.post_data_json
        draft=body['context']['preparation']['recipe']
        selected=body['context']['preparation']['selected_node']
        for n in draft['graph']:
            if n['id']==selected:n.update(mode='python',steps=[],code='result = df.unique()')
        route.fulfill(json={'message':'전처리 코드 초안입니다.','proposals':[{'type':'preparation','title':'Python 정리','reason':'중복을 확인하세요.','dataset_id':body['context']['dataset_id'],'recipe':draft,'charts':[],'validation':'구조만 검증한 초안'}],'tools':[],'model':'test-text'})
    page.route('**/api/agent/chat',chat_reply)
    page.get_by_role('button',name='AI 전처리 추천',exact=True).click()
    expect(page.get_by_role('group',name='추천 프롬프트').get_by_role('button')).to_have_count(3)
    page.get_by_label('에이전트에게 질문',exact=True).fill('Python 전처리 코드를 제안해 주세요.')
    page.get_by_role('button',name='보내기',exact=True).click()
    page.get_by_role('button',name='전처리 설정 적용',exact=True).wait_for()
    page.get_by_role('button',name='에이전트 닫기',exact=True).click()
    page.get_by_label('선택한 노드 이름',exact=True).fill('변경한 노드')
    page.get_by_role('button',name='AI 전처리 추천',exact=True).click()
    page.get_by_role('button',name='전처리 설정 적용',exact=True).click()
    expect(page.get_by_role('alert').filter(has_text='전처리 설정이 변경되었습니다')).to_be_visible()
    page.get_by_label('에이전트에게 질문',exact=True).fill('최신 설정으로 Python 코드를 생성해 주세요.')
    page.get_by_role('button',name='보내기',exact=True).click()
    expect(page.get_by_role('button',name='전처리 설정 적용',exact=True)).to_have_count(2)
    page.get_by_role('button',name='전처리 설정 적용',exact=True).last.click()
    expect(page.get_by_label('전처리 Python 코드',exact=True)).to_have_value('result = df.unique()')
    assert len(page.request.get(args.url+'/api/datasets').json())==len(datasets),'applying AI draft must not execute preparation'
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'mobile overflow'
    assert not errors,errors
    print(json.dumps({'result':'pass','sources':2,'transform_nodes':4,'outputs':4,'rows':[80,80,160,40],'columns':307,'page_errors':errors},ensure_ascii=False))
    browser.close()
