"""Round-three home, workspace, navigation, library, and settings review."""
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright, expect
import agent_questions_browser as harness
from browser_inputs import select_value


def run_browser(url, provider, output, rows):
    del provider, rows
    output.mkdir(parents=True, exist_ok=True)
    report = {'scope': 'home, workspaces, navigation, library, settings', 'screens': [], 'checks': [], 'findings': []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1500, 'height': 1050}, locale='ko-KR')
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        profile = page.request.get(url + '/api/me').json()
        profile['preferences'].update(language='ko', theme='light', navigation_position='top', show_library=True, auto_recommend=False)
        assert page.request.patch(url + '/api/me', data={k: profile[k] for k in ('display_name', 'preferences', 'revision')}).ok

        def shot(name):
            page.wait_for_timeout(300)
            page.screenshot(path=str(output / name))
            report['screens'].append(name)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), name

        page.goto(url + '/')
        expect(page.get_by_role('heading', name='홈', exact=True)).to_be_visible(timeout=30000)
        shot('01-home-light.png')
        page.get_by_role('button', name='새 워크스페이스', exact=True).click()
        page.get_by_role('textbox', name='워크스페이스 이름', exact=True).fill('Operations review workspace')
        page.get_by_role('button', name='워크스페이스 만들기', exact=True).click()
        created_workspace = page.get_by_role('button', name='Operations review workspace', exact=True)
        expect(created_workspace).to_have_attribute('aria-pressed', 'true', timeout=30000)
        shot('02-home-created-workspace.png')
        page.get_by_role('link', name='작업 공간 열기', exact=True).click()
        expect(page.locator('.app-shell')).to_be_visible()
        expect(page.locator('.hierarchical-navigation.navigation-top')).to_be_visible(timeout=30000)
        workspace_id = parse_qs(urlparse(page.url).query)['workspace'][0]
        def current_profile():
            return page.request.get(url + '/api/me?__workspace=' + workspace_id).json()
        shot('03-workspace-navigation-top.png')

        nav = page.get_by_role('navigation', name='기능 메뉴', exact=True)
        nav.get_by_role('button', name='데이터', exact=True).click()
        expect(page.locator('#workspace-navigation-popup')).to_be_visible()
        shot('04-top-navigation-menu-open.png')
        page.locator('#workspace-navigation-popup').get_by_role('button', name='데이터 관리', exact=True).click()
        expect(page.locator('.data-management')).to_be_visible(timeout=30000)
        shot('05-data-management-top.png')

        def open_settings(tab='화면·분석 설정'):
            page.get_by_role('button', name='설정 열기', exact=True).click()
            dialog = page.get_by_role('dialog', name='설정', exact=True)
            dialog.locator('.settings-nav-group').get_by_role('button', name=tab, exact=True).click()
            return dialog

        dialog = open_settings()
        nav_position = dialog.get_by_label('메뉴 위치', exact=True)
        select_value(nav_position, 'left')
        assert nav_position.input_value() == 'left', nav_position.input_value()
        shot('06-preferences-left-draft.png')
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        prefs = current_profile()['preferences']
        shot('07-preferences-left-saved.png')
        expect(page.locator('.app-shell')).to_have_attribute('data-navigation', 'left', timeout=30000)
        assert prefs['navigation_position'] == 'left' and prefs.get('show_library') is not False, prefs
        dialog.get_by_role('button', name='설정 닫기', exact=True).click()
        expect(page.locator('.hierarchical-navigation.navigation-left')).to_be_visible(timeout=30000)
        shot('08-workspace-navigation-left.png')

        nav_left = page.get_by_role('navigation', name='기능 메뉴', exact=True)
        nav_left.get_by_role('button', name='데이터', exact=True).click()
        expect(page.locator('#workspace-navigation-popup')).to_be_visible()
        shot('09-left-navigation-menu-open.png')
        page.locator('#workspace-navigation-popup').get_by_role('button', name='데이터 탐색', exact=True).click()
        shot('10-exploration-left-navigation.png')

        dialog = open_settings()
        library = dialog.get_by_role('checkbox', name='데이터셋·대시보드 목록 표시', exact=True)
        library.uncheck()
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        expect(page.locator('.library-edge-handle')).to_be_focused(timeout=30000)
        dialog.get_by_role('button', name='설정 닫기', exact=True).click()
        expect(dialog).to_have_count(0)
        expect(page.locator('.library-edge-handle')).to_be_visible(timeout=30000)
        shot('11-library-hidden-edge-handle-left.png')
        edge = page.get_by_role('button', name='데이터셋·대시보드 목록 표시', exact=True)
        edge.click()
        expect(page.locator('.sidebar-library')).to_be_visible(timeout=30000)
        expect(page.locator('.hierarchical-navigation.navigation-left')).to_be_visible()
        expect(page.locator('.app-shell')).to_have_attribute('data-library', 'true', timeout=30000)
        assert current_profile()['preferences']['show_library'] is True
        shot('12-library-restored-left.png')
        report['checks'] += ['created workspace through Home and opened it', 'left/top navigation preference persisted through /api/me', 'hiding library exposed edge handle; opening it restored library and persisted preference']

        # Settings search, focus, and Escape in the changed left-nav workspace.
        dialog = open_settings()
        search = dialog.get_by_role('searchbox', name='설정 검색', exact=True)
        search.fill('no-matching-setting')
        expect(dialog.locator('.settings-nav-group button')).to_have_count(0)
        shot('13-settings-search-empty.png')
        dialog.get_by_role('button', name='검색 지우기', exact=True).click()
        expect(dialog.locator('.settings-nav-group button')).to_have_count(16)
        search.focus()
        expect(search).to_be_focused()
        shot('14-settings-search-cleared-focus.png')
        page.keyboard.press('Escape')
        expect(dialog).to_have_count(0)
        expect(page.get_by_role('button', name='설정 열기', exact=True)).to_be_focused()
        report['checks'].append('settings search clear restored all entries, and Escape closed dialog with focus returned')

        # Persisted navigation and library values are restored for the final state.
        dialog = open_settings()
        select_value(dialog.get_by_label('메뉴 위치', exact=True), 'top')
        if not dialog.get_by_role('checkbox', name='데이터셋·대시보드 목록 표시', exact=True).is_checked():
            dialog.get_by_role('checkbox', name='데이터셋·대시보드 목록 표시', exact=True).check()
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        restored = current_profile()['preferences']
        assert restored['navigation_position'] == 'top' and restored['show_library'] is True
        dialog.get_by_role('button', name='설정 닫기', exact=True).click()
        expect(page.locator('.hierarchical-navigation.navigation-top')).to_be_visible(timeout=30000)
        shot('15-workspace-defaults-restored.png')
        report['checks'].append('top navigation and visible library restored through settings UI and verified')
        report['page_errors'] = errors
        (output / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        browser.close()
    print('Captured home/navigation review:', output)


def main():
    harness.run_browser = run_browser
    harness.main()


if __name__ == '__main__':
    main()
