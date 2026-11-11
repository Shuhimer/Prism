"""Compact fresh-service operations regression for review rounds four and five."""
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright, expect
import agent_questions_browser as harness
from browser_inputs import select_value


def run_browser(url, provider, output, rows):
    del provider, rows
    output.mkdir(parents=True, exist_ok=True)
    report = {'scope': 'home, persisted preferences, reporting, AI model read, retention preview', 'screens': [], 'checks': [], 'page_errors': []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1440, 'height': 1000}, locale='ko-KR')
        page.on('pageerror', lambda error: report['page_errors'].append(str(error)))

        def shot(name):
            page.wait_for_timeout(300)
            page.screenshot(path=str(output / name))
            report['screens'].append(name)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), name

        page.goto(url + '/')
        expect(page.get_by_role('heading', name='홈', exact=True)).to_be_visible(timeout=30000)
        shot('01-home.png')
        page.get_by_role('link', name='작업 공간 열기', exact=True).click()
        expect(page.locator('.app-shell')).to_be_visible(timeout=30000)
        workspace_id = parse_qs(urlparse(page.url).query)['workspace'][0]
        def current(path):
            return page.request.get(url + path + ('&' if '?' in path else '?') + '__workspace=' + workspace_id)
        def current_profile():
            return current('/api/me').json()

        expect(page.locator('.hierarchical-navigation.navigation-top')).to_be_visible(timeout=30000)
        shot('02-workspace-top.png')
        dialog = None
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='내 프로필', exact=True).click()
        name = dialog.get_by_role('textbox', name='표시 이름', exact=True)
        baseline_profile = current_profile()
        baseline_name = baseline_profile['display_name']
        name.fill('Compact review analyst')
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        assert current_profile()['display_name'] == 'Compact review analyst'
        page.reload()
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='내 프로필', exact=True).click()
        expect(dialog.get_by_role('textbox', name='표시 이름', exact=True)).to_have_value('Compact review analyst')
        dialog.get_by_role('textbox', name='표시 이름', exact=True).fill(baseline_name)
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        report['checks'].append('profile save reloaded from current workspace and baseline restored')

        dialog.locator('.settings-nav-group').get_by_role('button', name='화면·분석 설정', exact=True).click()
        select_value(dialog.get_by_label('기본 테마', exact=True), 'dark')
        select_value(dialog.get_by_label('시간대', exact=True), 'Asia/Seoul')
        select_value(dialog.get_by_label('메뉴 위치', exact=True), 'left')
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        saved = current_profile()['preferences']
        assert (saved['theme'], saved['timezone'], saved['navigation_position']) == ('dark', 'Asia/Seoul', 'left'), saved
        page.reload()
        expect(page.locator('.app-shell')).to_have_attribute('data-navigation', 'left', timeout=30000)
        assert page.evaluate('document.documentElement.dataset.theme') == 'dark'
        shot('03-left-dark-persisted.png')
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='화면·분석 설정', exact=True).click()
        dialog.get_by_role('checkbox', name='데이터셋·대시보드 목록 표시', exact=True).uncheck()
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        dialog.get_by_role('button', name='설정 닫기', exact=True).click()
        edge = page.get_by_role('button', name='데이터셋·대시보드 목록 표시', exact=True)
        expect(edge).to_be_visible(timeout=30000)
        shot('04-library-hidden-edge.png')
        edge.click()
        expect(page.locator('.app-shell')).to_have_attribute('data-library', 'true', timeout=30000)
        assert current_profile()['preferences']['show_library'] is True
        shot('05-library-restored.png')

        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='내 보고서 예약', exact=True).click()
        dashboards = current('/api/dashboards').json()
        if not dashboards:
            board_id = 'compact-operations-board'
            assert page.request.put(url + '/api/dashboards/' + board_id + '?__workspace=' + workspace_id, data={'name': 'Compact operations board', 'widgets': []}).ok
            dashboards = current('/api/dashboards').json()
        schedule_name = 'Compact paused schedule'
        dialog.get_by_role('textbox', name='보고서 제목', exact=True).fill(schedule_name)
        select_value(dialog.get_by_label('발송할 대시보드', exact=True), dashboards[0]['id'])
        dialog.get_by_role('textbox', name='수신 메일 주소 (최대 20개)', exact=True).fill('compact@example.test')
        enabled = dialog.get_by_role('checkbox', name='예약 발송 사용', exact=True)
        if enabled.is_checked(): enabled.uncheck()
        with page.expect_response(lambda response: response.request.method == 'PUT' and '/api/report-schedules/' in response.url) as saved_response:
            dialog.get_by_role('button', name='보고서 예약 저장', exact=True).click()
        assert saved_response.value.ok
        expect(dialog.locator('.audit-event').filter(has_text=schedule_name)).to_be_visible(timeout=30000)
        schedule = next(item for item in current('/api/report-schedules').json() if item['name'] == schedule_name)
        assert schedule['enabled'] is False
        expect(dialog.get_by_role('textbox', name='보고서 제목', exact=True)).to_have_value(schedule_name)
        expect(enabled).not_to_be_checked()
        shot('06-schedule-paused.png')
        # Read the registered model catalog in this actual workspace; no request to external providers.
        dialog.locator('.settings-nav-group').get_by_role('button', name='AI 모델 설정', exact=True).click()
        expect(dialog.get_by_role('region', name='등록된 AI 모델', exact=True)).to_be_visible(timeout=30000)
        assert current('/api/ai-models').ok
        shot('07-ai-model-settings.png')
        dialog.locator('.settings-nav-group').get_by_role('button', name='로그 보존 정책', exact=True).click()
        dialog.get_by_role('button', name='저장된 정책의 삭제 대상 확인', exact=True).click()
        expect(dialog.locator('.settings-confirm')).to_be_visible(timeout=30000)
        shot('08-retention-preview.png')
        report['checks'] += ['saved disabled schedule verified and retained in editor; no send requested', 'AI model catalog read in current workspace', 'retention preview inspected without saving policy or running cleanup']
        # UI delete is safe for this isolated fixture and must remove the paused schedule.
        dialog.locator('.settings-nav-group').get_by_role('button', name='내 보고서 예약', exact=True).click()
        dialog.locator('.audit-event').filter(has_text=schedule_name).get_by_role('button', name='예약 삭제', exact=True).click()
        expect(dialog.locator('.audit-event').filter(has_text=schedule_name)).to_have_count(0, timeout=30000)
        assert all(item['name'] != schedule_name for item in current('/api/report-schedules').json())
        # Restore visible library, light theme, UTC and top navigation through the UI.
        dialog.locator('.settings-nav-group').get_by_role('button', name='화면·분석 설정', exact=True).click()
        select_value(dialog.get_by_label('기본 테마', exact=True), 'light')
        select_value(dialog.get_by_label('시간대', exact=True), 'UTC')
        select_value(dialog.get_by_label('메뉴 위치', exact=True), 'top')
        if not dialog.get_by_role('checkbox', name='데이터셋·대시보드 목록 표시', exact=True).is_checked():
            dialog.get_by_role('checkbox', name='데이터셋·대시보드 목록 표시', exact=True).check()
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        restored = current_profile()['preferences']
        assert (restored['theme'], restored['timezone'], restored['navigation_position'], restored['show_library']) == ('light', 'UTC', 'top', True), restored
        dialog.get_by_role('button', name='설정 닫기', exact=True).click()
        report['checks'].append('paused schedule deleted and baseline preferences restored')
        report['page_errors'] = report['page_errors']
        (output / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        browser.close()
    print('Captured compact operations review:', output)


def main():
    harness.run_browser = run_browser
    harness.main()


if __name__ == '__main__':
    main()
