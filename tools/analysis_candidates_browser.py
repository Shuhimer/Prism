"""Real server aggregates, method-aware automatic selection, and execution."""
import argparse
import time
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item

parser = argparse.ArgumentParser()
parser.add_argument('--url', required=True)
parser.add_argument('--screenshot', type=Path, help='Optional path for a full-page capture')
args = parser.parse_args()
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path='/usr/bin/chromium',
        args=['--no-sandbox'],
        ignore_default_args=['--hide-scrollbars'],
    )
    page = browser.new_page(viewport={'width': 1440, 'height': 1100})
    errors = []
    executed_methods = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on(
        'request',
        lambda request: executed_methods.append(request.post_data_json['method'])
        if request.method == 'POST'
        and request.url.split('?', 1)[0].endswith('/analysis')
        and request.post_data_json
        else None,
    )

    me = page.request.get(args.url + '/api/me').json()
    me['preferences'].update(
        language='ko', auto_recommend=False, navigation_position='top'
    )
    assert page.request.patch(
        args.url + '/api/me',
        data={key: me[key] for key in ['display_name', 'preferences', 'revision']},
    ).ok

    fixture_name = f'Model-aware candidates {time.time_ns()}.csv'
    data = 'early_sparse,record_id,constant,binary,best_last\n' + '\n'.join(
        f'{i if i < 5 else ""},{i},3,{i % 2},{i % 13 + (i % 7) * .2}'
        for i in range(100)
    )
    response = page.request.post(
        args.url + '/api/datasets',
        multipart={
            'file': {
                'name': fixture_name,
                'mimeType': 'text/csv',
                'buffer': data.encode(),
            }
        },
    )
    assert response.ok, response.text()

    page.goto(args.url + '/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=fixture_name).click()
    selector = page.locator('.feature-selector')

    # Normality is filed under statistical tests in the current method catalog.
    navigation_item(page, '통계검정').click()
    page.locator('.method-picker:visible [data-method-id="normality"]').click()
    selector.get_by_role('button', name='자동 선택', exact=True).click()
    expect(selector.locator('.feature-toolbar')).to_contain_text('4 / 30', timeout=30000)
    helper = selector.locator('.feature-recommendation')
    expect(helper).to_contain_text('전체 5개 평가 · 4개 추천', timeout=30000)
    helper.get_by_text('추천·제외 근거', exact=True).click()
    expect(helper).to_contain_text('표준편차')
    expect(helper).to_contain_text('변동 없음')
    expect(helper).to_contain_text('식별자 의심')
    assert selector.locator('.feature-list input:checked').count() == 4

    execute = page.get_by_role('button', name='분석 실행', exact=True)
    expect(execute).to_be_enabled(timeout=30000)
    execute.click()
    expect(page.locator('.analysis-results .badge')).to_have_text('완료', timeout=60000)

    # Paired tests limit the automatic selection to two columns.
    navigation_item(page, '통계검정').click()
    page.locator('.method-picker:visible [data-method-id="paired_t"]').click()
    selector.get_by_role('button', name='자동 선택', exact=True).click()
    expect(selector.locator('.feature-toolbar')).to_contain_text('2 / 2', timeout=30000)
    execute = page.get_by_role('button', name='분석 실행', exact=True)
    expect(execute).to_be_enabled(timeout=30000)
    execute.click()
    expect(page.locator('.analysis-results .badge')).to_have_text('완료', timeout=60000)

    assert executed_methods == ['normality', 'paired_t'], executed_methods
    assert not errors, errors
    if args.screenshot:
        args.screenshot.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(args.screenshot), full_page=True)
    browser.close()
    print('PASS: automatic selection, recommendation evidence, and real normality/paired-t execution')
