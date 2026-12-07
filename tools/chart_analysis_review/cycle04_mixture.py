"""Mixture controls and coherent bounded fitting, including extreme inputs."""
import math

from playwright.sync_api import expect

from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import execute_analysis


def open_mixture(page, url, name, columns=('x', 'y')):
    page.goto(url + '/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page, 'Clustering & dimension reduction').click()
    page.locator('.picker-search input').fill('gaussian')
    method = page.locator('.picker-options button')
    expect(method).to_have_count(1)
    method.focus()
    page.keyboard.press('Enter')
    choose_features(page, columns)


def choose_features(page, columns):
    selector = page.locator('.feature-selector')
    clear = selector.get_by_role('button', name='Clear all', exact=True)
    if clear.is_enabled():
        clear.click()
    for column in columns:
        selector.get_by_role('checkbox', name=column, exact=True).check()


def analysis_checks(review, page, url, client):
    rows = ['x,y']
    rows.extend(f'{(i%2)*5+math.sin(i*.17)*.6:.8f},{(i%2)*-4+math.cos(i*.13)*.7:.8f}' for i in range(15000))
    dataset = review.upload(client, 'C04 mixture populations.csv', ('\n'.join(rows) + '\n').encode())
    open_mixture(page, url, 'C04 mixture populations.csv')
    page.get_by_role('spinbutton', name='Mixture components', exact=True).fill('2')
    select_value(page.get_by_role('combobox', name='Covariance type', exact=True), 'full')
    identifier, result = execute_analysis(page, client, '[data-mixture-receipt=true]')
    model = result['mixture_model']
    assert result['source_rows'] == 15000 and result['used_rows'] == 10000
    assert model['components'] == 2 and model['covariance_type'] == 'full'
    assert math.isclose(sum(model['weights']), 1, abs_tol=1e-10)
    assert model['converged'] is True and model['displayed_rows'] < model['fitted_rows']
    assert result['plot']['coordinate_space'] == 'standardized selected complete rows'
    expect(page.locator('[data-mixture-receipt=true]')).to_contain_text('Standardized')
    expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
    review.capture(page, '03-mixture-bounded-full-covariance.png')
    review.check('Actual Gaussian mixture full-covariance fit uses a 10000-of-15000 complete-row cohort, normalized component weights and explicit standardized display/fitting counts')
    select_value(page.get_by_role('combobox', name='Covariance type', exact=True), 'spherical')
    _, spherical = execute_analysis(page, client, '[data-mixture-receipt=true]')
    assert spherical['mixture_model']['covariance_type'] == 'spherical'
    assert spherical['used_rows'] == result['used_rows']
    review.check('The user can change covariance family and execute it while keeping the same bounded complete-row cohort')
    choose_features(page, ('x',))
    page.get_by_role('spinbutton', name='Mixture components', exact=True).fill('1')
    _, single = execute_analysis(page, client, '[data-mixture-receipt=true]')
    assert single['mixture_model']['components'] == 1
    assert single['mixture_model']['features'] == ['x']
    assert all(point['y'] == 0 for point in single['plot']['data'])
    expect(page.locator('[data-mixture-receipt=true]')).to_contain_text('One-feature')
    review.capture(page, '04-mixture-one-feature-one-component.png')
    review.check('One feature and one mixture component are valid, with an explicit standardized one-dimensional strip')
    select_value(page.get_by_label('Dashboard result type', exact=True), 'plot')
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as saved:
        page.get_by_role('button', name='Send to dashboard', exact=True).click()
    assert saved.value.ok
    review.check('Gaussian mixture plot snapshots are saved through the actual UI')
    # Original-unit covariance may overflow, while standardized fitting/plotting stays finite.
    extreme = review.upload(client, 'C04 finite extreme measurements.csv',
        b'x,y\n-1.7e308,-1e300\n1.7e308,1e300\n-1.6e308,-.9e300\n1.6e308,.9e300\n')
    open_mixture(page, url, 'C04 finite extreme measurements.csv')
    page.get_by_role('spinbutton', name='Mixture components', exact=True).fill('1')
    _, huge = execute_analysis(page, client, '[data-mixture-receipt=true]')
    assert huge['used_rows'] == 4
    assert all(math.isfinite(point[axis]) and abs(point[axis]) < 10 for point in huge['plot']['data'] for axis in ('x', 'y'))
    expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
    expect(page.locator('[data-mixture-receipt=true]')).to_contain_text('numeric range')
    review.capture(page, '05-mixture-extreme-finite-projection.png')
    review.check('Finite ±1.7e308 inputs fit and render through bounded standardized coordinates; unavailable original-unit summaries show arithmetic status')
    constant = review.upload(client, 'C04 constant one-component baseline.csv', b'x\n7\n7\n7\n7\n')
    open_mixture(page, url, 'C04 constant one-component baseline.csv', ('x',))
    page.get_by_role('spinbutton', name='Mixture components', exact=True).fill('1')
    _, baseline = execute_analysis(page, client, '[data-mixture-receipt=true]')
    assert baseline['mixture_model']['scaler']['constant_features'] == ['x']
    expect(page.locator('[data-mixture-receipt=true]')).to_contain_text('no observed separation')
    review.check('A constant one-component baseline is usable and explicitly states that no separation was observed')
    board = {'name': 'C04 mixture reporting receipt', 'widgets': [
        {'id': view, 'kind': 'analysis', 'datasetId': dataset, 'runId': identifier, 'view': view,
         'showTitle': False, 'placed': True,
         'layout': {'x': index * 650, 'y': 0, 'w': 620, 'h': 460, 'z': index + 1},
         'config': {'kind': 'scatter', 'title': 'Mixture ' + view, 'x': 'x', 'y': 'y'}}
        for index, view in enumerate(('summary', 'plot'))]}
    response = client.put('/api/dashboards/c04-mixture-review', json=board)
    response.raise_for_status()
    page.goto(url + '/?board=c04-mixture-review')
    page.get_by_label('Fit all widgets', exact=True).click()
    receipt = page.locator('.dashboard-widget [data-mixture-receipt=true]')
    expect(receipt).to_have_count(2, timeout=30000)
    for index in range(2):
        expect(receipt.nth(index)).to_contain_text('10,000')
        expect(receipt.nth(index)).to_contain_text('Standardized')
    review.capture(page, '06-mixture-saved-summary-and-plot.png')
    review.check('Saved mixture summary and plot widgets retain the same cohort, display space and convergence meaning')
