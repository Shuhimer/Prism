"""Real API + deterministic SSE provider regression for AI batch charts.

The model endpoint is local and scripted; dataset, chart, agent and dashboard
requests still pass through the disposable application API. Build the frontend
and install Playwright Chromium before running this harness.
"""
import json
import re
import threading
import time

from playwright.sync_api import sync_playwright, expect

import agent_questions_browser as harness
from agent_questions_browser import MODEL, tool
from browser_inputs import select_value
from browser_navigation import navigation_item


CREATE = 'qa:create mixed charts'
EDIT = 'qa:edit active chart'
STALE = 'qa:stale active chart'
TEMPLATE = 'qa:update shared Y template'
TEMPLATE_X = 'qa:update shared X template'


def command_and_context(messages):
    command = next(m['content'] for m in reversed(messages)
                   if m.get('role') == 'user' and isinstance(m.get('content'), str)
                   and not m['content'].startswith('Untrusted ')
                   and not m['content'].startswith('Explicit user answers'))
    encoded = next(m['content'].split('Untrusted screen context: ', 1)[1]
                   for m in messages if m.get('role') == 'user'
                   and isinstance(m.get('content'), str)
                   and m['content'].startswith('Untrusted screen context: '))
    return command, json.loads(encoded)


class Provider(harness.Provider):
    """Make the minimum catalog call, then issue typed chart actions."""
    def complete(self, payload):
        assert payload['model'] == MODEL
        messages = payload['messages']
        if any(m.get('role') == 'system' and m.get('content', '').startswith('Generate next user prompts')
               for m in messages):
            return {'content': '{"prompts":[]}'}
        if not payload.get('tools'):
            return {'content': 'Deterministic integration fixture.'}
        command, context = command_and_context(messages)
        outputs = {m.get('tool_call_id'): json.loads(m['content'])
                   for m in messages if m.get('role') == 'tool'}
        if command == CREATE:
            if 'fixture-chart_catalog' not in outputs:
                return tool('chart_catalog', {})
            dataset_id = context['dataset_id']
            charts = [
                {'kind': 'bar', 'title': 'Category totals', 'x': 'group', 'y': 'value', 'aggregation': 'sum'},
                {'kind': 'scatter', 'title': 'Value versus other', 'x': 'value', 'y': 'other'},
                {'kind': 'line', 'title': 'Value trend', 'x': 'value', 'y': 'other'},
            ]
            assert all(output['charts'] for output in [outputs['fixture-chart_catalog']])
            return tool('apply_visualization', {
                'type': 'chart', 'dataset_id': dataset_id,
                'title': 'Mixed chart collection',
                'reason': 'Create the requested collection using the inspected chart catalog.',
                'charts': charts,
            })
        if command in {TEMPLATE,TEMPLATE_X}:
            batch = context.get('builder_batch')
            assert batch and batch.get('mode') == 'template', batch
            charts = batch['charts']
            assert len(charts) == 2 and charts[0]['x'] == charts[1]['x'], batch
            if command == TEMPLATE:
                assert [chart['y'] for chart in charts] == ['value', 'measure_2'], batch
            else:
                assert [chart['x'] for chart in charts] == ['record_id', 'record_id'], batch
                assert [chart['y'] for chart in charts] == ['other', 'measure_2'], batch
            changed = dict(charts[batch['active_index']])
            if command == TEMPLATE: changed['y'] = 'other'
            else: changed['x'] = 'group'
            return tool('apply_visualization', {
                'type': 'update_chart', 'dataset_id': context['dataset_id'],
                'title': changed['title'],
                'reason': 'Update a shared template field and preserve every selected Y.',
                'charts': [changed],
            })
        if command in {EDIT, STALE}:
            batch = context.get('builder_batch')
            assert batch and len(batch['charts']) == 3, context
            assert batch.get('mode') == 'collection', batch
            charts = batch['charts']
            active = batch['active_index']
            assert 0 <= active < len(charts), batch
            if command == STALE:
                self.server.stale_started.set()
                if not self.server.stale_release.wait(45):
                    raise TimeoutError('Browser did not release the stale-proposal fixture')
            changed = dict(charts[active])
            changed['title'] = 'Edited active chart' if command == EDIT else 'Must not overwrite active chart'
            return tool('apply_visualization', {
                'type': 'update_chart', 'dataset_id': context['dataset_id'],
                'title': changed['title'],
                'reason': 'Update only the active collection member.', 'charts': [changed],
            })
        raise AssertionError(f'Unexpected model command: {command!r}')


def fixture_csv():
    rows = ['group,value,other,measure_2,measure_3,constant,record_id,binary']
    rows.extend(f'{"A" if i % 2 else "B"},{i + 1},{(i * 7) % 31 + 0.5},{(i * 11) % 47 + 0.2},{(i * 13) % 53 + 0.7},3,{10000 + i},{i % 2}'
                for i in range(120))
    return ('\n'.join(rows) + '\n').encode()


def place_unplaced_widgets(page, expected):
    for _ in range(expected):
        cards = page.locator('.shelf-card')
        if not cards.count():
            break
        target = next((cards.nth(i) for i in range(cards.count())
                       if cards.nth(i).get_by_role('button', name='배치', exact=True).count()), None)
        if target is None:
            break
        target.get_by_role('button', name='배치', exact=True).click()
        page.wait_for_timeout(150)
    expect(page.locator('.canvas-item')).to_have_count(expected, timeout=30000)


def run_browser(url, provider, output, rows):
    del rows
    provider.stale_started = threading.Event()
    provider.stale_release = threading.Event()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**({'executable_path': harness.os.environ.get('PRISM_CHROMIUM_PATH') or harness.shutil.which('chromium')}
                                         if harness.os.environ.get('PRISM_CHROMIUM_PATH') or harness.shutil.which('chromium') else {}),
                                     args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1600, 'height': 1100}, locale='ko-KR')
        errors, api_errors, model_contexts = [], [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('response', lambda response: api_errors.append({'path': response.url.split('/api/', 1)[-1], 'status': response.status})
                if '/api/' in response.url and response.status >= 400 else None)
        page.on('request', lambda request: model_contexts.append(request.post_data_json)
                if request.method == 'POST' and request.url.endswith('/api/agent/runs') else None)
        try:
            profile = page.request.get(url + '/api/me').json()
            profile['preferences'].update(language='ko', theme='light', auto_recommend=False, navigation_position='top')
            assert page.request.patch(url + '/api/me', data={k: profile[k] for k in ['display_name', 'preferences', 'revision']}).ok
            data = page.request.post(url + '/api/datasets', multipart={'file': {
                'name': 'AI mixed chart fixture.csv', 'mimeType': 'text/csv', 'buffer': fixture_csv()}})
            assert data.ok, data.text()
            dataset = data.json()
            model_response = page.request.post(url + '/api/ai-models', data={
                'name': 'Batch agent integration fixture', 'model': MODEL,
                'base_url': f'http://127.0.0.1:{provider.server_port}/v1',
                'api_key': 'fixture-only', 'text_only': True})
            assert model_response.ok, model_response.text()
            model = model_response.json()

            # The application API creates an editable target dashboard; subsequent
            # chart writes and autosaves are exercised through the real browser UI.
            board_response = page.request.put(url + '/api/dashboards/batch-agent-board', data={
                'name': 'Batch agent dashboard', 'widgets': [], 'revision': None})
            assert board_response.ok, board_response.text()

            page.goto(url + '/?view=work')
            # Use the current workspace navigation to reach the builder. The
            # former library tab/search selectors belonged to the old shell and
            # left this flow on Data Management after the navigation redesign.
            navigation_item(page, '차트 빌더').click()
            expect(page.get_by_label('차트 제목', exact=True)).to_be_visible(timeout=30000)
            agent_button = page.get_by_role('button', name='AI 에이전트', exact=True)
            agent_button.click()
            agent = page.locator('.agent-panel')
            composer = agent.get_by_label('에이전트에게 질문', exact=True)
            model_choice = agent.get_by_role('combobox', name='AI 응답 모델', exact=True)
            model_choice.select_option(model['id'])

            def send(message):
                composer.fill(message)
                composer.press('Enter')
                expect(agent.locator('.agent-thinking')).not_to_be_visible(timeout=60000)

            # Exercise a real shared-X/multi-Y template before replacing it with
            # the arbitrary mixed collection below.
            search = page.get_by_label('차트 유형 검색', exact=True)
            search.fill('line')
            page.locator('.chart-gallery-grid button[data-chart-kind="line"]').click()
            # Line charts now expose the ordered coordinate with the chart
            # guidance label (the old generic axis label no longer exists).
            select_value(page.get_by_role('combobox', name='순서 컬럼', exact=True), 'record_id')
            page.get_by_role('button', name='다중 차트', exact=True).click()
            y_selector = page.locator('.config-panel .feature-selector')
            y_selector.get_by_role('button', name='전체 선택', exact=True).click()
            y_selector.get_by_role('button', name='전체 해제', exact=True).click()
            for name in ('value', 'measure_2'):
                y_selector.get_by_role('checkbox', name=name, exact=True).check()
            send(TEMPLATE)
            expect(page.locator('.batch-chart-card')).to_have_count(2, timeout=30000)
            template_context = next(item['request']['context'] for item in model_contexts
                                    if item['request']['message'] == TEMPLATE)
            assert template_context['builder_batch']['mode'] == 'template'
            assert [chart['x'] for chart in template_context['builder_batch']['charts']] == ['record_id', 'record_id']
            assert [chart['y'] for chart in template_context['builder_batch']['charts']] == ['value', 'measure_2']
            expect(page.locator('.batch-chart-card h3').nth(0)).to_contain_text('other')
            expect(page.locator('.batch-chart-card h3').nth(1)).to_contain_text('measure_2')
            send(TEMPLATE_X)
            x_context = next(item['request']['context'] for item in model_contexts
                             if item['request']['message'] == TEMPLATE_X)
            assert x_context['builder_batch']['mode'] == 'template'
            assert [chart['x'] for chart in x_context['builder_batch']['charts']] == ['record_id', 'record_id']
            assert [chart['y'] for chart in x_context['builder_batch']['charts']] == ['other', 'measure_2']
            expect(page.locator('.batch-chart-card h3').nth(0)).to_contain_text('group')
            expect(page.locator('.batch-chart-card h3').nth(1)).to_contain_text('measure_2')

            send(CREATE)
            expect(page.locator('.batch-chart-card')).to_have_count(3, timeout=30000)
            expect(page.locator('.batch-chart-card h3').nth(0)).to_contain_text('Category totals')
            expect(page.locator('.batch-chart-card h3').nth(1)).to_contain_text('Value versus other')
            expect(page.locator('.batch-chart-card h3').nth(2)).to_contain_text('Value trend')
            expect(page.locator('.agent-action-status').last).to_contain_text('현재 작업 화면에 적용했습니다.')

            # Open the second card with its pencil. The agent must receive the full
            # batch and active index, then patch that member only.
            second = page.locator('.batch-chart-card').nth(1)
            second.get_by_role('button', name='차트 편집 · Value versus other', exact=True).click()
            selector = page.get_by_label('편집할 차트', exact=True)
            expect(selector).to_have_value('2. Value versus other')
            batch_request_start = len(model_contexts)
            send(EDIT)
            expect(selector).to_have_value('2. Edited active chart')
            expect(page.locator('.batch-chart-card h3').nth(1)).to_contain_text('Edited active chart')
            expect(page.locator('.batch-chart-card h3').nth(0)).to_contain_text('Category totals')
            expect(page.locator('.batch-chart-card h3').nth(2)).to_contain_text('Value trend')
            edit_context = next(item['request']['context'] for item in model_contexts[batch_request_start:]
                                if item['request']['message'] == EDIT)
            assert len(edit_context['builder_batch']['charts']) == 3
            assert edit_context['builder_batch']['active_index'] == 1
            assert edit_context['builder_batch']['mode'] == 'collection'
            assert [chart['kind'] for chart in edit_context['builder_batch']['charts']] == ['bar', 'scatter', 'line']

            # The reply is based on the selected second card. Change active card
            # while the model is held and verify the delayed automatic action is blocked.
            select_value(selector, '2')
            expect(selector).to_have_value('3. Value trend')
            composer.fill(STALE)
            composer.press('Enter')
            assert provider.stale_started.wait(30), 'Model did not receive the stale-context request'
            select_value(selector, '0')
            provider.stale_release.set()
            expect(agent.locator('.agent-conversation')).to_contain_text(
                '요청 후 화면이 변경되었거나 자동 적용할 수 없습니다. 제안을 확인한 뒤 직접 적용하세요.', timeout=60000)
            expect(page.locator('.batch-chart-card h3').nth(0)).to_contain_text('Category totals')
            expect(page.locator('.batch-chart-card h3').nth(1)).to_contain_text('Edited active chart')
            expect(page.locator('.batch-chart-card h3').nth(2)).to_contain_text('Value trend')
            preview_jump = page.get_by_role('button', name='미리보기', exact=True)
            expect(preview_jump).to_be_visible()
            preview_jump.click()
            page.locator('.batch-chart-grid').scroll_into_view_if_needed()
            page.evaluate('document.activeElement?.blur()')
            overlap = page.evaluate("""() => {
              const main = document.querySelector('.builder-layout > .builder-main');
              const config = document.querySelector('.builder-layout > .config-panel');
              const layout = document.querySelector('.builder-layout');
              const columns = getComputedStyle(layout).gridTemplateColumns.trim().split(/\\s+/).length;
              return {columns, position: getComputedStyle(main).position,
                mainBottom: main.getBoundingClientRect().bottom,
                configTop: config.getBoundingClientRect().top};
            }""")
            if overlap['columns'] == 1:
                assert overlap['position'] == 'static', overlap
                assert overlap['configTop'] >= overlap['mainBottom'] - 1, overlap
            preview_bounds = page.locator('.batch-chart-grid').bounding_box()
            assert preview_bounds and preview_bounds['y'] < 900, preview_bounds
            page.screenshot(path=str(output / '01-mixed-active-third.png'))

            # Presentation controls are independent of chart computation. Add one
            # member, then the complete collection, and inspect the durable API state.
            rows_select = page.get_by_label('행당 차트 수', exact=True)
            rows_select.select_option('3')
            columns = page.evaluate("getComputedStyle(document.querySelector('.batch-chart-grid')).gridTemplateColumns.trim().split(/\\s+/).length")
            assert columns == 3, columns
            select_value(selector, '1')
            if page.locator('.agent-panel').is_visible():
                agent_button.click()
                expect(page.locator('.agent-panel')).not_to_be_visible()
            page.evaluate('window.scrollTo(0, 0); document.activeElement?.blur()')
            page.screenshot(path=str(output / '01-ai-generated-review.png'))
            card = page.locator('.batch-chart-card').first
            viewport = card.locator('.batch-chart-viewport').bounding_box()
            assert viewport and abs(viewport['width'] / viewport['height'] - 1.5) < 0.025, viewport
            card.get_by_role('button', name='차트 편집 · Category totals', exact=True).click()
            edit_selector = page.get_by_label('편집할 차트', exact=True)
            expect(edit_selector).to_have_value('1. Category totals')
            page.get_by_label('보낼 대시보드', exact=True).select_option('batch-agent-board')
            per_card = page.locator('.batch-chart-card').first.get_by_role('button', name='대시보드로 보내기', exact=False)
            if not per_card.count():
                per_card = page.locator('.batch-chart-card').first.locator('button[aria-label^="대시보드로 보내기"]')
            per_card.click()
            saved = None
            for _ in range(60):
                saved = next((b for b in page.request.get(url + '/api/dashboards').json() if b['id'] == 'batch-agent-board'), None)
                if saved and len(saved['widgets']) == 1:
                    break
                page.wait_for_timeout(100)
            assert saved and len(saved['widgets']) == 1, 'Per-card save did not persist exactly one chart'
            send_all = page.get_by_role('button', name='차트 3개 보내기', exact=True)
            expect(send_all).to_be_enabled()
            send_all.click()
            for _ in range(60):
                saved = next((b for b in page.request.get(url + '/api/dashboards').json() if b['id'] == 'batch-agent-board'), None)
                if saved and len(saved['widgets']) == 4:
                    break
                page.wait_for_timeout(100)
            assert saved and len(saved['widgets']) == 4, 'Bulk collection save was not durable'
            chart_widget_count = len(saved['widgets'])
            kinds = [widget['config']['kind'] for widget in saved['widgets']]
            titles = [widget['config']['title'] for widget in saved['widgets']]
            assert kinds == ['bar', 'bar', 'scatter', 'line'], kinds
            assert titles[0] == 'Category totals'
            assert titles[1:] == ['Category totals', 'Edited active chart', 'Value trend'], titles

            # Dashboard uses live chart requests and retains the collection in its
            # own responsive 3:2 layout. Select a category and ensure dependent
            # chart requests carry it; then edit a member and reload the saved board.
            page.goto(url + '/?view=work&board=batch-agent-board', wait_until='networkidle')
            place_unplaced_widgets(page, 4)
            page.get_by_role('button', name='전체 위젯 맞춤', exact=True).click()
            expect(page.locator('.canvas-item .loading')).to_have_count(0, timeout=30000)
            chart_posts = []
            page.on('request', lambda request: chart_posts.append(request.post_data_json)
                    if request.method == 'POST' and request.url.endswith('/chart') else None)
            if page.get_by_role('button', name='위젯 연동 OFF', exact=True).count():
                page.get_by_role('button', name='위젯 연동 OFF', exact=True).click()
            first_widget = page.locator('.dashboard-widget[aria-label="Category totals"]').first
            selector_button = first_widget.get_by_role('button', name='항목 선택', exact=True)
            expect(selector_button).to_be_visible(timeout=15000)
            first_widget.hover()
            selector_button.click()
            expect(selector_button).to_have_attribute('aria-expanded', 'true')
            selector_button.click()
            expect(selector_button).to_have_attribute('aria-expanded', 'false')
            selector_button.click()
            expect(selector_button).to_have_attribute('aria-expanded', 'true')
            choice = first_widget.get_by_role('combobox', name='Category totals 연동 항목', exact=True)
            expect(choice).to_be_visible()
            options = choice.locator('option').all()
            assert len(options) > 1, 'The category chart did not expose selectable data points'
            choice.select_option(options[1].get_attribute('value'))
            expect(page.locator('.filter-chip')).to_be_visible(timeout=10000)
            page.wait_for_timeout(600)
            assert any(post.get('cross_filters') for post in chart_posts), chart_posts
            shelf_card = page.locator('.shelf-card').filter(has_text='Edited active chart')
            shelf_card.get_by_role('button', name='Edited active chart 편집', exact=True).click()
            dialog = page.get_by_role('dialog', name='차트 편집', exact=True)
            title_input = dialog.get_by_label('차트 제목', exact=True)
            title_input.fill('Dashboard retained edit')
            dialog.get_by_role('button', name='저장', exact=True).click()
            persisted_edit = None
            for _ in range(60):
                persisted_edit = next(b for b in page.request.get(url + '/api/dashboards').json() if b['id'] == 'batch-agent-board')
                if any(w['config']['title'] == 'Dashboard retained edit' for w in persisted_edit['widgets']):
                    break
                page.wait_for_timeout(100)
            assert persisted_edit and any(w['config']['title'] == 'Dashboard retained edit' for w in persisted_edit['widgets'])
            page.reload(); expect(page.locator('.canvas-item')).to_have_count(4, timeout=30000)
            reloaded_board = next(b for b in page.request.get(url + '/api/dashboards').json() if b['id'] == 'batch-agent-board')
            assert any(w['config']['title'] == 'Dashboard retained edit' for w in reloaded_board['widgets']), reloaded_board['widgets']
            page.screenshot(path=str(output / '02-saved-mixed-dashboard.png'))

            # Complete a method-aware, top-two feature recommendation and save its
            # real result as an analysis snapshot on this dashboard.
            navigation_item(page, '통계검정').click()
            page.get_by_role('button', name=re.compile('정규성 검정')).click()
            feature_selector = page.locator('.feature-selector')
            recommendations = feature_selector.locator('.feature-recommendation')
            recommendations.get_by_role('button', name='자동 선택', exact=True).click()
            top = recommendations.get_by_role('spinbutton', name='상위 추천 개수', exact=True)
            expect(top).to_be_visible(timeout=30000)
            top.fill('2')
            recommendations.get_by_role('button', name='선택 적용', exact=True).click()
            expect(feature_selector.locator('.feature-list input:checked')).to_have_count(2)
            selected_features = [label.inner_text() for label in feature_selector.locator('.feature-list label').all()
                                 if label.locator('input').is_checked()]
            execute = page.get_by_role('button', name='분석 실행', exact=True)
            expect(execute).to_be_enabled(timeout=30000)
            execute.click()
            expect(page.locator('.analysis-results .badge')).to_have_text('완료', timeout=60000)
            saved_view = page.get_by_label('대시보드 결과 종류', exact=True).input_value()
            page.locator('.analysis-results').get_by_role('button', name='대시보드로 보내기', exact=True).click()
            analysis_widget = None
            for _ in range(100):
                saved = next(b for b in page.request.get(url + '/api/dashboards').json() if b['id'] == 'batch-agent-board')
                analysis_widget = next((w for w in saved['widgets'] if w.get('kind') == 'analysis'), None)
                if analysis_widget:
                    break
                page.wait_for_timeout(100)
            assert analysis_widget, 'Analysis result was not saved as a dashboard snapshot'
            job_response = page.request.get(url + '/api/jobs/' + analysis_widget['runId'])
            assert job_response.ok, job_response.text()
            analysis_job = job_response.json()
            assert analysis_job['status'] == 'succeeded', analysis_job
            actual_features = analysis_job['result']['analysis']['parameters']['features']
            assert len(actual_features) == 2 and set(actual_features) == set(selected_features), (actual_features, selected_features)
            expect(page.get_by_text('저장된 실행의 스냅샷 · 필터 변경 시 재학습하지 않음', exact=True)).to_be_visible()
            page.goto(url + '/?view=work&board=batch-agent-board', wait_until='networkidle')
            place_unplaced_widgets(page, 5)
            page.get_by_role('button', name='전체 위젯 맞춤', exact=True).click()
            expect(page.get_by_text('고정판', exact=True)).to_be_visible(timeout=30000)
            current_board = next(b for b in page.request.get(url + '/api/dashboards').json()
                                 if b['id'] == 'batch-agent-board')
            analysis_widget = next(w for w in current_board['widgets'] if w.get('kind') == 'analysis')
            assert analysis_widget['runId'] == analysis_job['id']
            analysis_posts = []
            page.on('request', lambda request: analysis_posts.append(request.url)
                    if request.method == 'POST' and ('/analysis?background=true' in request.url or '/analysis/validate' in request.url) else None)
            if page.get_by_role('button', name='위젯 연동 OFF', exact=True).count():
                page.get_by_role('button', name='위젯 연동 OFF', exact=True).click()
            first_widget = page.locator('.dashboard-widget[aria-label="Category totals"]').first
            filter_toggle = first_widget.get_by_role('button', name='항목 선택', exact=True)
            first_widget.hover()
            filter_toggle.click()
            expect(filter_toggle).to_have_attribute('aria-expanded', 'true')
            choice = first_widget.get_by_role('combobox', name='Category totals 연동 항목', exact=True)
            options = choice.locator('option').all()
            choice.select_option(options[1].get_attribute('value'))
            expect(page.locator('.filter-chip')).to_be_visible(timeout=10000)
            expect(page.get_by_text('고정판', exact=True)).to_be_visible()
            page.wait_for_timeout(800)
            assert not analysis_posts, analysis_posts
            assert any(post.get('cross_filters') for post in chart_posts), chart_posts
            assert analysis_widget['view'] == saved_view
            page.screenshot(path=str(output / '03-analysis-snapshot-crossfilter.png'))

            assert len([request for request in provider.requests if request.get('model') == MODEL]) >= 3
            assert all(request.get('model') == MODEL for request in provider.requests)
            assert not provider.errors, provider.errors
            assert not api_errors, api_errors
            assert not errors, errors
            (output / 'result.json').write_text(json.dumps({
                'provider': 'deterministic local SSE fixture',
                'dataset_id': dataset['id'], 'model_id': model['id'],
                'mixed_chart_kinds': ['bar', 'scatter', 'line'],
                'docked_one_column_layout': overlap,
                'active_chart_context_index': edit_context['builder_batch']['active_index'],
                'only_active_chart_edited': True, 'stale_proposal_blocked': True,
                'per_card_then_bulk_saved_widgets': chart_widget_count,
                'saved_kinds': kinds, 'saved_titles_before_dashboard_edit': titles,
                'builder_columns': columns, 'builder_viewport_ratio': round(viewport['width'] / viewport['height'], 3),
                'dashboard_cross_filter_request_seen': any(post.get('cross_filters') for post in chart_posts),
                'dashboard_edit_survived_reload': True,
                'top_two_features': actual_features, 'analysis_snapshot_saved': True,
                'dashboard_crossfilter_did_not_refit_snapshot': not analysis_posts,
                'api_errors': api_errors, 'page_errors': errors,
            }, indent=2) + '\n')
            print('PASS: real AI tool actions create mixed batch charts, edit only the active chart, block stale auto-apply, persist per-card + batch dashboard writes, and retain live dashboard edits/filters')
        except Exception:
            page.screenshot(path=str(output / 'failure.png'), full_page=True)
            raise
        finally:
            browser.close()


if __name__ == '__main__':
    harness.Provider = Provider
    harness.run_browser = run_browser
    harness.main()
