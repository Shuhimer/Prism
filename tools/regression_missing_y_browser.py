"""Check missing regression outcome guidance and recovery in a real Korean UI."""
import argparse
import math
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from chart_analysis_review.runtime import ROOT, Review, chromium


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-regression-missing-y'))
    args = parser.parse_args()
    review = Review(0, args.dist, args.output)
    try:
        with review.server() as url, review.client(url) as client:
            profile = client.get('/api/me').json()
            profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
            client.patch('/api/me', json={k: profile[k] for k in ('display_name', 'preferences', 'revision')}).raise_for_status()
            rows = ['x,y'] + [f'{i},{2*i + math.sin(i)}' for i in range(80)]
            name = 'Regression missing outcome.csv'
            review.upload(client, name, ('\n'.join(rows) + '\n').encode())
            with sync_playwright() as pw:
                browser, page = chromium(pw, review)
                console_errors = []
                page.on('console', lambda message: console_errors.append((message.text, message.location)) if message.type == 'error' else None)
                try:
                    requests = []
                    page.on('request', lambda request: requests.append(request.post_data_json) if request.method == 'POST' and '/analysis/validate' in request.url else None)
                    page.goto(url + '/?view=work')
                    page.locator('#library-data-tab').click()
                    page.locator('.dataset-list button').filter(has_text=name).click()
                    navigation_item(page, '분석 길잡이').click()
                    page.locator('.workflow-chooser').get_by_role('button', name='회귀 분석 절차', exact=True).click()
                    page.get_by_role('button', name='선형 회귀로 바로 이동', exact=True).click()
                    outcome = page.get_by_role('combobox', name='설명하거나 예측할 결과 (Y)', exact=True)
                    readiness = page.locator('.analysis-run-readiness')
                    run = page.get_by_role('button', name='분석 실행', exact=True)
                    expect(outcome).to_have_attribute('data-value', '')
                    expect(run).to_be_disabled()
                    expect(readiness).to_contain_text('설명하거나 예측할 결과 (Y)를 선택하세요.', timeout=15000)
                    page.wait_for_timeout(900)  # Longer than the validation debounce.
                    assert not any(not request.get('target') for request in requests), requests
                    sequence = page.locator('.regression-sequence-step')
                    panel = page.locator('.config-panel')
                    sequence_box, panel_box, outcome_box = sequence.bounding_box(), panel.bounding_box(), outcome.bounding_box()
                    assert sequence_box['width'] >= panel_box['width'] * .9, (sequence_box, panel_box)
                    assert outcome_box['y'] >= sequence_box['y'] + sequence_box['height'], (sequence_box, outcome_box)
                    page.screenshot(path=str(args.output / '01-missing-y-ko.png'), full_page=True)
                    readiness.get_by_role('button').click()
                    expect(outcome).to_be_focused()
                    select_value(outcome, 'y')
                    page.get_by_role('checkbox', name='x', exact=True).check()
                    expect(run).to_be_enabled(timeout=30000)
                    requests.clear()
                    select_value(outcome, '')
                    expect(run).to_be_disabled()
                    expect(readiness).to_contain_text('설명하거나 예측할 결과 (Y)를 선택하세요.', timeout=15000)
                    page.wait_for_timeout(900)
                    assert not any(not request.get('target') for request in requests), requests
                    select_value(outcome, 'y')
                    expect(run).to_be_enabled(timeout=30000)
                    # Fresh page, direct method picker, with no guide setup.
                    page.goto(url + '/?view=work')
                    page.locator('#library-data-tab').click()
                    page.locator('.dataset-list button').filter(has_text=name).click()
                    navigation_item(page, '회귀·분류').click()
                    page.locator('.method-picker [data-method-id="regression"]').click()
                    select_value(page.get_by_role('combobox', name='설명하거나 예측할 결과 (Y)', exact=True), '')
                    expect(page.locator('.analysis-run-readiness')).to_contain_text('설명하거나 예측할 결과 (Y)를 선택하세요.', timeout=15000)
                    expect(page.get_by_role('button', name='분석 실행', exact=True)).to_be_disabled()
                    assert not review.report['page_errors'], review.report['page_errors']
                    assert not [error for error in console_errors if not error[1]['url'].endswith('/favicon.ico')], console_errors
                    review.check('Korean linear regression identifies missing Y, focuses the outcome, disables execution, and recovers after selection and clearing')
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
