"""Verify expert regression role availability against real dataset metadata."""
from pathlib import Path
import hashlib
import math
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT)]
from browser_navigation import navigation_item
from chart_analysis_review.runtime import Review, chromium
from browser_inputs import select_value


def metadata_csv():
    rows = ['x,y,sparse,constant,label']
    for index in range(48):
        x = index + 1
        y = 6 + 2.1 * x + math.sin(index) * .3
        sparse = f'{x / 10:.3f}' if index < 2 else ''
        group = 'A' if index < 24 else 'B'
        rows.append(f'{x},{y:.5f},{sparse},7,{group}')
    return ('\n'.join(rows) + '\n').encode()


def method_from_request(response):
    try:
        return response.request.post_data_json['config']['method']
    except (AttributeError, KeyError, TypeError):
        return None


def availability_response(response, method=None):
    if '/analysis/availability' not in response.url or response.request.method != 'POST':
        return False
    return method is None or method_from_request(response) == method


def capture_focused(review, page, name):
    path = review.output / name
    page.screenshot(path=str(path), full_page=False)
    review.report['screenshots_sha256'][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    review.report['actual_surface'] = page.evaluate(
        "getComputedStyle(document.documentElement).getPropertyValue('--surface').trim()")


def main():
    output = Path('/tmp/prism-statistics-flow/after/column-availability')
    review = Review(95, ROOT / 'frontend/dist', output)
    review.theme = 'light'
    try:
        with review.server() as url, review.client(url) as client:
            review.profile(client)
            review.upload(client, 'role-availability-48-rows.csv', metadata_csv())
            with sync_playwright() as playwright:
                browser, page = chromium(playwright, review)
                try:
                    page.goto(url + '/?view=work')
                    page.wait_for_load_state('networkidle')
                    with page.expect_response(lambda response: availability_response(response)) as initial:
                        navigation_item(page, 'Regression models').click()
                    first = initial.value
                    assert first.status == 200, (first.status, first.url)

                    linear = page.locator('[data-method-id="regression"]')
                    expect(linear).to_be_visible()
                    if linear.get_attribute('aria-pressed') != 'true':
                        with page.expect_response(lambda response: availability_response(response, 'regression')) as configured:
                            linear.click()
                        response = configured.value
                    else:
                        response = first
                    assert response.status == 200, (response.status, response.url)
                    assert method_from_request(response) == 'regression', method_from_request(response)
                    payload = response.json()
                    assert payload['metadata_status'] == 'available', payload
                    sparse_target = payload['roles']['target']['sparse']
                    assert sparse_target['status'] == 'unavailable', sparse_target
                    assert sparse_target['valid_rows_upper_bound'] == 2, sparse_target
                    assert sparse_target['minimum_rows'] == 5, sparse_target
                    expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_visible()

                    target = page.get_by_role('combobox', name='The target variable (Y)', exact=True)
                    # Set a valid target so sparse can move out of its feature
                    # role and be inspected in both role-specific selectors.
                    with page.expect_response(lambda item: availability_response(item, 'regression')) as role_refresh:
                        select_value(target, 'y')
                    assert role_refresh.value.status == 200
                    features = page.locator('.feature-selector')
                    sparse_chip = features.locator('.feature-chips button').filter(has_text='sparse')
                    if sparse_chip.count():
                        expect(sparse_chip).to_be_visible()
                        expect(features.locator('.feature-option').filter(has_text='sparse').locator('input[type="checkbox"]')).to_be_checked()
                        with page.expect_response(lambda item: availability_response(item, 'regression')) as remove_refresh:
                            sparse_chip.click()
                        assert remove_refresh.value.status == 200
                    expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_enabled(timeout=30000)

                    target.fill('sparse')
                    sparse_option = page.locator('.search-select-popup [role="option"][data-value="sparse"]')
                    expect(sparse_option).to_have_attribute('aria-disabled', 'true')
                    expect(sparse_option).to_contain_text('5')
                    expect(sparse_option).to_contain_text('2')
                    target.evaluate('(node) => window.scrollBy(0, node.getBoundingClientRect().top - 500)')
                    capture_focused(review, page, '01-target-sparse-disabled.png')
                    target.press('Enter')
                    expect(target).to_have_attribute('data-value', 'y')

                    # Invalid type choices stay discoverable with a reason.
                    target.fill('label')
                    wrong_type = page.locator('.search-select-popup [role="option"][data-value="label"]')
                    expect(wrong_type).to_have_attribute('aria-disabled', 'true')
                    expect(wrong_type).to_contain_text('numeric')
                    target.press('Escape')

                    # Invalid selected features remain removable. Unselected
                    # invalid features cannot be added; a constant extra feature
                    # remains allowed when a varying predictor is selected.
                    search = features.locator('input[type="search"]')
                    search.fill('sparse')
                    sparse_row = features.locator('.feature-option').filter(has_text='sparse')
                    expect(sparse_row).to_be_visible()
                    sparse_checkbox = sparse_row.locator('input[type="checkbox"]')
                    expect(sparse_checkbox).to_be_disabled()
                    expect(sparse_row.get_by_role('button', name='sparse · Help')).to_be_visible()
                    help_button = sparse_row.get_by_role('button', name='sparse · Help')
                    help_button.focus()
                    tooltip = page.get_by_role('tooltip')
                    expect(tooltip).to_be_visible()
                    expect(tooltip).to_contain_text('Requires at least 5 valid values')

                    # Find the predictor checkbox for the constant column.
                    search.fill('constant')
                    constant_row = features.locator('.feature-option').filter(has_text='constant')
                    expect(constant_row).to_be_visible()
                    expect(constant_row.locator('input[type="checkbox"]')).to_be_enabled()
                    search.fill('label')
                    label_row = features.locator('.feature-option').filter(has_text='label')
                    expect(label_row).to_be_visible()
                    expect(label_row.locator('input[type="checkbox"]')).to_be_disabled()
                    expect(label_row.get_by_role('button', name='label · Help')).to_be_visible()

                    # Restore the sparse reason for a compact, reviewable capture.
                    search.fill('sparse')
                    if not sparse_checkbox.is_checked():
                        help_button = sparse_row.get_by_role('button', name='sparse · Help')
                        expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_enabled(timeout=30000)
                        help_button.scroll_into_view_if_needed()
                        help_button.focus()
                        expect(page.get_by_role('tooltip')).to_be_visible()
                    capture_focused(review, page, '02-invalid-sparse-feature-help.png')
                    review.check('The real 200 availability response reports only two valid sparse values; disabled target and feature choices explain the count, invalid auto-selected features can be removed, categorical predictors remain visible, and a constant extra predictor is allowed when x varies')
                finally:
                    browser.close()
    except BaseException as error:
        review.finish(error)
        raise
    else:
        review.finish()
        print(f'Column availability browser check passed; artifacts: {output}')


if __name__ == '__main__':
    main()
