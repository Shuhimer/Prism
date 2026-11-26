"""Exercise discovery, a suggested text transform, preview, output creation and analysis handoff."""
import argparse
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from browser_navigation import navigation_item
from chart_analysis_review.runtime import ROOT, Review, chromium


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-column-journey'))
    args = parser.parse_args()
    review = Review(0, args.dist, args.output)
    with review.server() as url, review.client(url) as client:
        profile = client.get('/api/me').json()
        profile['preferences'].update(language='ko', auto_recommend=False)
        client.patch('/api/me', json={key: profile[key] for key in ('display_name','preferences','revision')}).raise_for_status()
        filename = '지역별 매출.csv'
        source = review.upload(client, filename, '지역,매출\n" 서울 ",150\n"부산 ",85\n서울,170\n'.encode())
        with sync_playwright() as pw:
            browser, page = chromium(pw, review)
            try:
                page.goto(url+'/?view=work')
                page.locator('#library-data-tab').click()
                page.locator('.dataset-list button').filter(has_text=filename).click()
                navigation_item(page, '데이터 탐색').click()
                page.get_by_role('tab',name='분포',exact=True).click()
                page.locator('.distribution-column-card').filter(has_text='지역').click()
                page.get_by_role('button',name='이 열 전처리',exact=True).click()
                plan = page.locator('.prepare-by-column')
                expect(plan.get_by_role('combobox')).to_have_attribute('data-value','지역')
                expect(plan.get_by_text('앞뒤 공백 정리',exact=True)).to_be_visible()
                plan.screenshot(path=str(args.output/'01-column.png'))
                plan.get_by_role('button',name='앞뒤 공백 정리').click()
                dialog = page.get_by_role('dialog')
                expect(dialog.get_by_label('1단계 대상 컬럼',exact=True)).to_have_attribute('data-value','지역')
                dialog.get_by_role('button',name='변경 미리보기',exact=True).click()
                expect(dialog.locator('.prepare-result-grid')).to_contain_text('서울',timeout=30000)
                dialog.locator('.prepare-result-grid').screenshot(path=str(args.output/'02-preview.png'))
                dialog.get_by_role('button',name='설정 적용',exact=True).click()
                page.get_by_role('button',name='선택 출력 생성',exact=True).click()
                output = page.locator('.dag-created')
                expect(output).to_be_visible(timeout=30000)
                datasets=client.get('/api/datasets').json()
                derived=next(item['id'] for item in datasets if item['id']!=source)
                def regions(identifier):
                    response=client.post(f'/api/datasets/{identifier}/query',json={'columns':['지역'],'limit':3})
                    response.raise_for_status()
                    return [row['지역'] for row in response.json()['rows']]
                assert regions(source)==[' 서울 ','부산 ','서울']
                assert regions(derived)==['서울','부산','서울']
                output.get_by_role('button',name='이 데이터로 분석',exact=True).click()
                expect(page.locator('.analysis-guide')).to_be_visible()
                expect(page.locator('.dataset-item.active')).to_contain_text('전처리 결과')
                assert not review.report['page_errors'],review.report['page_errors']
                print('PASS: selected explorer column → trim preview → separate output → analysis guide')
            finally:
                browser.close()


if __name__=='__main__':
    main()
