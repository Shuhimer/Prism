"""Round-one operations/settings capture on a disposable local service."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
import agent_questions_browser as harness
from browser_inputs import select_value


def run_browser(url, provider, output, rows):
    del rows
    output.mkdir(parents=True, exist_ok=True)
    report = {'scope': 'operations/settings, desktop light', 'screens': [], 'checks': [], 'findings': []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1500, 'height': 1050}, locale='ko-KR')
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        profile = page.request.get(url + '/api/me').json()
        profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
        page.request.patch(url + '/api/me', data={k: profile[k] for k in ('display_name', 'preferences', 'revision')})
        page.goto(url + '/?view=work')
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        # Round two starts with keyboard entry/exit, Escape and a dirty discard.
        page.keyboard.press('Escape')
        expect(dialog).to_have_count(0)
        expect(page.get_by_role('button', name='설정 열기', exact=True)).to_be_focused()
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='내 프로필', exact=True).click()
        name = dialog.get_by_role('textbox', name='표시 이름', exact=True)
        original_name = name.input_value()
        name.fill('Discard through Escape')
        page.keyboard.press('Escape')
        expect(page.get_by_role('alertdialog', name='저장하지 않은 설정', exact=True)).to_be_visible()
        page.get_by_role('alertdialog', name='저장하지 않은 설정', exact=True).get_by_role('button', name='변경사항 버리기', exact=True).click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_role('button', name='설정 열기', exact=True)).to_be_focused()
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='내 프로필', exact=True).click()
        expect(dialog.get_by_role('textbox', name='표시 이름', exact=True)).to_have_value(original_name)
        report['checks'] += ['Escape closes clean settings and returns focus', 'Escape opens dirty-discard dialog and discard restores profile']

        def capture(tab, filename):
            nav_button = dialog.locator('.settings-nav-group button').filter(has_text=tab)
            nav_button.click()
            expect(nav_button).to_have_attribute('aria-current', 'page', timeout=30000)
            expect(dialog.locator('.settings-content')).to_be_visible(timeout=30000)
            expect(dialog.get_by_role('status').filter(has_text='처리 중…')).to_have_count(0, timeout=30000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(output / filename))
            report['screens'].append(filename)

        for tab, filename in [
            ('내 프로필', '01-profile.png'), ('화면·분석 설정', '02-preferences.png'),
            ('AI 모델 설정', '03-models.png'), ('대시보드 복구', '04-library-recovery.png'),
            ('내 보고서 예약', '05-report-schedules.png'), ('데이터 연결', '06-connectors.png'),
            ('데이터 빌드 현황', '07-builds.png'), ('실행 환경', '08-environment.png'),
            ('계정 관리', '09-accounts.png'), ('언어·시간대', '10-language.png'),
            ('SMTP·보고서 운영', '11-smtp.png'), ('운영 상태', '12-operations.png'),
            ('사용자 수행 이력', '13-activity.png'), ('관리 변경 기록', '14-audit.png'),
            ('자산 보존·복구', '15-assets.png'), ('로그 보존 정책', '16-retention.png')]:
            capture(tab, filename)
        # Dirty-profile discard and save are real UI/API flows on this disposable store.
        capture('내 프로필', '17-profile-before-actions.png')
        name = dialog.get_by_role('textbox', name='표시 이름', exact=True)
        original_name = name.input_value()
        name.fill('Discarded profile draft')
        dialog.get_by_role('button', name='설정 새로고침', exact=True).click()
        expect(page.get_by_role('alertdialog', name='저장하지 않은 설정', exact=True)).to_be_visible()
        page.get_by_role('alertdialog', name='저장하지 않은 설정', exact=True).get_by_role('button', name='변경사항 버리기', exact=True).click()
        expect(dialog.get_by_role('textbox', name='표시 이름', exact=True)).to_have_value(original_name)
        dialog.get_by_role('textbox', name='표시 이름', exact=True).fill('Operations Review')
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        assert page.request.get(url + '/api/me').json()['display_name'] == 'Operations Review'
        report['checks'] += ['profile discard restored baseline', 'profile save persisted through /api/me']
        # Verify persisted profile after a full page reload, then restore the baseline.
        page.reload()
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        expect(dialog.get_by_role('textbox', name='표시 이름', exact=True)).to_have_value('Operations Review')
        dialog.get_by_role('textbox', name='표시 이름', exact=True).fill(original_name)
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        report['checks'].append('saved profile persisted after reload and baseline restored in UI')

        capture('화면·분석 설정', '18-preferences-before-actions.png')
        select_value(dialog.get_by_label('기본 테마', exact=True), 'dark')
        select_value(dialog.get_by_label('시간대', exact=True), 'Asia/Seoul')
        dialog.get_by_role('button', name='변경사항 저장', exact=True).click()
        expect(dialog.locator('.settings-success')).to_contain_text('설정을 저장했습니다.', timeout=30000)
        saved_preferences = page.request.get(url + '/api/me').json()['preferences']
        assert saved_preferences['theme'] == 'dark' and saved_preferences['timezone'] == 'Asia/Seoul'
        page.screenshot(path=str(output / '19-preferences-saved-dark.png'))
        report['screens'].append('19-preferences-saved-dark.png')
        report['checks'].append('theme and timezone saved and verified through /api/me')
        page.reload()
        page.get_by_role('button', name='설정 열기', exact=True).click()
        dialog = page.get_by_role('dialog', name='설정', exact=True)
        dialog.locator('.settings-nav-group').get_by_role('button', name='화면·분석 설정', exact=True).click()
        expect(dialog.get_by_label('기본 테마', exact=True)).to_have_value('dark')
        expect(dialog.get_by_label('시간대', exact=True)).to_have_value('Asia/Seoul')
        report['checks'].append('theme and timezone persisted after reload')
        # Search only narrows settings navigation; clearing restores every section.
        search = dialog.get_by_role('searchbox', name='설정 검색', exact=True)
        search.fill('SMTP')
        expect(dialog.locator('.settings-nav-group button')).to_have_count(1)
        search.fill('no-matching-setting')
        expect(dialog.locator('.settings-nav-group button')).to_have_count(0)
        dialog.get_by_role('button', name='검색 지우기', exact=True).click()
        expect(dialog.locator('.settings-nav-group button')).to_have_count(16)
        report['checks'].append('settings search narrowed navigation and clear restored all 16 entries')
        for width in (1500, 780, 390):
            page.set_viewport_size({'width': width, 'height': 1050 if width == 1500 else 900})
            page.screenshot(path=str(output / f'24-preferences-dark-{width}.png'))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), width
            report['screens'].append(f'24-preferences-dark-{width}.png')
        page.set_viewport_size({'width': 1500, 'height': 1050})

        # Create one disabled schedule through the UI; never request an email send.
        capture('내 보고서 예약', '20-schedule-before-actions.png')
        dashboards = page.request.get(url + '/api/dashboards').json()
        if not dashboards:
            board_id = 'operations-review-board'
            assert page.request.put(url + '/api/dashboards/' + board_id, data={'name': 'Operations review board', 'widgets': []}).ok
            dashboards = page.request.get(url + '/api/dashboards').json()
        schedule_title = 'Operations disabled schedule'
        dialog.get_by_role('textbox', name='보고서 제목', exact=True).fill(schedule_title)
        select_value(dialog.get_by_label('발송할 대시보드', exact=True), dashboards[0]['id'])
        dialog.get_by_role('textbox', name='수신 메일 주소 (최대 20개)', exact=True).fill('review@example.test')
        enabled = dialog.get_by_role('checkbox', name='예약 발송 사용', exact=True)
        if enabled.is_checked(): enabled.uncheck()
        with page.expect_response(lambda response: response.request.method == 'PUT' and '/api/report-schedules/' in response.url) as save_response:
            dialog.get_by_role('button', name='보고서 예약 저장', exact=True).click()
        assert save_response.value.ok, save_response.value.status
        expect(dialog.locator('.audit-event').filter(has_text=schedule_title)).to_be_visible(timeout=30000)
        expect(dialog.get_by_role('button', name='보고서 예약 저장', exact=True)).to_be_enabled(timeout=30000)
        page.wait_for_timeout(300)
        stored = page.request.get(url + '/api/report-schedules').json()
        schedule = next(item for item in stored if item['name'] == schedule_title)
        assert schedule['enabled'] is False
        page.screenshot(path=str(output / '21-schedule-saved-disabled.png'))
        report['screens'].append('21-schedule-saved-disabled.png')
        expect(dialog.get_by_role('textbox', name='보고서 제목', exact=True)).to_have_value(schedule_title)
        expect(dialog.get_by_role('checkbox', name='예약 발송 사용', exact=True)).not_to_be_checked()
        old_id, old_revision = schedule['id'], schedule.get('revision')
        with page.expect_response(lambda response: response.request.method == 'PUT' and response.url.endswith('/api/report-schedules/' + old_id)) as repeat_response:
            dialog.get_by_role('button', name='보고서 예약 저장', exact=True).click()
        assert repeat_response.value.ok, repeat_response.value.status
        repeated = repeat_response.value.json()
        stored_again = page.request.get(url + '/api/report-schedules').json()
        same = next(item for item in stored_again if item['name'] == schedule_title)
        assert repeated['id'] == same['id'] == old_id
        assert same.get('revision', 0) > (old_revision or 0), (schedule, same)
        assert len([item for item in stored_again if item['name'] == schedule_title]) == 1
        report['checks'].append('schedule save retained disabled editor; repeat save updated same ID/revision without duplicate')
        expect(dialog.get_by_role('button', name='보고서 예약 저장', exact=True)).to_be_enabled(timeout=30000)
        page.wait_for_timeout(300)
        page.screenshot(path=str(output / '27-schedule-repeat-saved-disabled.png'))
        report['screens'].append('27-schedule-repeat-saved-disabled.png')
        page.set_viewport_size({'width': 390, 'height': 900})
        page.screenshot(path=str(output / '25-schedule-dark-390.png'))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        report['screens'].append('25-schedule-dark-390.png')
        page.set_viewport_size({'width': 780, 'height': 900})
        page.screenshot(path=str(output / '26-schedule-dark-780.png'))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        report['screens'].append('26-schedule-dark-780.png')
        page.set_viewport_size({'width': 1500, 'height': 1050})

        dialog.locator('.audit-event').filter(has_text=schedule_title).get_by_role('button', name='예약 삭제', exact=True).click()
        expect(dialog.locator('.audit-event').filter(has_text=schedule_title)).to_have_count(0, timeout=30000)
        assert all(item['name'] != schedule_title for item in page.request.get(url + '/api/report-schedules').json())
        report['checks'].append('schedule saved disabled, then deleted through UI; no email requested')

        # Exercise model discovery against the local fixture and register a manually
        # entered ID with no token; the endpoint never reaches an external service.
        capture('AI 모델 설정', '28-models-before-registration.png')
        expect(dialog.locator('form.agent-models-form')).to_be_visible(timeout=30000)
        expect(dialog.locator('section[aria-label="등록된 AI 모델"]')).to_have_attribute('aria-busy', 'false', timeout=30000)
        model_url = f'http://127.0.0.1:{provider.server_port}/v1'
        dialog.get_by_role('textbox', name='이름', exact=True).fill('Operations local model')
        dialog.locator('.agent-models-form input[type="url"]').fill(model_url)
        dialog.get_by_role('button', name='모델 목록 조회', exact=True).click()
        expect(dialog.get_by_label('조회된 모델', exact=True)).to_be_visible(timeout=30000)
        expect(dialog.get_by_label('조회된 모델', exact=True).locator('option')).to_have_count(2)
        dialog.get_by_role('combobox', name='모델 ID', exact=True).fill(harness.MODEL)
        dialog.get_by_role('checkbox', name='텍스트 전용으로 사용').check()
        page.screenshot(path=str(output / '29-model-manual-id.png'))
        report['screens'].append('29-model-manual-id.png')
        for width in (780, 390):
            page.set_viewport_size({'width': width, 'height': 900})
            page.screenshot(path=str(output / f'30-model-form-dark-{width}.png'))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), width
            report['screens'].append(f'30-model-form-dark-{width}.png')
        page.set_viewport_size({'width': 1500, 'height': 1050})
        dialog.get_by_role('button', name='모델 등록', exact=True).click()
        card = dialog.locator('.agent-models-card').filter(has_text='Operations local model')
        expect(card).to_be_visible(timeout=30000)
        model_records = page.request.get(url + '/api/ai-models').json()
        model_record = next(item for item in model_records['models'] if item['name'] == 'Operations local model')
        assert model_record['scope'] == 'personal' and model_record['model'] == harness.MODEL and not model_record['has_api_key']
        report['checks'].append('local provider model discovery worked; manually entered personal model saved with optional token empty')

        # Preview is read-only; do not run permanent log cleanup or save a retention change.
        capture('로그 보존 정책', '22-retention-before-preview.png')
        dialog.get_by_role('button', name='저장된 정책의 삭제 대상 확인', exact=True).click()
        expect(dialog.locator('.settings-confirm')).to_be_visible(timeout=30000)
        page.screenshot(path=str(output / '23-retention-preview.png'))
        report['screens'].append('23-retention-preview.png')
        report['checks'].append('retention deletion preview inspected; policy left unchanged and cleanup not run')

        # Leave the disposable profile in the requested round-one default state.
        profile = page.request.get(url + '/api/me').json()
        profile['display_name'] = 'Local analyst'
        profile['preferences'].update(language='ko', theme='light', timezone='UTC', auto_recommend=False)
        page.request.patch(url + '/api/me', data={k: profile[k] for k in ('display_name', 'preferences', 'revision')})
        report['page_errors'] = errors
        (output / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        browser.close()
    print('Captured operations/settings review:', output)


def main():
    def model_list(self):
        if self.path != '/v1/models':
            self.send_error(404)
            return
        body = json.dumps({'object': 'list', 'data': [{'id': 'catalog-only-model', 'object': 'model'}]}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    harness.Provider.do_GET = model_list
    harness.run_browser = run_browser
    harness.main()


if __name__ == '__main__':
    main()
