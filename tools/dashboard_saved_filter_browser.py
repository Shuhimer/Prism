"""Verify a saved regional chart through load, dashboard selection and reset."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from chart_analysis_review.runtime import ROOT, Review, chromium


def check(review):
    with review.server() as url, review.client(url) as client, sync_playwright() as playwright:
        profile = client.get('/api/me').json()
        profile['preferences'].update(language='ko', theme='light')
        client.patch('/api/me', json={key: profile[key] for key in (
            'display_name', 'preferences', 'revision')}).raise_for_status()
        dataset = review.upload(client, '지역 매출.csv', '지역,매출\n서울,100\n서울,200\n부산,400\n'.encode())
        saved = {'column': '지역', 'operator': 'in', 'values': ['서울']}
        widgets = []
        for index, (name, title) in enumerate([('seoul', '서울 매출'), ('selection', '전체 지역')]):
            widgets.append({
                'id': name, 'kind': 'chart', 'placed': True, 'datasetId': dataset,
                'layout': {'x': index * 500, 'y': 0, 'w': 490, 'h': 340, 'z': index + 1},
                'config': {'kind': 'bar', 'x': '지역', 'y': '매출', 'aggregation': 'sum',
                           'title': title, 'cross_filters': [saved] if name == 'seoul' else []}
            })
        client.put('/api/dashboards/region-review', json={
            'name': '지역별 매출', 'widgets': widgets}).raise_for_status()

        browser, page = chromium(playwright, review)
        try:
            def saved_chart(response):
                if response.request.method != 'POST' or not response.url.endswith(f'/datasets/{dataset}/chart'):
                    return False
                return saved in (response.request.post_data_json.get('cross_filters') or [])

            with page.expect_response(saved_chart) as received:
                page.goto(url + '/?board=region-review')
            assert received.value.json()['data'] == [{'label': '서울', 'value': 300}]
            target = page.locator('[data-widget-id="seoul"].dashboard-widget')
            source = page.locator('[data-widget-id="selection"].dashboard-widget')
            target.get_by_role('button', name='항목 선택', exact=True).click()
            expect(target.get_by_role('combobox').locator('option')).to_have_count(2)
            source.get_by_role('button', name='항목 선택', exact=True).click()
            source.get_by_role('combobox').select_option(label='지역: 부산')
            expect(target.locator('.linked-empty')).to_be_visible()
            page.get_by_role('button', name='전체 초기화', exact=True).click()
            expect(target.get_by_role('combobox').locator('option')).to_have_count(2)
            expect(target.get_by_role('combobox').locator('option').last).to_have_text('지역: 서울')
            target.get_by_role('button', name='항목 선택', exact=True).click()
            source.get_by_role('button', name='항목 선택', exact=True).click()
            expect(target.locator('canvas').first).to_be_visible()
            page.screenshot(path=str(review.output / 'dashboard-saved-region.png'), animations='disabled')
            assert not review.report['page_errors'], review.report['page_errors']
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-dashboard-region'))
    args = parser.parse_args()
    check(Review(0, args.dist.resolve(), args.output.resolve()))
    print('Passed saved region, conflicting selection and reset.')
