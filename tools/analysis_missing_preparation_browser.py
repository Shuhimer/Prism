"""Browser regression for analysis-time missing-value preparation.

Run against an isolated local API/UI instance, for example:
  python tools/analysis_missing_preparation_browser.py --url http://127.0.0.1:8011
"""
import argparse
import json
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8011')
    parser.add_argument('--screenshot', default='/tmp/prism-missing-preparation-ko.png')
    args = parser.parse_args()
    base = args.url.rstrip('/')
    filename = f'missing-values-flow-{uuid.uuid4().hex[:8]}.csv'
    with tempfile.TemporaryDirectory(prefix='prism-null-upload-') as temp:
        csv_path = Path(temp) / filename
        csv_path.write_text(FIXTURE, encoding='utf-8')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),
                args=['--no-sandbox'],
            )
            page = browser.new_page(viewport={'width': 1440, 'height': 1400}, locale='ko-KR')
            page.set_default_timeout(20_000)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))

            profile = page.request.get(f'{base}/api/me').json()
            profile['preferences'].update(language='ko', auto_recommend=False)
            changed = page.request.patch(f'{base}/api/me', data={k: profile[k] for k in ('display_name', 'preferences', 'revision')})
            assert changed.ok, changed.text()

            # Exercise the actual file input and browser upload flow.
            page.goto(f'{base}/?view=work')
            page.locator('input[type=file][aria-label="데이터 파일 업로드"]').set_input_files(str(csv_path))
            expect(page.get_by_text(filename, exact=True).first).to_be_visible(timeout=20_000)
            expect(page.locator('.dataset-item').filter(has_text=filename)).to_contain_text('16행 · 3개 컬럼', timeout=20_000)

            # Correlation defaults to two numeric columns; retain an explicit
            # Spearman choice while creating a median-filled derived dataset.
            navigation_item(page, '상관·연관 분석').click()
            method = page.locator('.method-picker [data-method-id="correlation"]')
            expect(method).to_have_attribute('aria-pressed', 'true')
            coefficient = page.get_by_label('상관계수')
            expect(coefficient).to_have_value('pearson')
            coefficient.select_option('spearman')
            expect(coefficient).to_have_value('spearman')

            details = page.locator('.analysis-missing-preparation')
            details.locator('summary').click()
            expect(details).to_contain_text('score')
            expect(details).to_contain_text('결측값: 3')
            expect(details).to_contain_text('결측값: 2')
            page.get_by_label('처리 방법').select_option('fill_median')
            for column in ('score', 'visits'):
                checkbox = details.locator('fieldset').get_by_label(column, exact=False)
                if not checkbox.is_checked():
                    checkbox.check()
            expect(details.get_by_role('button', name='새 데이터셋으로 분석 계속')).to_be_enabled()
            page.locator('.toast').wait_for(state='hidden', timeout=10_000)
            details.screenshot(path=args.screenshot)

            details.get_by_role('button', name='새 데이터셋으로 분석 계속').click()
            expect(page.get_by_text('처리한 데이터셋으로 전환했습니다. 분석 설정을 확인한 뒤 실행하세요.')).to_be_visible(timeout=30_000)

            # Confirm source preservation and derived data quality via API.
            datasets_response = page.request.get(f'{base}/api/datasets')
            assert datasets_response.ok, datasets_response.text()
            datasets = datasets_response.json()
            assert isinstance(datasets, list), type(datasets)
            source = next(item for item in datasets if item['name'] == filename)
            derived = next(item for item in datasets if item['name'].startswith(filename) and item['id'] != source['id'])
            assert source['rows'] == 16 and derived['rows'] == 16, (source['rows'], derived['rows'])
            source_query = page.request.post(f"{base}/api/datasets/{source['id']}/query", data={'columns': ['score', 'visits'], 'offset': 0, 'limit': 100})
            assert source_query.ok, source_query.text()
            source_rows = source_query.json()['rows']
            assert len(source_rows) == 16
            assert sum(row['score'] is None for row in source_rows) == 3
            assert sum(row['visits'] is None for row in source_rows) == 2
            query = page.request.post(f"{base}/api/datasets/{derived['id']}/query", data={'columns': ['score', 'visits'], 'offset': 0, 'limit': 100})
            assert query.ok, query.text()
            prepared_rows = query.json()['rows']
            assert len(prepared_rows) == 16, len(prepared_rows)
            assert all(row['score'] is not None and row['visits'] is not None for row in prepared_rows)
            # Medians across the source finite values are score=20 and visits=10.
            assert prepared_rows[2]['score'] == 20 and prepared_rows[7]['score'] == 20
            assert prepared_rows[4]['visits'] == 10 and prepared_rows[9]['visits'] == 10

            # Configuration must survive the dataset swap; then run the real analysis.
            expect(page.locator('.method-picker [data-method-id="correlation"]')).to_have_attribute('aria-pressed', 'true')
            expect(page.get_by_label('상관계수')).to_have_value('spearman')
            for column in ('score', 'visits'):
                expect(page.get_by_role('checkbox', name=column, exact=True)).to_be_checked()
            expect(page.locator('.dataset-item.active')).to_contain_text('결측값 처리본')
            run = page.get_by_role('button', name='분석 실행', exact=True)
            expect(run).to_be_enabled(timeout=20_000)
            run.click()
            expect(page.locator('.analysis-meta')).to_be_visible(timeout=30_000)
            expect(page.locator('.analysis-results')).to_contain_text('Spearman', timeout=30_000)
            assert not errors, errors
            print('PASS: CSV upload (16 rows, 2 missing numeric columns); median-filled derived dataset (16 complete rows); Spearman correlation/settings retained; analysis completed.')
            print(f'Korean disclosure screenshot: {args.screenshot}')
            browser.close()


if __name__ == '__main__':
    main()
