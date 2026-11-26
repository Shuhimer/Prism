"""Open each guided workflow using a real Korean browser and disposable API."""
import argparse
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from chart_analysis_review.runtime import ROOT, Review, chromium


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-analysis-sequences'))
    args = parser.parse_args()
    review = Review(0, args.dist, args.output)
    try:
        with review.server() as url, review.client(url) as client:
            profile = client.get('/api/me').json()
            profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
            client.patch('/api/me', json={k: profile[k] for k in ('display_name', 'preferences', 'revision')}).raise_for_status()
            name = 'Workflow example.csv'
            review.upload(client, name, ('x,y,group\n' + ''.join(f'{i},{i*2},{i%2}\n' for i in range(120))).encode())
            with sync_playwright() as pw:
                browser, page = chromium(pw, review)
                try:
                    for kind in ('descriptive', 'comparison', 'time'):
                        page.goto(url + '/?view=work')
                        page.locator('#library-data-tab').click()
                        page.locator('.dataset-list button').filter(has_text=name).click()
                        navigation_item(page, '분석 길잡이').click()
                        chooser = page.locator('.workflow-chooser')
                        label = {'descriptive': '기술통계 절차', 'comparison': '집단 비교 절차', 'time': '시계열 분석 절차'}[kind]
                        chooser.get_by_role('button', name=label, exact=True).click()
                        section = page.locator('.analysis-sequences .regression-sequence-guide')
                        expect(section).to_be_visible()
                        if kind == 'comparison':
                            design = section.get_by_role('combobox')
                            assert design.locator('option').evaluate_all('(options) => options.map(o => o.value).filter(Boolean)') == ['two_groups', 'many_groups', 'paired']
                            design.click()
                            page.locator('.analysis-sequences').screenshot(path=str(args.output / 'group-comparison-ko.png'))
                            design.press('Escape')
                            select_value(design, 'paired')
                        section.locator('.button.primary').click()
                        trail = page.locator('.analysis-settings-disclosure .regression-sequence-step')
                        expect(trail).to_be_visible()
                        if kind == 'comparison':
                            expect(trail).to_contain_text('대응')
                        if kind == 'descriptive':
                            for column in ('x', 'y'):
                                checkbox = page.get_by_role('checkbox', name=column, exact=True)
                                if not checkbox.is_checked():
                                    checkbox.check()
                            run = page.get_by_role('button', name='분석 실행', exact=True)
                            expect(run).to_be_enabled(timeout=30000)
                            run.click()
                            expect(page.locator('.analysis-result-actions')).to_be_visible(timeout=60000)
                            page.get_by_role('button', name='다음 단계 열기', exact=True).click()
                            expect(page.locator('.regression-sequence-step [aria-current=step]')).to_contain_text('분포 확인')
                            for column in ('x', 'y'):
                                expect(page.get_by_role('checkbox', name=column, exact=True)).to_be_checked()
                            expect(run).to_be_enabled(timeout=30000)
                            run.click()
                            expect(page.locator('.analysis-result-actions')).to_be_visible(timeout=60000)
                    assert not review.report['page_errors'], review.report['page_errors']
                    review.check('Descriptive, comparison and time workflows open in Korean; comparison design choices are available and paired design is retained')
                except Exception:
                    page.screenshot(path=str(args.output / 'failure.png'), full_page=True)
                    raise
                finally:
                    browser.close()
        review.finish()
        print('PASS:', args.output)
    except Exception as error:
        review.finish(error)
        raise


if __name__ == '__main__':
    main()
