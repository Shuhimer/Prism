"""Focused browser checks for analysis progress, history and execution scope UX.

Runs against a disposable local API and a built frontend. Analysis jobs, cluster
capabilities, and validation responses are explicitly mocked in the scenarios
that need controlled timing; dataset upload, one saved analysis result, and
history reads use the real API.
"""
import argparse
import json
import shutil
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser_navigation import navigation_item
from chart_analysis_review.runtime import Review, chromium


ROOT = Path(__file__).resolve().parents[1]


def fixture_csv():
    return ('x,y,group\n' + '\n'.join(
        f'{i},{i * 2 + (i % 3)},{"ABC"[i % 3]}' for i in range(120)) + '\n').encode()


def create_real_result(client, dataset_id):
    response = client.post(
        f'/api/datasets/{dataset_id}/analysis?background=true',
        json={'method': 'descriptive', 'features': ['x', 'y']},
    )
    response.raise_for_status()
    submitted = response.json()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + submitted['id']).json()
        if job['status'] == 'succeeded':
            result = job.get('result', {}).get('analysis')
            assert result and result['dataset_id'] == dataset_id, job
            assert client.get('/api/analysis-runs/' + submitted['id']).status_code == 200
            return submitted['id'], result
        assert job['status'] not in {'failed', 'cancelled'}, job
        time.sleep(.05)
    raise AssertionError('Precreated real analysis result did not finish')


def open_analysis(page, url, filename, category):
    page.goto(url + '/?view=work', wait_until='domcontentloaded')
    expect(page.locator('.hierarchical-navigation')).to_be_visible(timeout=30000)
    item = page.locator('.dataset-list button').filter(has_text=filename)
    if item.get_attribute('aria-current') != 'true':
        expect(item).to_be_enabled(timeout=30000)
        item.click()
    navigation_item(page, category).click()
    expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_visible(timeout=30000)


def mock_cluster(page):
    # The disposable backend is local; these two browser routes make the app
    # exercise the shared-workspace cancellation affordance without a cluster.
    page.route('**/api/capabilities*', lambda route: route.fulfill(json={'mode': 'cluster'}))
    page.route('**/api/shared-dashboards*', lambda route: route.fulfill(json=[]))


def validation_response(route):
    route.fulfill(json={
        'valid': True, 'errors': [], 'warnings': [], 'valid_rows': 120,
        'scope': {'source_limit': 120, 'valid_limit': 120, 'sample_limit': 1000,
                  'sampling': True, 'streamed': False, 'tuning_limit': 1000},
    })


def select_tree_regression(page):
    page.locator('.method-picker:visible .picker-grid button[data-method-id="decision_tree_regression"]').click()
    expect(page.locator('.analysis-role-settings')).to_be_visible(timeout=10000)


def scenario_history_progress_cancel_409(browser, url, dataset_id, filename, out, report):
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    mock_cluster(page)
    history_requests = []
    page.on('request', lambda request: history_requests.append(request.url)
            if '/api/analysis-runs?dataset_id=' in request.url else None)
    open_analysis(page, url, filename, 'Regression models')
    page.wait_for_timeout(300)
    assert len(history_requests) == 0, history_requests
    page.screenshot(path=str(out / 'analysis-entry.png'), full_page=False)
    toggle = page.locator('summary[aria-label="Saved analysis runs"]')
    toggle.click()
    expect(page.get_by_role('combobox', name='Saved analysis runs')).to_be_enabled(timeout=10000)
    assert len(history_requests) == 1, history_requests
    page.screenshot(path=str(out / 'history-open.png'), full_page=False)
    toggle.click()
    report.check('History is not requested on analysis entry; opening Saved analysis runs makes one request.')

    select_tree_regression(page)
    page.route(f'**/api/datasets/{dataset_id}/analysis/validate*', validation_response)
    page.route(f'**/api/datasets/{dataset_id}/analysis?background=true',
               lambda route: route.fulfill(status=202, json={
                   'id': 'ux-running-job', 'status': 'queued',
                   'poll_url': '/jobs/ux-running-job', 'cancel_url': '/jobs/ux-running-job/cancel'}))
    polls = []
    def running(route):
        polls.append(time.perf_counter())
        route.fulfill(json={'id': 'ux-running-job', 'status': 'running',
                            'poll_url': '/jobs/ux-running-job',
                            'cancel_url': '/jobs/ux-running-job/cancel'})
    page.route('**/api/jobs/ux-running-job', running)
    run = page.get_by_role('button', name='Run analysis', exact=True)
    expect(run).to_be_enabled(timeout=20000)
    role_input = page.locator('.analysis-role-settings input[role="combobox"]').first
    role_input.focus()
    popup = page.locator('.analysis-role-settings [role="listbox"]')
    expect(popup).to_be_visible(timeout=5000)
    run.click()
    expect(popup).to_have_count(0, timeout=5000)
    progress = page.locator('.analysis-progress')
    expect(progress).to_have_attribute('data-phase', 'running', timeout=10000)
    expect(page.locator('.analysis-results')).to_be_focused(timeout=10000)
    expect(page.locator('.analysis-role-settings')).to_have_attribute('disabled', '', timeout=10000)
    assert role_input.is_disabled() and role_input.evaluate('(input)=>input.matches(":disabled")')
    page.wait_for_timeout(3600)
    expect(page.locator('.analysis-progress-elapsed')).to_be_visible(timeout=5000)
    page.locator('.analysis-results').scroll_into_view_if_needed()
    page.screenshot(path=str(out / 'analysis-running.png'), full_page=False)
    report.check('Queued job becomes running; elapsed time appears after four seconds; results receives focus; role fieldset disables and an open SearchSelect popup closes.')

    cancel_requests = []
    page.route('**/api/jobs/ux-running-job/cancel', lambda route: cancel_requests.append(route))
    cancel = page.get_by_role('button', name='Cancel work.', exact=True)
    expect(cancel).to_be_visible(timeout=10000)
    cancel.evaluate('(button)=>{button.click();button.click()}')
    page.wait_for_timeout(150)
    assert len(cancel_requests) == 1, f'Rapid double click sent {len(cancel_requests)} requests'
    cancel_requests[0].fulfill(status=409, json={'detail': 'Review fixture: job is still running; cancel conflict.'})
    expect(page.get_by_role('alert').filter(has_text='Review fixture: job is still running')).to_be_visible(timeout=10000)
    expect(progress).to_have_attribute('data-phase', 'running')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(out / 'analysis-running-desktop.png'), full_page=False)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.locator('.analysis-results').scroll_into_view_if_needed()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(out / 'analysis-running-mobile.png'), full_page=False)
    assert not errors, errors
    report.check('409 cancel response remains an alert over running progress; same-turn double click sends one cancel request; 1440px and 390px viewports have no horizontal overflow.')
    report.report.setdefault('evidence', {})['history_progress_cancel'] = {
        'history_requests_on_entry': 0, 'history_requests_after_open': len(history_requests),
        'job_polls': len(polls), 'cancel_requests_after_double_click': len(cancel_requests),
        'page_errors': errors,
    }
    page.close()


def scenario_cancel_success_restore(browser, url, dataset_id, filename, run_id, real_result, out, report):
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    mock_cluster(page)
    open_analysis(page, url, filename, 'Regression models')
    select_tree_regression(page)
    page.route(f'**/api/datasets/{dataset_id}/analysis/validate*', validation_response)
    page.route(f'**/api/datasets/{dataset_id}/analysis?background=true',
               lambda route: route.fulfill(status=202, json={
                   'id': 'ux-cancel-race-job', 'status': 'queued',
                   'poll_url': '/jobs/ux-cancel-race-job', 'cancel_url': '/jobs/ux-cancel-race-job/cancel'}))
    state = {'cancelled': False, 'polls': 0}
    def race_poll(route):
        state['polls'] += 1
        status = 'succeeded' if state['cancelled'] else 'running'
        body = {'id': 'ux-cancel-race-job', 'status': status,
                'poll_url': '/jobs/ux-cancel-race-job',
                'cancel_url': '/jobs/ux-cancel-race-job/cancel'}
        if state['cancelled']:
            body['result'] = {'analysis': real_result}
        route.fulfill(json=body)
    def cancel_finishes(route):
        state['cancelled'] = True
        route.fulfill(json={'id': 'ux-cancel-race-job', 'status': 'succeeded'})
    page.route('**/api/jobs/ux-cancel-race-job', race_poll)
    page.route('**/api/jobs/ux-cancel-race-job/cancel', cancel_finishes)
    page.get_by_role('button', name='Run analysis', exact=True).click()
    expect(page.locator('.analysis-progress')).to_have_attribute('data-phase', 'running', timeout=10000)
    page.get_by_role('button', name='Cancel work.', exact=True).click()
    expect(page.locator('.analysis-results .badge')).to_have_text('Done', timeout=20000)
    expect(page.get_by_role('button', name='Cancel work.', exact=True)).to_have_count(0)
    assert page.locator('.analysis-results').inner_text().find('new insights') < 0
    report.check('Cancel endpoint returns succeeded; following succeeded poll with a real analysis payload renders the completed result and no cancelled-empty state.')

    # After busy state ends, SearchSelect must become usable again. Changing the
    # target clears this result, so a second controlled success restores a
    # completed result before the delayed history restore check.
    role_input = page.locator('.analysis-role-settings input[role="combobox"]').first
    expect(role_input).to_be_enabled(timeout=10000)
    role_input.focus()
    popup = page.locator('.analysis-role-settings [role="listbox"]')
    expect(popup).to_be_visible(timeout=5000)
    page.get_by_role('option', name='x', exact=True).click()
    assert role_input.get_attribute('data-value') == 'x'
    page.locator('.feature-selector').get_by_role('checkbox', name='y', exact=True).check()
    report.check('After the busy fieldset re-enables, SearchSelect accepts a new role selection.')

    page.route(f'**/api/datasets/{dataset_id}/analysis?background=true',
               lambda route: route.fulfill(status=202, json={
                   'id': 'ux-restore-seed-job', 'status': 'queued',
                   'poll_url': '/jobs/ux-restore-seed-job'}))
    page.route('**/api/jobs/ux-restore-seed-job', lambda route: route.fulfill(json={
        'id': 'ux-restore-seed-job', 'status': 'succeeded',
        'result': {'analysis': real_result},
    }))
    expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_enabled(timeout=15000)
    page.get_by_role('button', name='Run analysis', exact=True).click()
    expect(page.locator('.analysis-results .badge')).to_have_text('Done', timeout=15000)
    action = page.get_by_role('button', name='Analysis result actions', exact=True)
    expect(action).to_be_visible(timeout=5000)

    toggle = page.locator('summary[aria-label="Saved analysis runs"]')
    toggle.click()
    select = page.get_by_role('combobox', name='Saved analysis runs')
    expect(select).to_be_enabled(timeout=10000)
    assert select.locator(f'option[value="{run_id}"]').count() == 1
    held = []
    page.route(f'**/api/analysis-runs/{run_id}', lambda route: held.append(route))
    select.select_option(value=run_id)
    page.wait_for_timeout(150)
    expect(page.locator('.analysis-progress')).to_have_attribute('data-phase', 'restoring', timeout=5000)
    expect(page.locator('.analysis-results .badge')).to_have_count(0)
    expect(page.get_by_role('button', name='Analysis result actions', exact=True)).to_have_count(0)
    expect(page.get_by_role('button', name='Cancel work.', exact=True)).to_have_count(0)
    assert len(held) == 1, f'Expected one held restore detail request, got {len(held)}'
    page.locator('.analysis-results').scroll_into_view_if_needed()
    page.screenshot(path=str(out / 'analysis-restore-pending.png'), full_page=False)
    page.wait_for_timeout(2000)
    held[0].continue_()
    expect(page.locator('.analysis-results .badge')).to_have_text('Done', timeout=15000)
    report.check('During a delayed restore request, old completion badge/export/cancel affordances are cleared; the saved result returns when the real history response is released.')

    # Capture the final result at actual viewport sizes, with the results panel
    # in view so sticky headers do not appear in the middle of full-page shots.
    page.get_by_role('button', name='The Dark Theme', exact=True).click()
    page.wait_for_timeout(250)
    page.set_viewport_size({'width': 1440, 'height': 1000})
    page.locator('.analysis-results').scroll_into_view_if_needed()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(out / 'analysis-restored-dark-1440.png'), full_page=False)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.locator('.analysis-results').scroll_into_view_if_needed()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(out / 'analysis-restored-dark-390.png'), full_page=False)
    assert not errors, errors
    report.report.setdefault('evidence', {})['cancel_restore'] = {
        'cancel_status': 'succeeded', 'race_polls': state['polls'],
        'restore_requests_held': len(held), 'page_errors': errors,
    }
    page.close()


def scenario_delayed_scope(browser, url, filename, out, report):
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    open_analysis(page, url, filename, 'Statistical inference & tests')
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs…', timeout=15000)
    page.locator('.method-picker:visible .picker-grid button[data-method-id="ttest"]').click()
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs…', timeout=15000)
    pending = []
    page.route('**/api/datasets/*/analysis/validate*', lambda route: pending.append(route))
    page.locator('.method-picker:visible .picker-grid button[data-method-id="normality"]').click()
    deadline = time.monotonic() + 10
    while not pending and time.monotonic() < deadline:
        page.wait_for_timeout(50)
    assert len(pending) == 1, f'Expected one held normality preflight request; got {len(pending)}'
    scope = page.locator('.analysis-execution-scope')
    expect(page.locator('.analysis-preflight')).to_contain_text('Checking analysis inputs…')
    assert 'Applied at the method budget, up to 100,000 rows.' not in scope.inner_text(), scope.inner_text()
    pending[0].fulfill(json={
        'valid': True, 'errors': [], 'warnings': [], 'valid_rows': 120,
        'scope': {'source_limit': 120, 'valid_limit': 120, 'sample_limit': 10000,
                  'sampling': True, 'streamed': False, 'tuning_limit': 10000},
    })
    expect(scope).to_contain_text('Applied at the method budget, up to 10,000 rows.', timeout=10000)
    assert not errors, errors
    page.screenshot(path=str(out / 'analysis-normality-scoped.png'), full_page=False)
    report.check('While normality preflight is held, absent scope does not show the 100,000-row fallback as applied; after mocked 10,000 scope arrives, the cap label shows 10,000.')
    report.report.setdefault('evidence', {})['delayed_scope'] = {
        'held_preflight_requests': len(pending), 'scope_sample_limit': 10000,
        'page_errors': errors,
    }
    page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend' / 'dist')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    review = Review(98, args.dist.resolve(), out)
    review.report.update(
        review='analysis progress/history/restore/scope UX', real_api=True,
        mocked_routes=True,
        mocked_scenarios=[
            'cluster capabilities and empty shared-dashboard list',
            'analysis input validation in controlled job scenarios',
            'queued/running job lifecycle and 409 cancellation response',
            'cancel endpoint returns succeeded while the next job poll returns a real precreated analysis result',
            'second queued/succeeded job used to restore the previous-result state',
            'history detail response held for two seconds during restore',
            'normality preflight held, then returns a 10,000-row scope',
        ],
        real_data_calls=[
            'dataset upload and dataset listing',
            'one real descriptive analysis job and its persisted history detail',
            'saved analysis history list request',
        ],
        viewport={'width': 1440, 'height': 1000},
    )
    try:
        with review.server() as url, review.client(url) as client:
            review.profile(client)
            filename = 'Analysis progress UX fixture.csv'
            dataset_id = review.upload(client, filename, fixture_csv())
            run_id, real_result = create_real_result(client, dataset_id)
            with sync_playwright() as playwright:
                browser, _ = chromium(playwright, review)
                scenario_history_progress_cancel_409(browser, url, dataset_id, filename, out, review)
                scenario_cancel_success_restore(browser, url, dataset_id, filename, run_id, real_result, out, review)
                scenario_delayed_scope(browser, url, filename, out, review)
                browser.close()
        review.finish()
    except BaseException as error:
        review.finish(error)
        raise
    finally:
        shutil.rmtree(review.work, ignore_errors=True)
    print(f'PASS: {out}')


if __name__ == '__main__':
    main()
