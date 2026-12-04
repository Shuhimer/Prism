"""Exercise the production sharing and report-transfer forms in Chromium with HTTP fixtures.

Run from a checkout with frontend dependencies and Playwright installed:
    .venv/bin/python tools/directory_picker_browser.py
"""
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_inputs import select_value

ROOT = Path(__file__).resolve().parents[1]
LANG = json.loads((ROOT / 'frontend/src/locales/en.json').read_text())
BUILD = r"""
import {build} from 'esbuild';
import path from 'node:path';
await build({
  stdin: {contents: `
    import {createRoot} from 'react-dom/client';
    import {Sharing} from './src/Sharing';
    import {ReportOwnership} from './src/features/settings/ReportOwnership';
    createRoot(document.getElementById('root')).render(
      <><section id="sharing"><Sharing boardId="board-a"/></section><section id="transfer"><ReportOwnership/></section></>
    );`, resolveDir: process.cwd(), loader: 'tsx'},
  // Preserve the exact case of this existing .tsx component and .ts utility.
  plugins: [{name: 'table-module-case', setup(build) {
    build.onResolve({filter: /^\.\/[hH]eaderSummary$/}, ({path: name,resolveDir}) => ({
      path: path.resolve(resolveDir, name + (name === './HeaderSummary' ? '.tsx' : '.ts'))
    }));
  }}],
  bundle: true, jsx: 'automatic', format: 'esm', outdir: process.argv[1],
  entryNames: 'app', define: {'import.meta.glob': '__testGlob'},
  banner: {js: 'const __testGlob=()=>({});'}
});
"""
SALES = {'subject': 'employee-sales', 'display_name': 'Alex Kim', 'unit_name': 'Sales'}
FINANCE = {'subject': 'employee-finance', 'display_name': 'Alex Kim', 'unit_name': 'Finance'}


class DirectoryFixture:
    def __init__(self):
        self.outage = False
        self.directory_calls = []
        self.member_writes = []
        self.guest_writes = []
        self.transfers = []
        self.policy = {'visibility': 'restricted', 'owner': 'owner', 'members': [], 'guests': [],
                       'url': '/?workspace=demo&board=board-a'}
        self.schedule = {'id': 'weekly', 'board_id': 'board-a', 'name': 'Weekly performance',
                         'owner': 'owner', 'revision': 7, 'enabled': True, 'recipients': ['reports@example.test']}

    def handle(self, route):
        request = route.request
        url = urlsplit(request.url)
        params = {k: v[0] for k, v in parse_qs(url.query).items()}
        assert params.pop('__workspace', None) == 'demo', request.url
        path = url.path
        if path.startswith('/api/directory/'):
            data = request.post_data_json if request.method == 'POST' else params
            assert data['purpose'] in ('share', 'transfer') and data['board_id'] == 'board-a', data
            self.directory_calls.append((path, data))
            if self.outage:
                route.fulfill(status=503, json={'detail': 'Directory unavailable'})
                return
            cursor = data.get('cursor')
            next_cursor = None
            if path.endswith('/people'):
                if data['purpose'] == 'transfer' or data.get('unit_id') == 'finance':
                    items = [FINANCE]
                elif data.get('q') == 'Alex':
                    items = [SALES, FINANCE]
                else:
                    items = [FINANCE] if cursor else [SALES]
                    next_cursor = None if cursor else 'p2'
            elif path.endswith('/units'):
                if data.get('parent_id'):
                    items = []
                else:
                    items = [{'id': 'finance', 'name': 'Finance'}] if cursor else [{'id': 'sales', 'name': 'Sales'}]
                    next_cursor = None if cursor else 'u2'
            else:
                assert path.endswith('/resolve') and request.method == 'POST', request.url
                items = [person for person in [SALES, FINANCE] if person['subject'] in data['subjects']]
            route.fulfill(json={'items': items, 'next_cursor': next_cursor})
        elif path == '/api/dashboards/board-a/sharing':
            route.fulfill(json=self.policy)
        elif path == '/api/dashboards/board-a/members' and request.method == 'PUT':
            self.member_writes.append(request.post_data_json)
            self.policy['members'] = self.member_writes
            route.fulfill(json=self.policy)
        elif path == '/api/dashboards/board-a/guests' and request.method == 'PUT':
            self.guest_writes.append(request.post_data_json)
            route.fulfill(json=self.policy)
        elif path == '/api/report-schedules' and params.get('all_users') == 'true':
            route.fulfill(json=[self.schedule])
        elif path == '/api/admin/report-schedules/weekly/transfer':
            self.transfers.append(request.post_data_json)
            self.schedule.update(owner=self.transfers[-1]['owner'], revision=8)
            route.fulfill(json=self.schedule)
        else:
            raise AssertionError(f'Unexpected request: {request.method} {request.url}')


def run(browser, assets):
    page = browser.new_page(locale='en-US', viewport={'width': 1280, 'height': 900})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    fixture = DirectoryFixture()
    page.route('https://prism.test/**', lambda route: route.fulfill(
        path=assets / (urlsplit(route.request.url).path.lstrip('/') or 'index.html')))
    page.route('**/api/**', fixture.handle)
    page.goto('https://prism.test/?workspace=demo')
    sharing = page.locator('#sharing')
    sharing.get_by_role('button', name=LANG['공유 설정']).click()
    picker = sharing.get_by_role('button', name='Find a person', exact=True)
    picker.click()
    search = sharing.get_by_role('searchbox', name='Find a person')
    expect(search).to_be_focused()
    search.fill('Alex')
    first = sharing.get_by_role('button', name=re.compile(SALES['subject']))
    second = sharing.get_by_role('button', name=re.compile(FINANCE['subject']))
    expect(first).to_be_visible()
    expect(second).to_be_visible()
    second.focus()
    second.press('Enter')
    invite = sharing.get_by_role('button', name=LANG['초대 / 권한 변경'])
    with page.expect_response(lambda response: urlsplit(response.url).path.endswith("/members") and response.ok):
        invite.click()
    expected = {'subject': FINANCE['subject'], 'role': 'viewer'}
    assert fixture.member_writes == [expected], fixture.member_writes

    picker.click()
    search.fill('')
    sharing.get_by_role('button', name='More departments').click()
    sharing.get_by_role('button', name='Finance', exact=True).click()
    expect(second).to_be_visible()
    assert any(path.endswith('/people') and data.get('unit_id') == 'finance'
               for path, data in fixture.directory_calls)
    search.press('Escape')
    expect(picker).to_be_focused()

    fixture.outage = True
    with page.expect_response(lambda response: '/directory/people?' in response.url and response.status == 503):
        picker.click()
    expect(sharing.get_by_text('Directory unavailable', exact=False).first).to_be_visible()
    sharing.get_by_role('button', name='Use account ID').click()
    sharing.get_by_label(LANG['계정 ID (로그인 subject)']).fill('future-subject')
    with page.expect_response(lambda response: urlsplit(response.url).path.endswith("/members") and response.ok):
        invite.click()
    assert fixture.member_writes == [expected, {'subject': 'future-subject', 'role': 'viewer'}]
    sharing.get_by_label(LANG['받는 워크스페이스 ID']).fill('other-team')
    sharing.get_by_label(LANG['받는 계정 ID']).fill('remote-user')
    with page.expect_response(lambda response: urlsplit(response.url).path.endswith('/guests') and response.ok):
        sharing.get_by_role('button', name=LANG['외부 보기 초대']).click()
    assert fixture.guest_writes == [{'workspace': 'other-team', 'subject': 'remote-user'}]

    sharing.get_by_role('button', name=LANG['공유 설정']).click()
    fixture.outage = False
    transfer = page.locator('#transfer')
    transfer.locator('summary').click()
    select_value(transfer.get_by_role('combobox', name='Report schedule'), 'weekly')
    transfer.get_by_role('button', name='New owner', exact=True).click()
    expect(transfer.get_by_role('button', name='Use account ID')).to_have_count(0)
    transfer.get_by_role('button', name=re.compile(FINANCE['subject'])).click()
    confirm = transfer.get_by_role('button', name='Transfer ownership', exact=True)
    expect(confirm).to_be_disabled()
    transfer.get_by_role('checkbox', name=re.compile('reviewed the recipients')).check()
    confirm.click()
    expect(transfer.get_by_role('status')).to_contain_text('Schedule ownership transferred')
    assert fixture.transfers == [{'owner': FINANCE['subject'], 'revision': 7,
                                 'recipients_confirmed': True, 'resume': False}], fixture.transfers
    assert not errors, errors
    page.close()


def main():
    with tempfile.TemporaryDirectory(prefix='prism-directory-picker-') as directory:
        assets = Path(directory)
        subprocess.run(['node', '--input-type=module', '-e', BUILD, directory],
                       cwd=ROOT / 'frontend', check=True)
        (assets / 'index.html').write_text(
            '<!DOCTYPE html><html lang="en"><link rel="stylesheet" href="/app.css"><div id="root"></div><script type="module" src="/app.js"></script></html>')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
            run(browser, assets)
            browser.close()
    print('PASS: directory selection, stable identities, department browsing, manual pregrant, guests and report transfer')


if __name__ == '__main__':
    main()
