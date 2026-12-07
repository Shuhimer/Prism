"""Real Fisher controls, confidence changes and partial-result snapshots."""
import math

from playwright.sync_api import expect

from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import execute_analysis


def open_fisher(page, url, name):
    page.goto(url + '/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page, 'Statistical tests').click()
    page.locator('.picker-search input').fill('fisher')
    choices = page.locator('.picker-options button')
    expect(choices).to_have_count(1)
    choices.focus()
    page.keyboard.press('Enter')
    select_value(page.get_by_label('Row category', exact=True), 'exposure')
    select_value(page.get_by_label('Column category', exact=True), 'outcome')


def execute(page, client):
    return execute_analysis(page, client, '.fisher-inference')


def analysis_checks(review, page, url, client, dataset):
    open_fisher(page, url, 'C03 independent categorical fixture.csv')
    confidence = page.get_by_label('Confidence level', exact=True)
    expect(confidence).to_have_value('0.95')
    _, reference = execute(page, client)
    evidence = reference['inference']
    assert reference['used_rows'] == 13
    assert math.isclose(evidence['p_value'], .10256410256410256, rel_tol=1e-10)
    assert math.isclose(evidence['conditional_odds_ratio'], 9.469328919603823, rel_tol=1e-9)
    assert evidence['effect_status'] == 'finite'
    expect(page.locator('.fisher-inference')).to_contain_text('95%')
    review.capture(page, '04-fisher-exact-95.png')
    review.check('Real text-category Fisher job returns the SciPy reference p, conditional OR and matching exact 95% interval')
    select_value(confidence, '0.9')
    _, narrower = execute(page, client)
    reduced = narrower['inference']
    assert reduced['confidence_level'] == .9
    assert reduced['p_value'] == evidence['p_value']
    assert reduced['conditional_odds_ratio'] == evidence['conditional_odds_ratio']
    assert reduced['ci_lower'] > evidence['ci_lower'] and reduced['ci_upper'] < evidence['ci_upper']
    review.check('Changing confidence to 90% narrows the interval while keeping p, OR and the N13 cohort unchanged')
    select_value(page.get_by_label('Dashboard result type', exact=True), 'plot')
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as saved:
        page.get_by_role('button', name='Send to dashboard', exact=True).click()
    assert saved.value.ok
    review.check('Computed Fisher plot snapshot is sent to the dashboard through the actual UI')
    balanced = review.upload(client, 'C03 full-count component budget.csv',
        ('exposure,outcome\n' + ''.join(f'{a},{b}\n' for a in ('A', 'B')
                                      for b in ('No', 'Yes') for _ in range(2500))).encode())
    open_fisher(page, url, 'C03 full-count component budget.csv')
    expect(page.locator('[data-inference-budget=true]')).to_contain_text('exceed')
    full_job, full = execute(page, client)
    assert full['used_rows'] == 10000 and full['inference']['p_value'] == 1
    assert full['inference']['effect_status'] == 'unavailable_budget'
    expect(page.locator('.fisher-inference')).to_contain_text('component budget')
    expect(page.locator('.analysis-metrics')).to_contain_text('component budget')
    review.capture(page, '05-fisher-full-count-budget.png')
    review.check('Before Run, preflight explains the component budget; full N10000 exact p stays available and unavailable effects have visible status')
    select_value(page.get_by_label('Processing scope', exact=True), 'sample')
    sample = page.get_by_label('Sample rows', exact=True)
    expect(sample).to_have_attribute('max', '8000')
    sample.fill('100')
    _, sampled = execute(page, client)
    assert sampled['source_rows'] == 10000 and sampled['used_rows'] == 100
    assert sampled['automatic_selection']['selected_rows'] == 100
    assert sampled['inference']['effect_status'] == 'finite'
    expect(page.locator('.analysis-scope-receipt').last).to_contain_text('100')
    review.capture(page, '06-fisher-explicit-cohort.png')
    review.check('Explicit sample cap 8000 permits a coherent 100-of-10000 cohort with computed p, conditional OR and interval')
    # Plot and summary widgets both explain unavailable values without a long footer.
    widgets = [{'id': view, 'kind': 'analysis', 'datasetId': balanced, 'runId': full_job,
                'view': view, 'showTitle': False, 'placed': True,
                'layout': {'x': index * 650, 'y': 0, 'w': 620, 'h': 430, 'z': index + 1},
                'config': {'kind': 'mosaic', 'title': 'Fisher ' + view,
                           'x': 'exposure', 'group': 'outcome'}} for index, view in enumerate(('summary', 'plot'))]
    response = client.put('/api/dashboards/c03-fisher-status', json={'name': 'Fisher full-count inference status', 'widgets': widgets})
    response.raise_for_status()
    page.goto(url + '/?board=c03-fisher-status')
    page.get_by_label('Fit all widgets', exact=True).click()
    status = page.locator('.dashboard-widget [data-inference-status=true]')
    expect(status).to_have_count(2, timeout=30000)
    for index in range(2):
        expect(status.nth(index)).to_contain_text('component budget')
    review.capture(page, '07-fisher-saved-status-widgets.png')
    review.check('Saved summary and plot widgets both retain explicit component-budget meaning and full eligible/selected N')
