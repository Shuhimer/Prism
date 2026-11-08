"""One-sided grouped KS, batch Holm/status presentation and tiny-sample fallback."""
import math

from playwright.sync_api import expect

from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import execute_analysis


def features(page, names):
    selector = page.locator('.feature-selector')
    clear = selector.get_by_role('button', name='Clear all', exact=True)
    if clear.is_enabled():
        clear.click()
    for name in names:
        selector.get_by_role('checkbox', name=name, exact=True).check()


def open_ks(page, url, name, columns):
    page.goto(url+'/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page, 'Statistical tests').click()
    page.locator('.picker-search input').fill('kolmogorov')
    choice = page.locator('.picker-options button')
    expect(choice).to_have_count(1)
    choice.focus(); page.keyboard.press('Enter')
    features(page, columns)
    select_value(page.get_by_role('combobox', name='Group column', exact=True), 'g')
    expect(page.locator('[data-ks-group-order=true]')).to_be_visible(timeout=30000)


def analysis_checks(review, page, url, client):
    rows = ['g,x,y,bad']
    for i in range(400):
        group = 'A' if i < 200 else 'B'
        x = '' if i % 40 == 0 else f'{math.sin(i*.2)+(0 if group=="A" else .5):.8f}'
        rows.append(f'{group},{x},{math.cos(i*.13)+(0 if group=="A" else .7):.8f},{"" if group=="A" else i}')
    dataset = review.upload(client, 'C05 grouped distribution comparison.csv', ('\n'.join(rows)+'\n').encode())
    open_ks(page, url, 'C05 grouped distribution comparison.csv', ('x',))
    select_value(page.get_by_role('combobox', name='KS alternative (CDF direction)', exact=True), 'greater')
    expect(page.locator('[data-ks-group-order=true]')).to_contain_text('A')
    expect(page.locator('[data-ks-group-order=true]')).to_contain_text('B')
    _, result = execute_analysis(page, client, '[data-ks-receipt=true]')
    receipt = result['ks_test']
    assert result['used_rows'] == 390
    assert receipt['alternative'] == 'greater' and receipt['statistic'] > 0
    assert [group['label'] for group in receipt['group_counts']] == ['A', 'B']
    assert all(group['source_rows'] == 200 and group['eligible_rows'] == 195
               and group['selected_rows'] == 195 for group in receipt['group_counts'])
    expect(page.locator('[data-ks-receipt=true]')).to_contain_text('F(first) > F(second)')
    expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
    review.capture(page, '03-ks-one-sided-ordered-groups.png')
    review.check('One-sided KS shows first/second group identity before Run and uses the same 195+195 eligible observations for D, p and ECDF')
    features(page, ('x', 'y', 'bad'))
    _, batch = execute_analysis(page, client)
    assert len(batch['column_results']) == 3
    assert [entry['status'] for entry in batch['column_results']].count('succeeded') == 2
    assert [entry['status'] for entry in batch['column_results']].count('failed') == 1
    comparison = page.locator('.column-analysis-results')
    expect(comparison.get_by_role('grid').first).to_have_attribute('aria-rowcount', '4')
    expect(comparison).to_contain_text('P-value status')
    expect(comparison).to_contain_text('Applied calculation')
    expect(comparison).to_contain_text('bad')
    for entry in batch['column_results']:
        if entry['status'] == 'succeeded':
            child = entry['result']
            raw = next(metric['value'] for metric in child['metrics'] if metric['label'] == 'p-value')
            adjusted = next(metric['value'] for metric in child['metrics'] if 'Holm' in metric['label'])
            assert adjusted >= raw
    review.capture(page, '04-ks-combined-holm-status-table.png')
    review.check('Three requested features produce one combined raw/Holm/status/method/cohort table; the unsupported child remains in the family and successful children remain usable')
    with page.expect_response(lambda r: '/api/dashboards/' in r.url and r.request.method == 'PUT') as saved:
        page.get_by_role('button', name='Send selected plot to dashboard', exact=True).click()
    assert saved.value.ok
    review.check('The selected successful KS child plot is saved through the UI without inventing a result for the failed feature')
    tiny = review.upload(client, 'C05 tiny exact fallback.csv', b'g,x\nA,0\nB,1\n')
    open_ks(page, url, 'C05 tiny exact fallback.csv', ('x',))
    select_value(page.get_by_role('combobox', name='KS alternative (CDF direction)', exact=True), 'two-sided')
    select_value(page.get_by_role('combobox', name='KS p-value calculation', exact=True), 'asymp')
    expect(page.locator('.analysis-preflight')).to_contain_text('exact', timeout=30000)
    identifier, tiny_result = execute_analysis(page, client, '[data-ks-receipt=true]')
    tiny_receipt = tiny_result['ks_test']
    assert tiny_result['used_rows'] == 2 and tiny_receipt['p_value'] == 1
    assert tiny_receipt['requested_p_method'] == 'asymp' and tiny_receipt['actual_p_method'] == 'exact'
    assert tiny_receipt['fallback_reason']
    expect(page.locator('[data-ks-receipt=true]')).to_contain_text('Exact calculation')
    review.capture(page, '05-ks-tiny-announced-exact-fallback.png')
    review.check('An explicit asymptotic request for one observation per group announces and records the exact fallback rather than returning NaN or a fake zero')
    board = {'name': 'C05 saved KS method and group scope', 'widgets': [
        {'id': view, 'kind': 'analysis', 'datasetId': tiny, 'runId': identifier, 'view': view,
         'showTitle': False, 'placed': True, 'layout': {'x': i*650, 'y': 0, 'w': 620, 'h': 490, 'z': i+1},
         'config': {'kind': 'ecdf', 'title': 'KS '+view, 'x': '', 'y': 'x'}}
        for i, view in enumerate(('summary', 'plot'))]}
    client.put('/api/dashboards/c05-ks-review', json=board).raise_for_status()
    page.goto(url+'/?board=c05-ks-review')
    page.get_by_label('The whole widget.', exact=True).click()
    displayed = page.locator('.dashboard-widget [data-ks-receipt=true]')
    expect(displayed).to_have_count(2, timeout=30000)
    for i in range(2):
        expect(displayed.nth(i)).to_contain_text('Exact calculation')
        expect(displayed.nth(i)).to_contain_text('A')
        expect(displayed.nth(i)).to_contain_text('B')
    review.capture(page, '06-ks-saved-method-and-group-receipts.png')
    review.check('Saved summary and plot snapshots retain requested/applied p calculation and the ordered group counts')
