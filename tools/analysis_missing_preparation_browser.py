"""Browser regression for analysis-time missing-value preparation.

Run against an isolated local API/UI instance, for example:
  python tools/analysis_missing_preparation_browser.py --url http://127.0.0.1:8011
"""
import argparse
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser_navigation import navigation_item

FIXTURE = """team,score,visits
A,10,5
A,12,7
A,,8
A,14,9
A,15,
B,20,10
B,21,11
B,,12
B,23,13
B,24,
A,16,9
A,11,6
B,25,14
B,22,12
A,,10
B,26,15
"""


def test_flow(page, base, filename, csv_path, screenshot=None, unknown_counts=False, execute=True):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    strip_next_list = {'enabled': False, 'used': False, 'source_id': None}

    if unknown_counts:
        def omit_counts(route):
            if strip_next_list['enabled'] and route.request.method == 'GET':
                response = route.fetch()
                items = response.json()
                items = [item for item in items if item['id'] != strip_next_list['source_id']]
                route.fulfill(response=response, json=items)
                strip_next_list['enabled'] = False
                strip_next_list['used'] = True
            else:
                route.continue_()
        page.route('**/api/datasets', omit_counts)

    # Exercise the browser file import path, then choose correlation on the
    # numeric CSV columns so the analysis configuration has inspectable state.
    page.goto(f'{base}/?view=work')
    page.get_by_role('button', name='데이터 업로드').click()
    page.locator('input[type=file][aria-label="데이터 파일 업로드"]').set_input_files(str(csv_path))
    expect(page.get_by_text(filename, exact=True).first).to_be_visible(timeout=20_000)
    expect(page.locator('.dataset-item').filter(has_text=filename)).to_contain_text('16행 · 3개 컬럼', timeout=20_000)
    source_list = page.request.get(f'{base}/api/datasets')
    assert source_list.ok, source_list.text()
    source_info = next(item for item in source_list.json() if item['name'] == filename)
    strip_next_list['source_id'] = source_info['id']
    navigation_item(page, '상관·연관 분석').click()
    method = page.locator('.method-picker [data-method-id="correlation"]')
    expect(method).to_have_attribute('aria-pressed', 'true')
    coefficient = page.get_by_label('상관계수')
    expect(coefficient).to_have_value('pearson')
    coefficient.select_option('spearman')
    expect(coefficient).to_have_value('spearman')

    details = page.locator('.analysis-missing-preparation')
    details.locator(':scope > summary').click()
    expect(details).to_contain_text('score')
    expect(details).to_contain_text('결측값: 3')
    expect(details).to_contain_text('결측값: 2')
    select_missing = details.get_by_role('button', name='결측 열 선택')
    prepare = details.get_by_role('button', name='새 데이터셋으로 분석 계속')
    footer = details.locator('.missing-footer')
    expect(footer).to_contain_text('처리할 열을 하나 이상 선택하세요.')
    expect(prepare).to_be_disabled()

    # Select the missing numeric inputs, change the imputation method, and
    # confirm compatible selected columns survive that change.
    select_missing.click()
    rows = details.locator('.missing-list')
    score = rows.get_by_label('score', exact=False)
    visits = rows.get_by_label('visits', exact=False)
    expect(score).to_be_checked()
    expect(visits).to_be_checked()
    page.get_by_label('처리 방법').select_option('fill_median')
    expect(score).to_be_checked()
    expect(visits).to_be_checked()

    # An unchecked column remains unchecked while the scope expands to all
    # columns and returns to analysis-role columns.
    visits.uncheck()
    all_columns = details.get_by_label('데이터셋 전체 열 보기')
    all_columns.check()
    expect(score).to_be_checked()
    expect(visits).not_to_be_checked()
    all_columns.uncheck()
    expect(score).to_be_checked()
    expect(visits).not_to_be_checked()

    # Empty selection is explicit and cannot be submitted; one click selects
    # the available missing columns again.
    score.uncheck()
    expect(footer).to_contain_text('처리할 열을 하나 이상 선택하세요.')
    expect(prepare).to_be_disabled()
    select_missing.click()
    expect(score).to_be_checked()
    expect(visits).to_be_checked()
    expect(prepare).to_be_enabled()
    page.locator('.toast').wait_for(state='hidden', timeout=10_000)
    if screenshot:
        details.screenshot(path=screenshot)

    # For the fallback branch, omit the source item from the valid dataset list
    # response the workspace uses after preparation. Data APIs stay unchanged.
    if unknown_counts:
        strip_next_list['enabled'] = True
    prepare.click()
    expect(page.locator('.dataset-item.active')).to_contain_text('결측값 처리본', timeout=30_000)
    expect(page.locator('.analysis-meta')).to_have_count(0)
    expect(page.get_by_role('button', name='분석 실행', exact=True)).to_be_enabled(timeout=20_000)
    if unknown_counts:
        assert strip_next_list['used'], 'row-count fallback was not exercised'
        expect(page.locator('.toast')).to_contain_text('준비 완료. 설정을 확인하고 분석을 실행하세요.')
        expect(page.locator('.toast')).not_to_contain_text('처리 전 16행')
    else:
        expect(page.locator('.toast')).to_contain_text('처리 전 16행 → 처리 후 16행')

    # Verify original nulls remain and prepared values are filled exactly.
    response = page.request.get(f'{base}/api/datasets')
    assert response.ok, response.text()
    datasets = response.json()
    source = next(item for item in datasets if item['name'] == filename)
    derived = next(item for item in datasets if item['name'].startswith(filename) and item['id'] != source['id'])
    assert source['rows'] == 16 and derived['rows'] == 16, (source['rows'], derived['rows'])
    source_response = page.request.post(f"{base}/api/datasets/{source['id']}/query", data={'columns': ['score', 'visits'], 'offset': 0, 'limit': 100})
    assert source_response.ok, source_response.text()
    source_rows = source_response.json()['rows']
    assert len(source_rows) == 16
    assert sum(row['score'] is None for row in source_rows) == 3
    assert sum(row['visits'] is None for row in source_rows) == 2
    prepared_response = page.request.post(f"{base}/api/datasets/{derived['id']}/query", data={'columns': ['score', 'visits'], 'offset': 0, 'limit': 100})
    assert prepared_response.ok, prepared_response.text()
    prepared_rows = prepared_response.json()['rows']
    assert len(prepared_rows) == 16
    assert all(row['score'] is not None and row['visits'] is not None for row in prepared_rows)
    assert prepared_rows[2]['score'] == 20 and prepared_rows[7]['score'] == 20
    assert prepared_rows[4]['visits'] == 10 and prepared_rows[9]['visits'] == 10

    # Config survives dataset replacement; execution happens only after the
    # explicit user click above this assertion block.
    expect(page.locator('.method-picker [data-method-id="correlation"]')).to_have_attribute('aria-pressed', 'true')
    expect(page.get_by_label('상관계수')).to_have_value('spearman')
    expect(page.get_by_role('checkbox', name='score', exact=True)).to_be_checked()
    expect(page.get_by_role('checkbox', name='visits', exact=True)).to_be_checked()
    assert not errors, errors
    if execute:
        run = page.get_by_role('button', name='분석 실행', exact=True)
        run.click()
        expect(page.locator('.analysis-meta')).to_be_visible(timeout=30_000)
        expect(page.locator('.analysis-results')).to_contain_text('Spearman', timeout=30_000)
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8011')
    parser.add_argument('--screenshot', default='/tmp/prism-missing-preparation-ko.png')
    args = parser.parse_args()
    base = args.url.rstrip('/')
    with tempfile.TemporaryDirectory(prefix='prism-null-upload-') as temp:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),
                args=['--no-sandbox'],
            )
            page = browser.new_page(viewport={'width': 1440, 'height': 1400}, locale='ko-KR')
            page.set_default_timeout(20_000)
            profile = page.request.get(f'{base}/api/me').json()
            profile['preferences'].update(language='ko', auto_recommend=False)
            changed = page.request.patch(f'{base}/api/me', data={k: profile[k] for k in ('display_name', 'preferences', 'revision')})
            assert changed.ok, changed.text()

            first_name = f'missing-values-flow-{uuid.uuid4().hex[:8]}.csv'
            first_path = Path(temp) / first_name
            first_path.write_text(FIXTURE, encoding='utf-8')
            test_flow(page, base, first_name, first_path, screenshot=args.screenshot, execute=True)

            # Exercise the row-count-unknown toast fallback in a separate
            # browser context. Keep this result unrun to prove it awaits review.
            second_name = f'missing-values-fallback-{uuid.uuid4().hex[:8]}.csv'
            second_path = Path(temp) / second_name
            second_path.write_text(FIXTURE, encoding='utf-8')
            fallback = browser.new_page(viewport={'width': 1440, 'height': 1400}, locale='ko-KR')
            fallback.set_default_timeout(20_000)
            test_flow(fallback, base, second_name, second_path, unknown_counts=True, execute=False)
            browser.close()
    print('PASS: analysis missing-value flow, retained selections across method/scope changes, empty-selection guard, complete median-filled data, both count-known/unknown review notices, and successful Spearman execution.')
    print(f'Korean disclosure screenshot: {args.screenshot}')


if __name__ == '__main__':
    main()
