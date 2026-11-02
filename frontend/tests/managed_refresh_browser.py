"""Synthetic managed-refresh UX regression; requires Vite + Playwright/Chromium.
Run: python frontend/tests/managed_refresh_browser.py --url http://127.0.0.1:5181
No production credentials or remote data. Screenshots go to /tmp/prism-managed-*.
"""
import argparse
import copy
import json
from collections import Counter
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://127.0.0.1:5181')
args = parser.parse_args()
source = dict(id='managed', name='DEMO SQL', connection='approved', table='main.facts', current_version_id='v1',
              status='succeeded', source_as_of=None, freshness='unknown', last_success_at='2026-11-02T00:00:00Z',
              next_due_at=None, refresh_interval_seconds=None, last_error=None)
state = dict(fail=False, attempt=0, source=source, history=[], requests=Counter(), bodies=[], creates=[])
columns = [dict(name='region', dtype='VARCHAR', numeric=False, missing=0, unique=2),
           dict(name='amount', dtype='DOUBLE', numeric=True, missing=0, unique=2)]
config = dict(kind='bar', title='DEMO chart', x='region', y='amount', group='', size='', aggregation='sum',
              bins=15, color='#6c5ce7', filter_column='', filter_op='contains', filter_value='')
widgets = []
for i, kind in enumerate(['chart', 'chart', 'table', 'agent']):
    widgets.append(dict(id=f'w{i}', kind=kind, placed=True, datasetId='managed', config=dict(config, title=f'DEMO {kind} {i}'),
                        tableColumns=['region', 'amount'], agentColumns=['amount'], agentPrompt='Explain synthetic totals',
                        layout=dict(x=(i % 2) * 500, y=(i // 2) * 330, w=480, h=310, z=i+1), wide=False))
board = dict(id='board', name='Managed refresh DEMO', widgets=widgets)

def dataset():
    return dict(id='managed', name='DEMO SQL', created_at='2026-11-02', rows=2, column_count=2,
                columns=columns, summary=[], managed_source=copy.deepcopy(source))

def handle(route):
    path = route.request.url.split('/api')[-1]
    method = route.request.method
    body = route.request.post_data_json if route.request.post_data else {}
    state['requests'][path] += 1
    if path == '/capabilities': result = dict(mode='local')
    elif path == '/datasets': result = [dataset()]
    elif path == '/datasets/managed': result = dataset()
    elif path == '/managed-sources' and method == 'POST':
        state['creates'].append(body)
        result = dict(source, id='new-source', name=body['name'])
    elif path == '/managed-sources': result = [copy.deepcopy(source)]
    elif path == '/managed-sources/managed' and method == 'PATCH':
        source['refresh_interval_seconds'] = body['refresh_interval_seconds']
        source['next_due_at'] = '2026-11-02T00:05:00Z' if body['refresh_interval_seconds'] else None
        result = copy.deepcopy(source)
    elif path.startswith('/managed-sources/') and path.endswith('/refresh'):
        state['attempt'] += 1
        source['status'] = 'queued'
        result = dict(id=f'job{state["attempt"]}', status='queued', result=None, error=None)
        route.fulfill(status=202, json=result)
        return
    elif path == '/connectors/sql' and method == 'POST':
        state['attempt'] += 1
        state['bodies'].append(('snapshot', path, body))
        route.fulfill(status=202, json=dict(id=f'job{state["attempt"]}', status='queued', result=None, error=None))
        return
    elif path.startswith('/jobs/job'):
        if state['fail']:
            source.update(status='failed', last_error='스키마가 변경되어 반영을 거부했습니다.')
            status, error = 'failed', source['last_error']
        else:
            source.update(status='succeeded', current_version_id='v2', last_success_at='2026-11-02T00:01:00Z', last_error=None)
            status, error = 'succeeded', None
        state['history'] = [dict(id=path.rsplit('/', 1)[-1], status=status, created_at='2026-11-02T00:01:00Z', error=error)]
        result = dict(id=path.rsplit('/', 1)[-1], status=status, error=error, result=dict(dataset_id='managed'))
    elif path.startswith('/managed-sources/'):
        result = dict(source, versions=[], history=state['history'])
    elif path.endswith('/chart'):
        state['bodies'].append((source['current_version_id'], path, body))
        result = dict(kind=body['kind'], data=[dict(label='A', value=20 if source['current_version_id'] == 'v2' else 10)],
                      source_rows=2, total_rows=2, selections=[], note=f'DEMO {source["current_version_id"]}')
    elif path.endswith('/query'):
        state['bodies'].append((source['current_version_id'], path, body))
        result = dict(rows=[dict(region='A', amount=20 if source['current_version_id'] == 'v2' else 10)], total_rows=2, columns=body['columns'])
    elif path.endswith('/agent-insight'):
        state['bodies'].append((source['current_version_id'], path, body))
        result = dict(text=f'DEMO evidence {source["current_version_id"]}', metadata=dict(rows=2), generated_at='2026-11-02T00:01:00Z', model='mock')
    elif path == '/connectors': result = [dict(name='approved', kind='sqlite', tables=['main.facts'])]
    elif path == '/jobs': result = []
    elif path.startswith('/models?') or path == '/models': result = []
    elif path == '/agent/status': result = dict(enabled=False)
    else: result = {}
    route.fulfill(json=result)

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    page = browser.new_page(viewport=dict(width=1500, height=1100))
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/api/**', handle)
    page.add_init_script('localStorage.setItem("prism.boards.v1", ' + json.dumps(json.dumps([board])) + ')')
    page.goto(args.url + '/?board=board')
    page.get_by_text('DEMO evidence v1', exact=True).wait_for()
    page.locator('.board-source-status > summary').click()
    panel = page.get_by_role('region', name='DEMO SQL 데이터 갱신')
    panel.get_by_text('미확인 · 최신성 보장 없음', exact=True).wait_for()
    assert panel.get_by_text('자동 갱신 꺼짐', exact=True).is_visible()
    before = len(state['bodies'])
    panel.get_by_role('button', name='지금 갱신', exact=True).click()
    page.get_by_text('DEMO evidence v2', exact=True).wait_for()
    page.wait_for_timeout(500)
    assert len([entry for entry in state['bodies'][before:] if entry[1].endswith('/chart')]) >= 2
    assert any(entry[0] == 'v2' and entry[1].endswith('/query') for entry in state['bodies'][before:])
    assert all(w['datasetId'] == 'managed' for w in json.loads(page.evaluate('localStorage.getItem("prism.boards.v1")'))[0]['widgets'])
    # Status-only polling must not regenerate paid AI against the same version.
    ai_before = state['requests']['/datasets/managed/agent-insight']
    page.wait_for_timeout(5300)
    assert state['requests']['/datasets/managed/agent-insight'] == ai_before
    polls_before = state['requests']['/datasets']
    page.evaluate("Object.defineProperty(document, 'hidden', { configurable: true, get: () => true })")
    page.wait_for_timeout(5200)
    assert state['requests']['/datasets'] == polls_before
    page.evaluate("Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange'))")
    panel.locator('summary').click()
    panel.get_by_label('자동 갱신 간격 (분)', exact=True).fill('5')
    panel.get_by_role('button', name='간격 저장', exact=True).click()
    page.wait_for_timeout(250)
    assert source['refresh_interval_seconds'] == 300
    panel.get_by_role('button', name='끄기 선택', exact=True).click()
    panel.get_by_role('button', name='간격 저장', exact=True).click()
    page.wait_for_timeout(250)
    assert source['refresh_interval_seconds'] is None
    state['fail'] = True
    panel.get_by_role('button', name='지금 갱신', exact=True).click()
    panel.get_by_text('갱신 실패 · 이전 반영본 유지', exact=True).wait_for()
    assert source['current_version_id'] == 'v2'
    assert panel.locator('[role=alert]').is_visible()
    assert panel.get_by_text('미확인 · 최신성 보장 없음', exact=True).is_visible()
    assert state['requests']['/datasets/managed/agent-insight'] == ai_before
    for theme in ['light', 'dark']:
        page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
        page.screenshot(path=f'/tmp/prism-managed-{theme}.png')
    # SQL opt-in remains off by default; selectors are searchable.
    page.get_by_role('button', name='데이터 모델링', exact=True).click()
    page.get_by_role('button', name='데이터 연결', exact=True).click()
    page.get_by_label('연결 유형', exact=True).select_option('sqlite')
    page.get_by_label('등록된 연결 검색', exact=True).fill('approved')
    page.get_by_label('등록된 연결', exact=True).select_option('approved')
    page.get_by_label('허용된 테이블 검색', exact=True).fill('facts')
    page.get_by_label('허용된 테이블', exact=True).select_option('main.facts')
    opt_in = page.get_by_role('checkbox', name='갱신 가능한 SQL 데이터셋으로 등록')
    assert not opt_in.is_checked()
    state['fail'] = False
    page.get_by_role('button', name='연결 데이터 가져오기', exact=True).click()
    page.get_by_text('생성 완료 ·', exact=False).wait_for()
    assert not state['creates']
    assert any(entry[1] == '/connectors/sql' and entry[2]['connection'] == 'approved' for entry in state['bodies'])
    opt_in.check()
    assert page.get_by_text('같은 데이터셋의 차트·표에 성공한 전체 재추출을 반영합니다.', exact=False).is_visible()
    page.get_by_role('button', name='연결 데이터 가져오기', exact=True).click()
    page.get_by_text('생성 완료 ·', exact=False).wait_for()
    assert len(state['creates']) == 1
    assert state['creates'][0]['refresh_interval_seconds'] is None
    assert state['creates'][0]['table'] == 'main.facts'
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path='/tmp/prism-managed-mobile.png')
    assert not errors, errors
    browser.close()
print('PASS: synthetic 2 charts + table + AI version invalidation, stable IDs, no AI regeneration on polling/failure, schema failure retention, unknown freshness, schedule/off, searchable SQL opt-in, light/dark; runtime errors 0')
