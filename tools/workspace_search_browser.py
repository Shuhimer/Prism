"""Focused browser regression for workspace wide quick search.

This scenario runs inside navigation_browser.py against that harness's
disposable local workspace. It uses roles and observable navigation outcomes.
"""
import re
import json
from pathlib import Path
from playwright.sync_api import expect


def check_workspace_search(page, url):
    profile = page.request.get(url + '/api/me').json()
    profile['preferences'].update(language='ko', navigation_position='top', show_library=True)
    response = page.request.patch(url + '/api/me', data={key: profile[key] for key in ['display_name', 'preferences', 'revision']})
    assert response.ok, response.text

    dataset_name = 'Quick search dataset fixture'
    uploaded = page.request.post(url + '/api/datasets', multipart={'file': {
        'name': dataset_name + '.csv', 'mimeType': 'text/csv',
        'buffer': 'region,revenue\nNorth,120\nSouth,180\n'.encode(),
    }})
    assert uploaded.ok, uploaded.text
    board_name = 'Quick search dashboard fixture'
    board_id = 'quick-search-dashboard-fixture'
    saved = page.request.put(url + '/api/dashboards/' + board_id, data={'name': board_name, 'widgets': []})
    assert saved.ok, saved.text

    page.goto(url.rstrip('/') + '/?view=work')
    trigger = page.get_by_role('button', name='워크스페이스 검색', exact=True)
    expect(trigger).to_be_visible()
    expect(trigger).to_have_attribute('title', re.compile('Ctrl|⌘|Command'))

    # Ctrl/Cmd+K must open the dialog from workspace-level focus.
    page.locator('main').focus()
    page.keyboard.press('Control+k')
    dialog = page.get_by_role('dialog')
    expect(dialog).to_be_visible()
    query = dialog.get_by_role('combobox', name='워크스페이스 검색', exact=True)
    expect(query).to_be_focused()
    listing = dialog.get_by_role('listbox')
    expect(listing).to_be_visible()

    # Empty query exposes localized workspace pages and available analysis categories.
    page_names = listing.get_by_role('option').all_text_contents()
    assert any('데이터 탐색' in name for name in page_names), page_names
    catalog_response = page.request.get(url + '/api/analysis-runs/catalog')
    assert catalog_response.ok, catalog_response.text
    category_names = [item['label'] for item in catalog_response.json().get('categories', [])]
    assert category_names, 'Expected the local analysis catalog to include categories'
    korean = json.loads((Path(__file__).resolve().parents[1] / 'frontend/src/locales/ko.json').read_text())
    localized_category = korean.get(category_names[0], category_names[0])
    expect(listing.get_by_role('option', name=re.compile(re.escape(localized_category))).first).to_be_attached()

    def select_result(search_text):
        page.keyboard.press('Control+k')
        search_dialog = page.get_by_role('dialog')
        search_input = search_dialog.get_by_role('combobox', name='워크스페이스 검색', exact=True)
        search_input.fill(search_text)
        option = search_dialog.get_by_role('listbox').get_by_role('option', name=re.compile(re.escape(search_text)))
        expect(option).to_be_visible()
        search_input.focus()
        page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        expect(search_dialog).to_have_count(0)

    # Arrow navigation and Enter select a page and take the user to data explorer.
    query.fill('데이터 탐색')
    page_option = listing.get_by_role('option', name=re.compile('데이터 탐색'))
    expect(page_option).to_be_visible()
    query.focus()
    page.keyboard.press('ArrowDown')
    page.keyboard.press('Enter')
    expect(dialog).to_have_count(0)
    expect(page.get_by_role('region', name='데이터 탐색', exact=True)).to_be_visible()

    # Dataset result selects the source and routes straight to its explorer.
    select_result(dataset_name)
    expect(page.get_by_role('region', name='데이터 탐색', exact=True)).to_be_visible()
    grid = page.get_by_role('grid', name='데이터 표', exact=True)
    expect(grid).to_contain_text('North')
    expect(grid).to_contain_text('South')

    # Board result selects the permitted dashboard and opens that board.
    select_result(board_name)
    expect(page.get_by_role('textbox', name='대시보드 이름', exact=True)).to_have_value(board_name)

    # Leaving the board through a dataset result must also clear its deep-link
    # query; otherwise reload/share keeps reopening the old dashboard.
    select_result(dataset_name)
    expect(page.get_by_role('region', name='데이터 탐색', exact=True)).to_be_visible()
    assert 'board' not in page.url and 'shared' not in page.url, page.url

    # No-match feedback is observable; Escape closes and restores trigger focus.
    trigger = page.get_by_role('button', name='워크스페이스 검색', exact=True)
    trigger.focus()
    page.keyboard.press('Control+k')
    query = page.get_by_role('dialog').get_by_role('combobox', name='워크스페이스 검색', exact=True)
    query.fill('no such workspace object 84723')
    expect(page.get_by_role('listbox').get_by_role('option')).to_have_count(0)
    expect(page.get_by_role('dialog').get_by_role('status')).to_be_visible()
    page.keyboard.press('Escape')
    expect(page.get_by_role('dialog')).to_have_count(0)
    expect(page.get_by_role('button', name='워크스페이스 검색', exact=True)).to_be_focused()

    # The same shortcut must not steal focus from an active modal dialog.
    page.get_by_role('button', name='설정 열기', exact=True).click()
    settings = page.get_by_role('dialog', name='설정', exact=True)
    field = settings.get_by_role('textbox', name='표시 이름', exact=True)
    field.focus()
    page.keyboard.press('Control+k')
    expect(settings).to_be_visible()
    expect(field).to_be_focused()
    expect(page.get_by_role('dialog').filter(has=page.get_by_role('combobox', name='워크스페이스 검색', exact=True))).to_have_count(0)
    settings.get_by_role('button', name='설정 닫기', exact=True).click()

    # English label and narrow viewport placement are part of the public contract.
    profile = page.request.get(url + '/api/me').json()
    profile['preferences']['language'] = 'en'
    response = page.request.patch(url + '/api/me', data={key: profile[key] for key in ['display_name', 'preferences', 'revision']})
    assert response.ok, response.text
    page.reload()
    trigger = page.get_by_role('button', name='Search workspace', exact=True)
    expect(trigger).to_be_visible()
    for width, height in [(390, 844), (768, 900), (1440, 900)]:
        page.set_viewport_size({'width': width, 'height': height})
        trigger.click()
        dialog = page.get_by_role('dialog')
        expect(dialog).to_be_visible()
        bounds = dialog.bounding_box()
        assert bounds and bounds['x'] >= 0 and bounds['y'] >= 0
        assert bounds['x'] + bounds['width'] <= width + 1
        assert bounds['y'] + bounds['height'] <= height + 1
        page.keyboard.press('Escape')
        expect(trigger).to_be_focused()
