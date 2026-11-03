"""Real local API + isolated Docker Python + browser preparation smoke test.

Run against a disposable catalog, built frontend and configured Python image:
python scripts/preparation-qa.py --url http://127.0.0.1:18082
"""
import argparse
import csv
import io
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18082');args=parser.parse_args()
stream=io.StringIO();writer=csv.writer(stream)
writer.writerow(['매출','비용','지역']+[f'feature_{i:03d}' for i in range(301)])
for i in range(80):writer.writerow([100+i,40+i,' SEOUL ' if i%2==0 else 'BUSAN']+[i+j for j in range(301)])
target=Path('/tmp/prism-preparation-qa');target.mkdir(exist_ok=True)
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1600,'height':1100});errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'prepare-demo.csv','mimeType':'text/csv','buffer':stream.getvalue().encode()}})
    assert response.ok,response.text();source=response.json()
    page.goto(args.url);page.get_by_role('button',name='데이터 모델링',exact=True).click()
    page.get_by_label('전처리 원본 데이터셋',exact=True).select_option(source['id'])
    page.get_by_label('새 데이터셋 이름',exact=True).fill('GUI 전처리 DEMO')
    page.get_by_label('결과 컬럼 이름',exact=True).fill('이익')
    page.get_by_label('왼쪽 컬럼 검색',exact=True).fill('매출')
    page.get_by_label('왼쪽 컬럼',exact=True).select_option('매출')
    page.get_by_label('연산',exact=True).select_option('-')
    page.get_by_label('오른쪽 컬럼 검색',exact=True).fill('비용')
    page.get_by_label('오른쪽 컬럼',exact=True).select_option('비용')
    page.get_by_role('button',name='수식 적용',exact=True).click()
    page.get_by_role('button',name='단계 추가',exact=True).click()
    page.get_by_label('2단계 작업',exact=True).select_option('replace')
    page.get_by_label('2단계 대상 컬럼 검색',exact=True).fill('지역')
    page.get_by_label('2단계 대상 컬럼',exact=True).select_option('지역')
    page.get_by_label('찾을 문자열 (정규식 아님)',exact=True).fill(' SEOUL ')
    page.get_by_label('바꿀 문자열',exact=True).fill('서울')
    page.get_by_role('button',name='표본 미리보기',exact=True).click()
    page.get_by_role('heading',name='변환 후 표본 · 305개 컬럼').wait_for(timeout=30000)
    assert page.get_by_role('columnheader',name='이익',exact=True).count()==1
    assert page.get_by_role('gridcell',name='서울',exact=True).count()>0
    page.get_by_role('button',name='전체 데이터로 새 데이터셋 생성',exact=True).click()
    page.get_by_role('heading',name='GUI 전처리 DEMO · 80행').wait_for(timeout=30000)
    created=page.request.get(args.url+'/api/datasets').json()
    gui=next(d for d in created if d['name']=='GUI 전처리 DEMO')
    assert gui['id']!=source['id']
    original=page.request.get(args.url+'/api/datasets/'+source['id']).json()
    assert len(original['columns'])==304
    page.get_by_role('button',name='Python 노드 추가',exact=True).click()
    page.get_by_label('새 데이터셋 이름',exact=True).fill('Python 전처리 DEMO')
    page.get_by_label('전처리 Python 코드',exact=True).fill('import pandas as pd\ndata = pd.read_parquet("/input/source.parquet")\nresult = data.assign(이익=data["매출"] - data["비용"])\n')
    page.get_by_role('button',name='표본 미리보기',exact=True).click()
    page.get_by_role('heading',name='변환 후 표본 · 305개 컬럼').wait_for(timeout=60000)
    assert page.get_by_role('columnheader',name='이익',exact=True).count()==1
    page.get_by_role('button',name='GUI 노드 추가',exact=True).click()
    page.get_by_label('결과 컬럼 이름',exact=True).fill('두배이익')
    page.get_by_label('계산 수식 · 직접 편집 가능',exact=True).fill('col("이익") * 2')
    page.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click()
    page.get_by_role('heading',name='변환 후 표본 · 306개 컬럼').wait_for(timeout=60000)
    page.get_by_role('button',name='3번 노드 앞으로',exact=True).click()
    assert page.get_by_label('결과 컬럼 이름',exact=True).input_value()=='두배이익'
    page.get_by_role('button',name='2번 노드 뒤로',exact=True).click()
    page.get_by_role('button',name='3번 노드 삭제',exact=True).click()
    page.locator('.prepare-node').get_by_role('button',name='2. Python 전처리',exact=False).click()
    assert 'pd.read_parquet' in page.get_by_label('전처리 Python 코드',exact=True).input_value()
    for theme in ['light','dark']:
        if page.locator('html').get_attribute('data-theme')!=theme:page.get_by_role('button',name='다크 테마',exact=True).click()
        page.wait_for_timeout(250);page.locator('.prepare-python').scroll_into_view_if_needed();page.screenshot(path=str(target/f'python-{theme}.png'))
    page.get_by_role('button',name='전체 데이터로 새 데이터셋 생성',exact=True).click()
    page.get_by_role('heading',name='Python 전처리 DEMO · 80행').wait_for(timeout=60000)
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile overflow'
    page.get_by_role('button',name='생성한 데이터로 차트 만들기',exact=True).click()
    page.locator('.chart-canvas canvas').first.wait_for(timeout=30000)
    assert not errors,errors
    print(json.dumps({'result':'pass','api':'real local','python':'real isolated Docker pandas','source_columns':304,'result_columns':305,'rows':80,'page_errors':errors},ensure_ascii=False))
    browser.close()
