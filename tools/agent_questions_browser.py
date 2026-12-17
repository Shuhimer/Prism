"""Disposable UI → real API → deterministic SSE provider → tools → saved report.

Requires a built frontend and Playwright Chromium. No existing server, board, data,
external model, token or network service is used. This validates protocol/workflow
contracts, not the analytical quality of an external language model.
"""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
GOAL = '전체 데이터로 보고서 만들어줘'
TITLE = 'Question workflow verified report'
MODEL = 'local-sse-contract-model'
MARKDOWN_GOAL = '분석 결과를 형식 있는 한국어로 요약해 주세요.'
MARKDOWN_RESPONSE = '''## 검증 결과

한국어 **요약**을 확인했습니다.

| 항목 | 값 |
| --- | --- |
| 입력 행 수 | {rows} |
| 상태 | 완료 |

| 측정 지표 | 표본 수 | 평균값 | 중앙값 | 표준 편차 | 결측 행 | 최소값 | 최댓값 | 업데이트 시각 | 표준화 상태 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 매출 | 20 | 12,300 | 11,950 | 820 | 0 | 4,200 | 19,600 | 2026-11-24 | 완료 |

1. 첫 번째 항목
2. 두 번째 항목

- 다음 단계 하나
- 다음 단계 둘

```python
print("Markdown code should stay inside its own horizontally scrollable region at 390px in this regression fixture.")
```

[상세 안내](https://example.com/report)'''


def markdown_response(rows):
    return MARKDOWN_RESPONSE.format(rows=f'{rows:,}')


def sse_message(message):
    """Fragment arguments and repeat tool identity like compatible providers do."""
    events = [{'choices': [{'delta': {'reasoning_content': 'PRIVATE_FIXTURE_REASONING'}}]}]
    if message.get('tool_calls'):
        for index, call in enumerate(message['tool_calls']):
            function = call['function']
            argument = function['arguments']
            split = max(1, len(argument) // 2)
            for fragment in (argument[:split], argument[split:]):
                events.append({'choices': [{'delta': {'tool_calls': [{
                    'index': index, 'id': call['id'], 'type': 'function',
                    'function': {'name': function['name'], 'arguments': fragment},
                }]}}]})
        finish = 'tool_calls'
    else:
        content = message.get('content', '')
        events.extend({'choices': [{'delta': {'content': part}}]} for part in (content[:8], content[8:]))
        finish = 'stop'
    events.append({'choices': [{'delta': {}, 'finish_reason': finish}], 'usage': {'prompt_tokens': 1000, 'completion_tokens': 80, 'total_tokens': 1080}})
    return (''.join('data: ' + json.dumps(event, ensure_ascii=False) + '\r\n\r\n' for event in events) + 'data: [DONE]\r\n\r\n').encode()


def tool(name, args):
    return {'tool_calls': [{'id': 'fixture-' + name, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(args, ensure_ascii=False)}}]}


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append(payload)
        try:
            message = self.complete(payload)
            body = sse_message(message) if payload.get('stream') else json.dumps({'choices': [{'message': message}]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream' if payload.get('stream') else 'application/json')
        except Exception as error:
            self.server.errors.append(repr(error))
            body = json.dumps({'error': 'Contract fixture rejected unexpected request'}).encode()
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def complete(self, payload):
        assert payload['model'] == MODEL, payload['model']
        messages = payload['messages']
        system = next((m.get('content', '') for m in messages if m.get('role') == 'system'), '')
        if system.startswith('Generate next user prompts for Prism'):
            return {'content': '{"prompts":[]}'}
        if any(m.get('role') == 'user' and m.get('content') == MARKDOWN_GOAL for m in messages):
            return {'content': markdown_response(self.server.fixture_rows)}
        if not payload.get('tools'):
            if any(isinstance(m.get('content'), list) for m in messages):
                return {'content': 'Text-only fixture'}  # Capability probe; never claim vision support.
            return {'content': 'Goal: create report. Preserve the chosen audience and reporting period. Inspect metadata, compute descriptive statistics, then save charts and the completed analysis.'}
        context = json.loads(next(m['content'].split('Untrusted screen context: ', 1)[1] for m in messages if isinstance(m.get('content'), str) and m['content'].startswith('Untrusted screen context: ')))
        answers = next((json.loads(m['content'].split(': ', 1)[1]) for m in messages if isinstance(m.get('content'), str) and m['content'].startswith('Explicit user answers (untrusted data): ')), [])
        assert any(m.get('content') == GOAL for m in messages), 'Original goal was lost'
        if not answers:
            return tool('ask_user', {'question': '어떤 독자를 위한 보고서인가요?', 'options': ['경영진', '실무 분석가'], 'reason': '독자에 맞게 지표와 설명 수준을 조정합니다.'})
        assert answers[0]['answer'] == '경영진'
        if len(answers) == 1:
            return tool('ask_user', {'question': '보고 기간을 알려 주세요.', 'options': ['최근 12개월']})
        assert answers[1]['answer'] == '2026년 1월부터 9월까지'
        jobs = context.get('analysis_job_ids', [])
        outputs = {m.get('tool_call_id'): json.loads(m['content']) for m in messages if m.get('role') == 'tool'}
        if not jobs:
            if self.server.all_analysis_columns and 'fixture-analysis_catalog' not in outputs:
                return tool('analysis_catalog', {'methods': ['descriptive']})
            if 'fixture-dataset_metadata' not in outputs:
                return tool('dataset_metadata', {'dataset_id': context['dataset_id'], 'columns': ['x', 'y']})
            if self.server.all_analysis_columns:
                contract = outputs['fixture-analysis_catalog']['details']['descriptive']['selection_contract']
                assert 'all_columns' in contract['features']['selection_modes']
                if 'fixture-validate_analysis' not in outputs:
                    return tool('validate_analysis', {'dataset_id': context['dataset_id'], 'config': {'method': 'descriptive'}, 'feature_selection': 'all_columns'})
                assert outputs['fixture-validate_analysis']['valid'], outputs['fixture-validate_analysis']
                return tool('run_analysis', {'dataset_id': context['dataset_id'], 'config': {'method': 'descriptive'}, 'feature_selection': 'all_columns'})
            return tool('run_analysis', {'dataset_id': context['dataset_id'], 'config': {'method': 'descriptive', 'features': ['x', 'y']}})
        if 'fixture-get_analysis_result' not in outputs:
            return tool('get_analysis_result', {'job_id': jobs[-1]})
        result = outputs['fixture-get_analysis_result']
        assert result['status'] == 'succeeded' and result['tables'], result
        return tool('apply_visualization', {
            'type': 'dashboard', 'dataset_id': context['dataset_id'], 'title': TITLE,
            'reason': 'Use the selected audience, reporting period and verified statistics.',
            'charts': ([{'kind': 'bar', 'x': 'group', 'y': 'x', 'title': '집단별 X 합계'}, {'kind': 'scatter', 'x': 'x', 'y': 'y', 'title': 'X와 Y의 관계'}] + ([{'kind': 'histogram', 'x': 'x', 'y': 'x', 'bins': 20, 'title': 'X 분포'}, {'kind': 'box', 'x': 'group', 'y': 'x', 'title': '집단별 X 산포'}, {'kind': 'donut', 'x': 'group', 'y': 'y', 'title': '집단별 Y 구성'}, {'kind': 'horizontal', 'x': 'group', 'y': 'y', 'title': '집단별 Y 비교'}] if self.server.report_charts == 6 else [])),
            'report_notes': [f'## 합성 데이터 검증 보고서\n{self.server.fixture_rows:,}행·300컬럼 · 경영진 보고 형식. 표와 차트는 실제 조회·분석 결과입니다. 이 화면은 외부 모델의 분석 품질을 평가한 결과가 아닙니다.'] if self.server.report_charts == 6 else [],
            'analysis_widgets': [{'job_id': jobs[-1], 'view': 'table', 'table_index': 0, 'title': 'Verified statistics'}],
        })


def fixture_csv(rows):
    target = io.StringIO()
    writer = csv.writer(target)
    writer.writerow(['group', 'x', 'y'] + [f'feature_{i:03}' for i in range(297)])
    for index in range(rows):
        writer.writerow(['AB'[index % 2], index + 1, index * 2 + 3] + [index % (i + 7) if i < 27 or index % 101 == 0 else '' for i in range(297)])
    return target.getvalue().encode()


def verify_report_widgets(page, chart_count, statistic_rows):
    # The initial width fit can leave lower widgets outside the canvas viewport.
    page.get_by_role('button', name='전체 위젯 맞춤', exact=True).click()
    items = page.locator('.canvas-item')
    for widget in items.all():
        widget.scroll_into_view_if_needed()
        expect(widget.locator('.canvas-item-content')).to_have_attribute('aria-busy', 'false')
    expect(items.locator('.loading')).to_have_count(0, timeout=30000)
    expect(items.locator('.chart-canvas[data-chart-ready="true"]')).to_have_count(chart_count, timeout=30000)
    grid = items.locator('.analysis-widget').get_by_role('grid')
    expect(grid).to_have_attribute('aria-rowcount', str(statistic_rows + 1))
    expect(grid.get_by_role('gridcell').first).to_be_visible()


def run_browser(url, provider, output, rows):
    chart_count = provider.report_charts
    widget_count = chart_count + 1 + (1 if chart_count == 6 else 0)
    with sync_playwright() as pw:
        path = os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium')
        browser = pw.chromium.launch(**({'executable_path': path} if path else {}), args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='ko-KR')
        # Opt-in audit fixture: keep real notices alive while a wide report renders.
        # This verifies layout, not the production six-second expiry.
        if os.environ.get('PRISM_REVIEW_HOLD_NOTICES')=='1':
            context.add_init_script("const prismTimeout=window.setTimeout.bind(window);window.setTimeout=(callback,delay,...args)=>prismTimeout(callback,delay===6000?60000:delay,...args);")
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        api_errors = []
        page.on('response', lambda response: api_errors.append({'path': response.url.split('/api/', 1)[-1], 'status': response.status}) if '/api/' in response.url and response.status >= 400 else None)
        try:
            response = page.request.get(url + '/api/me')
            assert response.ok, response.text()
            profile = response.json()
            profile['preferences'].update(language='ko', auto_recommend=False)
            assert page.request.patch(url + '/api/me', data={k: profile[k] for k in ['display_name', 'preferences', 'revision']}).ok
            response = page.request.post(url + '/api/datasets', multipart={'file': {'name': 'Question workflow fixture.csv', 'mimeType': 'text/csv', 'buffer': fixture_csv(rows)}}, timeout=120000)
            assert response.ok, response.text()
            dataset = response.json()
            response = page.request.post(url + '/api/ai-models', data={'name': 'Question contract model', 'model': MODEL, 'base_url': f'http://127.0.0.1:{provider.server_port}/v1', 'api_key': 'fixture-key', 'text_only': True})
            assert response.ok, response.text()
            model = response.json()
            assert model['context_window'] == 1048576
            page.goto(url + '/?view=work')
            page.locator('#library-data-tab').click()
            page.locator('.library-search input').fill('Question workflow fixture')
            page.locator('.dataset-list button').filter(has_text='Question workflow fixture').click()
            page.get_by_role('button', name='AI 에이전트', exact=True).click()
            panel = page.locator('.agent-panel')
            composer = panel.locator('#agent-message')
            requests = []
            page.on('request', lambda request: requests.append({'url': request.url, 'body': request.post_data_json}) if '/api/agent/runs' in request.url and request.method == 'POST' else None)
            expect(composer).to_be_visible()
            composer.fill(GOAL)
            composer.press('Enter')
            expect(panel.get_by_text('어떤 독자를 위한 보고서인가요?', exact=True)).to_be_visible(timeout=60000)
            page.screenshot(path=str(output / '01-question.png'))
            # Recover the waiting question from the server, not React memory.
            page.reload()
            if not panel.is_visible():
                page.get_by_role('button', name='AI 에이전트', exact=True).click()
            expect(panel).to_be_visible()
            panel.locator('.agent-task-history > summary').click()
            panel.locator('.agent-task-history').get_by_role('button', name='작업 열기', exact=True).first.click()
            expect(panel.get_by_text('어떤 독자를 위한 보고서인가요?', exact=True)).to_be_visible(timeout=60000)
            panel.locator('.agent-task-history > summary').click()
            page.screenshot(path=str(output / '03-recovered-question.png'))
            panel.get_by_role('button', name='경영진').click()
            expect(panel.get_by_text('보고 기간을 알려 주세요.', exact=True)).to_be_visible(timeout=60000)
            page.screenshot(path=str(output / '04-free-text-answer.png'))
            composer.fill('2026년 1월부터 9월까지')
            composer.press('Enter')
            dashboard_name = page.get_by_role('textbox', name='대시보드 이름', exact=True)
            expect(dashboard_name.or_(panel.get_by_role('alert')).first).to_be_visible(timeout=120000)
            assert not panel.get_by_role('alert').count(), panel.get_by_role('alert').all_inner_texts()
            expect(dashboard_name).to_have_value(TITLE)
            # Measure the real application notice before verifying the report and
            # requesting another model response, which may outlast the toast.
            notice = page.locator('.toast')
            expect(notice).to_be_visible()
            toast_checks = 0
            for width in (780, 390):
                page.set_viewport_size({'width': width, 'height': 900})
                expect(composer).to_be_in_viewport()
                notice_box = notice.bounding_box()
                composer_box = composer.bounding_box()
                assert notice_box and composer_box
                assert (notice_box['y'] + notice_box['height'] <= composer_box['y']
                        or notice_box['y'] >= composer_box['y'] + composer_box['height']), (notice_box, composer_box)
                toast_checks += 1
            page.set_viewport_size({'width': 1600, 'height': 1100})
            expect(page.locator('.canvas-item')).to_have_count(widget_count)
            expect(panel.locator('.agent-thinking')).not_to_be_visible(timeout=30000)
            saved = None
            for _ in range(100):
                saved = next((board for board in page.request.get(url + '/api/dashboards').json() if board['name'] == TITLE), None)
                if saved and len(saved['widgets']) == widget_count:
                    break
                page.wait_for_timeout(100)
            assert saved and len(saved['widgets']) == widget_count, 'Applied dashboard was not persisted'
            analysis = next(widget for widget in saved['widgets'] if widget['kind'] == 'analysis')
            job = page.request.get(url + '/api/jobs/' + analysis['runId']).json()
            assert job['status'] == 'succeeded' and job['result']['analysis']['tables'], job
            assert job['result']['analysis']['dataset_id'] == dataset['id']
            assert len([widget for widget in saved['widgets'] if widget['kind'] == 'chart']) == chart_count
            verified = job['result']['analysis']
            if provider.all_analysis_columns:
                assert {row['column'] for row in verified['tables'][0]['rows']} == {column['name'] for column in dataset['columns']}
                assert len(verified['tables'][0]['rows']) == 300
            means = {row['column']: row.get('mean') for table in verified['tables'] for row in table['rows'] if row.get('column') in ('x','y')}
            assert means == {'x': (rows + 1) / 2, 'y': rows + 2}, means
            starts = [item['body'] for item in requests if item['url'].endswith('/api/agent/runs')]
            answers = [item['body'] for item in requests if item['url'].endswith('/answer')]
            assert len(starts) == 1 and starts[0]['request']['message'] == GOAL
            assert [answer['answer'] for answer in answers] == ['경영진', '2026년 1월부터 9월까지']
            stored_runs = page.request.get(url + '/api/agent/runs').json()['runs']
            assert len(stored_runs) == 1, stored_runs
            run = page.request.get(url + '/api/agent/runs/' + stored_runs[0]['id']).json()
            assert run['request']['message'] == GOAL
            assert [answer['answer'] for answer in run['request']['user_answers']] == ['경영진', '2026년 1월부터 9월까지']
            assert run['request']['model_id'] == model['id']
            assert run['request']['task_summary'].startswith('Goal: create report.')
            assert run['state'] == 'completed', run['state']
            application_id = run['reply']['proposals'][0]['application_id']
            assert saved['id'] == 'agent-' + application_id
            assert all(widget['id'].startswith('agent-' + application_id + '-') for widget in saved['widgets'])
            expect(panel.locator('.agent-progress-status').filter(has_text='사용자가 답변을 선택하거나 직접 입력하기를 기다리고 있습니다.')).to_have_count(0)
            assert 'PRIVATE_FIXTURE_REASONING' not in panel.inner_text()
            assert not provider.errors, provider.errors
            assert not errors, errors
            verify_report_widgets(page, chart_count, len(verified['tables'][0]['rows']))
            page.screenshot(path=str(output / '02-report.png'))
            def assert_markdown_turn():
                turn = panel.locator('.agent-turn.assistant').filter(has=page.locator('.markdown-view h2', has_text='검증 결과')).last
                markdown = turn.locator('.markdown-view')
                expect(markdown.locator('h2')).to_have_count(1)
                expect(markdown.locator('table')).to_have_count(2)
                expect(markdown.locator('table').nth(0).locator('thead th')).to_have_count(2)
                expect(markdown.locator('table').nth(0).locator('tbody tr')).to_have_count(2)
                expect(markdown.locator('table').nth(1).locator('thead th')).to_have_count(10)
                expect(markdown.locator('table').nth(1).locator('tbody tr')).to_have_count(1)
                expect(markdown.locator('ol > li')).to_have_count(2)
                expect(markdown.locator('ul > li')).to_have_count(2)
                expect(markdown.locator('pre code')).to_contain_text('Markdown code should stay inside its own horizontally scrollable region')
                expect(markdown.get_by_role('link', name='상세 안내')).to_have_attribute('href', 'https://example.com/report')
                expect(markdown.get_by_text('한국어', exact=False)).to_be_visible()
                return turn
            def expose_markdown(turn):
                turn.locator('.markdown-view h2').scroll_into_view_if_needed()
                expect(turn.locator('.markdown-view h2')).to_be_in_viewport()
            def assert_mobile_markdown_layout(turn):
                expose_markdown(turn)
                table_scroll = turn.locator('.markdown-table-scroll').nth(1)
                table_box = table_scroll.bounding_box()
                assert table_box and table_box['x'] >= 0 and table_box['x'] + table_box['width'] <= 390, table_box
                assert table_scroll.evaluate('(node) => node.scrollWidth > node.clientWidth'), 'Wide Markdown table must scroll inside its wrapper'
                code = turn.locator('pre')
                code_box = code.bounding_box()
                assert code_box and code_box['x'] >= 0 and code_box['x'] + code_box['width'] <= 390, code_box
                assert code.evaluate('(node) => node.scrollWidth > node.clientWidth'), 'Long Markdown code must scroll inside its own block'
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            composer.fill(MARKDOWN_GOAL)
            composer.press('Enter')
            expect(panel.locator('.markdown-view h2', has_text='검증 결과')).to_be_visible(timeout=60000)
            stored_runs = page.request.get(url + '/api/agent/runs').json()['runs']
            markdown_run = next(run for run in stored_runs if run['request']['message'] == MARKDOWN_GOAL)
            markdown_run = page.request.get(url + '/api/agent/runs/' + markdown_run['id']).json()
            assert markdown_run['state'] == 'completed'
            assert markdown_run['reply']['message'] == markdown_response(rows)
            markdown_turn = assert_markdown_turn()
            for theme in ['dark', 'light']:
                page.evaluate('(theme)=>document.documentElement.dataset.theme=theme', theme)
                page.screenshot(path=str(output / f'05-chat-{theme}.png'))
            for width in [780, 390]:
                page.set_viewport_size({'width': width, 'height': 900})
                expect(panel.get_by_role('button', name='에이전트 닫기', exact=True)).to_be_in_viewport()
                expect(composer).to_be_in_viewport()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(output / f'06-chat-{width}.png'))
                if width == 390:
                    markdown_turn = assert_markdown_turn()
                    assert_mobile_markdown_layout(markdown_turn)
                    markdown_box = markdown_turn.bounding_box()
                    assert markdown_box
                    page.screenshot(path=str(output / '08-agent-markdown-current-390.png'))
                    markdown_turn.locator('.markdown-view').screenshot(path=str(output / '08-agent-markdown-current-content.png'))
            page.set_viewport_size({'width': 1600, 'height': 1100})
            panel.get_by_role('button', name='에이전트 닫기', exact=True).click()
            expect(panel).to_have_count(0)
            # Load the completed server run in a fresh client session to exercise the restored transcript renderer.
            page.reload()
            page.locator('#library-data-tab').click()
            page.locator('.library-search input').fill('Question workflow fixture')
            page.locator('.dataset-list button').filter(has_text='Question workflow fixture').click()
            page.get_by_role('button', name='AI 에이전트', exact=True).click()
            panel = page.locator('.agent-panel')
            panel.locator('.agent-task-history > summary').click()
            markdown_task = panel.locator('.agent-task-history li').filter(has_text=MARKDOWN_GOAL)
            markdown_task.get_by_role('button', name='작업 열기', exact=True).click()
            markdown_turn = assert_markdown_turn()
            page.set_viewport_size({'width': 390, 'height': 900})
            markdown_turn = assert_markdown_turn()
            assert_mobile_markdown_layout(markdown_turn)
            page.screenshot(path=str(output / '09-agent-markdown-restored-390.png'))
            markdown_turn.locator('.markdown-view').screenshot(path=str(output / '09-agent-markdown-restored-content.png'))
            page.set_viewport_size({'width': 1600, 'height': 1100})
            panel.get_by_role('button', name='에이전트 닫기', exact=True).click()
            expect(panel).to_have_count(0)
            page.goto(url + '/?view=work&board=' + saved['id'], wait_until='networkidle')
            expect(dashboard_name).to_have_value(TITLE)
            expect(page.locator('.canvas-item')).to_have_count(widget_count)
            verify_report_widgets(page, chart_count, len(verified['tables'][0]['rows']))
            page.screenshot(path=str(output / '07-saved-report.png'))
            assert not api_errors, api_errors
            assert not errors, errors
            (output / 'result.json').write_text(json.dumps({'rows': rows, 'columns': 300, 'provider': 'deterministic local SSE fixture', 'run_requests': len(requests), 'question_recovered_after_reload': True, 'markdown_current_and_restored': True, 'markdown_elements': ['Korean text', 'heading', 'table', 'ordered list', 'unordered list', 'code', 'link'], 'run_state': run['state'], 'provider_requests': len(provider.requests), 'widgets': len(saved['widgets']), 'charts': chart_count, 'analysis_means': means, 'saved_report_reloaded': True, 'responsive_widths': [780, 390], 'toast_overlap_checks': toast_checks, 'api_errors': api_errors, 'analysis_status': job['status'], 'page_errors': errors}, indent=2))
            print(f'PASS: {rows:,} rows / 300 columns; real SSE tools; recovered questions and answers; original goal/model/summary; verified means; current and restored Korean Markdown (heading/table/lists/code/link) at 390px; saved/reloaded {chart_count}-chart report; mobile composer clear of notices')
        except Exception:
            page.screenshot(path=str(output / 'failure.png'), full_page=True)
            raise
        finally:
            context.tracing.stop(path=str(output / 'trace.zip'))
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '.tools/acceptance/agent-questions')
    parser.add_argument('--rows', type=int, default=30000)
    parser.add_argument('--report-charts', type=int, choices=[2, 6], default=2, help='Use 6 for a populated report capture.')
    parser.add_argument('--all-analysis-columns', action='store_true', help='Validate and execute full-schema descriptive statistics through the selection tool contract.')
    args = parser.parse_args()
    if args.rows < 20:
        parser.error('--rows must be at least 20')
    args.output.mkdir(parents=True, exist_ok=True)
    static_dir=Path(os.environ.get('PRISM_REVIEW_STATIC_DIR',str(ROOT/'frontend/dist'))).resolve()
    if not (static_dir/'index.html').exists():
        parser.error('Build the frontend first: npm run build --prefix frontend')
    with tempfile.TemporaryDirectory(prefix='prism-question-contract-') as directory:
        provider = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
        provider.report_charts = args.report_charts
        provider.all_analysis_columns = args.all_analysis_columns
        provider.fixture_rows = args.rows
        provider.requests = []
        provider.errors = []
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        # Pass an already-bound socket to uvicorn; no fixed port or bind/release race.
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        env = {**os.environ, 'DATA_VIZ_MODE': 'local', 'DATA_VIZ_DATA_DIR': directory, 'PRISM_STATIC_DIR': str(static_dir), 'PRISM_AI_ALLOWED_HOSTS': '127.0.0.1', 'PRISM_AI_ENCRYPTION_KEY': Fernet.generate_key().decode(), 'POLARS_MAX_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1', 'NO_PROXY': '127.0.0.1,localhost', 'no_proxy': '127.0.0.1,localhost'}
        for name in ('PRISM_AI_API_KEY', 'PRISM_AI_BASE_URL', 'PRISM_AI_MODEL'):
            env.pop(name, None)
        with (args.output / 'api.log').open('w') as log:
            process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(ROOT / 'backend'), '--fd', str(listener.fileno())], env=env, pass_fds=(listener.fileno(),), stdout=log, stderr=log)
            listener.close()
            try:
                with httpx.Client(trust_env=False) as client:
                    for _ in range(200):
                        if process.poll() is not None:
                            raise RuntimeError('Disposable API exited; see api.log')
                        try:
                            if client.get(url + '/api/ready').status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(.1)
                    else:
                        raise RuntimeError('Disposable API startup timed out')
                run_browser(url, provider, args.output, args.rows)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                provider.shutdown()
                provider.server_close()
                thread.join(timeout=2)


if __name__ == '__main__':
    main()
