"""Check that below-minimum sample methods expose a keyboard-readable reason."""
from pathlib import Path
import hashlib
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT)]
from chart_analysis_review.runtime import Review, chromium
from browser_navigation import navigation_item


def capture_focused(review, page, name):
    path = review.output / name
    page.screenshot(path=str(path), full_page=False)
    review.report['screenshots_sha256'][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    review.report['actual_surface'] = page.evaluate(
        "getComputedStyle(document.documentElement).getPropertyValue('--surface').trim()")


def main():
    dist = ROOT / 'frontend/dist'
    output = Path('/tmp/prism-statistics-flow/after/availability')
    review = Review(94, dist, output)
    review.theme = 'light'
    try:
        with review.server() as url, review.client(url) as client:
            review.profile(client)
            review.upload(client, 'four-categorical-rows.csv',
                          b'category\nA\nA\nB\nB\n')
            with sync_playwright() as playwright:
                browser, page = chromium(playwright, review)
                try:
                    page.goto(url + '/?view=work')
                    page.wait_for_load_state('networkidle')
                    with page.expect_response(lambda response: '/analysis/availability' in response.url and response.request.method == 'POST') as checked:
                        navigation_item(page, 'Analysis guide').click()
                    assert checked.value.status == 200, (checked.value.status, checked.value.url)
                    method_status = checked.value.json()['methods']['logistic_classification']
                    assert method_status['status'] == 'unavailable', method_status
                    assert method_status['minimum_rows'] == 30, method_status
                    expect(page.locator('.analysis-guide')).to_be_visible()
                    for option in ('modeling', 'independent', 'predict', 'categorical'):
                        page.locator(f'[data-guide-option="{option}"]').click()
                    candidate = page.locator('[data-guide-method="logistic_classification"]')
                    expect(candidate).to_have_attribute('aria-disabled', 'true')
                    assert candidate.evaluate('(node) => node.disabled === false'), 'Unavailable guidance buttons must remain keyboard focusable.'
                    # A blocked setup button remains keyboard focusable and gives
                    # its exact reason through a live tooltip and aria-describedby.
                    candidate.focus()
                    tooltip = page.get_by_role('tooltip')
                    expect(tooltip).to_be_visible()
                    expect(tooltip).to_contain_text('Requires at least 30 rows; this dataset has 4')
                    expect(candidate).to_have_attribute('aria-describedby', tooltip.get_attribute('id'))
                    candidate.scroll_into_view_if_needed()
                    capture_focused(review, page, '01-four-row-no-numeric-classifier-blocked-tooltip.png')
                    candidate.press('Enter')
                    expect(page.locator('.analysis-guide')).to_be_visible()
                    expect(page.locator('[data-guide-method="logistic_classification"]')).to_have_attribute('aria-disabled', 'true')
                    candidate.press('Space')
                    expect(page.locator('.analysis-guide')).to_be_visible()
                    review.check('The API reports a 30-row minimum for classifier setup on a four-row categorical-only dataset; the focusable aria-disabled button exposes its reason and blocks Enter/Space activation')
                finally:
                    browser.close()
    except BaseException as error:
        review.finish(error)
        raise
    else:
        review.finish()
        print(f'Availability tooltip browser check passed; artifacts: {output}')


if __name__ == '__main__':
    main()
