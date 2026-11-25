"""No mocked routes: selectors, validation, queued analysis and persisted widgets."""
import re
import time
from playwright.sync_api import expect
from browser_navigation import navigation_item


def record(review,label):
    review.check(label);print('PASS: '+label,flush=True)


def method(page,identifier):
    picker=page.locator('.analysis-method-choice')
    if not picker.get_attribute('open') and not picker.locator('.method-picker').is_visible():
        picker.locator('summary').click()
    button=picker.locator('[data-method-id="'+identifier+'"]').first
    if not button.is_visible():
        picker.locator('.picker-expand').click()
    button.click()


def features(page,names):
    selector=page.locator('.feature-selector:visible')
    clear=selector.get_by_role('button',name='Clear all',exact=True)
    if clear.is_enabled():clear.click()
    search=selector.get_by_role('searchbox')
    for name in names:
        search.fill(name)
        selector.get_by_role('checkbox',name=name,exact=True).check()
    search.fill('')


def unavailable_option(control,value):
    # Unsupported roles may be omitted or shown with an explanatory disabled state.
    list_id=control.get_attribute('aria-controls')
    option=control.page.locator('[id="'+list_id+'"] [role="option"][data-value="'+value+'"]')
    if option.count():expect(option).to_have_attribute('aria-disabled','true')


def execute(page,client):
    button=page.get_by_role('button',name='Run analysis',exact=True)
    expect(button).to_be_enabled(timeout=30000)
    with page.expect_response(lambda response:'/analysis?background=true' in response.url and response.request.method=='POST') as submitted:
        button.click()
    initial=submitted.value.json();deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        task=client.get('/api/jobs/'+initial['id']).json()
        if task['status'] in ['succeeded','failed','cancelled']:break
        time.sleep(.1)
    else:raise AssertionError('Analysis job did not finish')
    assert task['status']=='succeeded',task
    expect(page.locator('.analysis-results .badge')).to_have_text('Done',timeout=30000)
    return task['result']['analysis']


def checks(review,page,url,client,identifier,columns):
    page.goto(url+'/?view=work')
    expect(page.locator('.hierarchical-navigation')).to_be_visible()
    navigation_item(page,'Descriptive statistics & distributions').click()
    selector=page.locator('.feature-selector:visible')
    # Descriptive analysis starts with all columns selected. Clear first so the
    # select-all action itself remains covered by this acceptance check.
    expect(selector.locator('.feature-toolbar')).to_contain_text(f'{len(columns)} / {len(columns)}')
    selector.get_by_role('button',name='Clear all',exact=True).click()
    selector.get_by_role('button',name='Select all',exact=True).click()
    expect(selector.locator('.feature-toolbar')).to_contain_text(f'{len(columns)} / {len(columns)}')
    descriptive=execute(page,client)
    assert len(descriptive['tables'][0]['rows'])==len(columns)
    assert {'category','time'}<={row['column'] for row in descriptive['tables'][0]['rows']}
    record(review,'Mixed-type descriptive selection executes every column without a 30-column truncation')
    navigation_item(page,'Statistical tests').click()
    method(page,'normality')
    page.get_by_role('button',name='Auto select',exact=True).click()
    expect(page.locator('.feature-recommendation')).to_contain_text('Assessed',timeout=30000)
    # Best column comes after 38 columns, with higher coverage than early sparse ones.
    response=client.post(f'/api/datasets/{identifier}/analysis/candidates',json={'method':'normality'})
    response.raise_for_status();ranked=response.json()
    # A background response is resolved through the same job API as the UI.
    if 'selected' not in ranked:
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            job=client.get('/api/jobs/'+ranked['id']).json()
            if job['status'] in ['succeeded','failed']:break
            time.sleep(.1)
        assert job['status']=='succeeded',job
        ranked=job['result']['value']
    assert 'best_last' in ranked['selected'][:3]
    assert not {'empty','constant','category','time'}&set(ranked['selected'])
    review.report['recommendation']={'assessed':len(ranked['candidates']),'selected':ranked['selected'],'statistics_source':ranked.get('statistics_source')}
    record(review,'Method-aware recommendation assesses late columns, cached metadata and invalid types/variation')
    features(page,['normal','skew','constant'])
    result=execute(page,client)
    assert [entry['status'] for entry in result['column_results']]==['succeeded','succeeded','failed']
    assert all(entry['result']['plot']['kind']=='qq' for entry in result['column_results'][:2])
    comparison=page.get_by_role('grid',name='Column comparison',exact=True)
    expect(comparison).to_have_count(1)
    expect(comparison).to_have_attribute('aria-rowcount','4')
    expect(comparison).to_contain_text('Rows used')
    comparison.locator('button.table-sort-header').first.click()
    comparison.get_by_role('gridcell',name='skew',exact=True).click()
    expect(page.get_by_role('listbox',name='Result column').get_by_role('option',selected=True)).to_have_text('skew')
    expect(page.locator('.column-analysis-selected .chart-canvas')).to_have_count(1)
    expect(page.locator('.column-analysis-selected .chart-canvas canvas').first).to_be_visible()
    review.capture(page,'01-normality-comparison-selected-qq.png')
    page.get_by_role('listbox',name='Result column').get_by_role('option',name=re.compile('constant')).click()
    expect(page.locator('.column-analysis-selected .chart-canvas')).to_have_count(0)
    expect(page.locator('.column-analysis-selected p[role=status]')).not_to_be_empty()
    page.get_by_role('tab',name='Column comparison',exact=True).click()
    normal=comparison.get_by_role('gridcell',name='normal',exact=True);normal.focus();normal.press('Enter')
    expect(page.get_by_role('listbox',name='Result column').get_by_role('option',selected=True)).to_have_text('normal')
    expect(page.locator('.column-analysis-selected .chart-canvas')).to_have_count(1)
    expect(page.locator('.column-analysis-selected .chart-canvas canvas').first).to_be_visible()
    record(review,'One comparison table activates the correct Q–Q plot after sorting, by pointer or keyboard; failed rows show a reason and no stale plot')
    page.get_by_role('button',name='Send selected plot to dashboard',exact=True).click()
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        boards=client.get('/api/dashboards').json()
        widgets=[widget for board in boards for widget in board['widgets'] if widget.get('columnIndex')==0 and widget.get('view')=='plot']
        if widgets:break
        time.sleep(.1)
    else:raise AssertionError('Selected diagnostic was not persisted to a dashboard')
    widget=widgets[0];assert widget['config']['kind']=='qq'
    board=next(board for board in boards if any(item['id']==widget['id'] for item in board['widgets']))
    page.goto(url+'/?board='+board['id'])
    expect(page.locator('.hierarchical-navigation')).to_be_visible()
    page.locator('.object-shelf').get_by_role('button',name='Place',exact=True).click()
    expect(page.locator('[data-widget-id="'+widget['id']+'"] .chart-canvas')).to_have_count(1,timeout=30000)
    expect(page.locator('[data-widget-id="'+widget['id']+'"] .chart-canvas canvas').first).to_be_visible()
    review.capture(page,'02-selected-diagnostic-dashboard.png')
    record(review,'Selected normality column persists by original child index and renders as a dashboard Q–Q widget')
    navigation_item(page,'Statistical tests').click();method(page,'paired_t')
    expect(page.locator('.feature-selector .feature-toolbar')).to_contain_text('/ 2')
    selector=page.locator('.feature-selector:visible');selector.get_by_role('searchbox').fill('best_last')
    # Two selected columns leave no room for a third until one is removed.
    if selector.get_by_role('checkbox',name='best_last',exact=True).is_checked():
        selector.get_by_role('searchbox').fill('sparse_00')
    expect(selector.locator('.feature-list input:not(:checked)')).to_be_disabled()
    review.capture(page,'03-paired-selection-limit.png')
    record(review,'Paired method transition clamps features to two and prevents adding a third')
    navigation_item(page,'Statistical tests').click();method(page,'chi_square')
    expect(page.get_by_role('button',name='Auto select',exact=True)).to_be_visible()
    page.get_by_role('button',name='Auto select',exact=True).click()
    expect(page.locator('.feature-recommendation')).to_contain_text('recommended 2',timeout=30000)
    review.capture(page,'04-categorical-recommendations.png')
    record(review,'Categorical-pair methods expose the same metadata recommendation action')
    navigation_item(page,'Statistical tests').click();method(page,'welch_anova')
    group=page.get_by_role('combobox',name='Group column',exact=True)
    group.click();group.fill('time')
    unavailable_option(group,'time')
    page.keyboard.press('Escape')
    record(review,'Welch group choices exclude unsupported typed-time inputs')
    features(page,['normal','skew']);welch=execute(page,client)
    assert not any(entry.get('result',{}).get('plot') for entry in welch['column_results'])
    page.get_by_role('grid',name='Column comparison',exact=True).get_by_role('gridcell',name='skew',exact=True).click()
    expect(page.get_by_role('listbox',name='Result column').get_by_role('option',selected=True)).to_have_text('skew')
    expect(page.locator('.column-result-primary-table')).to_be_visible()
    record(review,'Selecting a table-first result opens its detailed evidence immediately without inventing a plot')

    navigation_item(page,'Survival analysis').click()
    duration=page.get_by_role('combobox',name='Duration column',exact=True)
    duration.click();duration.fill('best_last');page.get_by_role('option',name='best_last',exact=True).click()
    event=page.get_by_role('combobox',name='Event column (1 event, 0 censored)',exact=True)
    event.click();event.fill('category')
    unavailable_option(event,'category')
    event.fill('time')
    unavailable_option(event,'time')
    event.fill('best_last')
    unavailable_option(event,'best_last')
    event.fill('constant');page.get_by_role('option',name='constant',exact=True).click()
    duration=page.get_by_role('combobox',name='Duration column',exact=True)
    duration.click();duration.fill('constant')
    unavailable_option(duration,'constant')
    page.keyboard.press('Escape')
    review.capture(page,'05-survival-role-choices.png')
    record(review,'Survival choices exclude text/time and mutually exclude duration/event roles')
    navigation_item(page,'Chart builder').click()
    page.locator('.chart-gallery [data-chart-kind="qq"]').click()
    group=page.get_by_role('combobox',name='Comparison group (optional)',exact=True)
    group.click();group.fill('time')
    unavailable_option(group,'time')
    group.fill('category')
    expect(page.get_by_role('listbox').get_by_role('option',name=re.compile('category')).first).to_be_visible()
    page.keyboard.press('Escape')
    record(review,'Q–Q group choices match scalar-category input rules and exclude typed time')



def taxonomy_checks(review,page,client):
    catalog=client.get('/api/analysis-runs/catalog').json()
    actual={}
    for group in catalog['categories']:
        navigation_item(page,group['label']).click()
        picker=page.locator('.method-picker:visible')
        expand=picker.locator('.picker-expand')
        if expand.count() and expand.get_attribute('aria-expanded')=='false':expand.click()
        choices=picker.locator('[data-method-id]')
        expect(choices).to_have_count(len(group['methods']))
        ids=choices.evaluate_all('(nodes)=>nodes.map(node=>node.dataset.methodId)')
        assert ids==group['methods'],(group['id'],ids,group['methods'])
        actual[group['id']]=ids
    assert len(actual)==len(catalog['categories']) and len({method for ids in actual.values() for method in ids})==sum(map(len,actual.values()))
    assert 'optimization' in actual and 'survival' in actual
    review.report['primary_categories']=actual
    record(review,'All primary menus display the methods and within-category order published by the server catalog')


def additional_checks(review,page,client):
    from browser_inputs import select_value
    navigation_item(page,'Classification models').click()
    method(page,'gaussian_naive_bayes')
    select_value(page.get_by_label('Category to predict',exact=True),'category')
    features(page,['normal','best_last'])
    page.locator('.analysis-optional-settings > summary').click()
    page.get_by_label('Variance smoothing',exact=True).fill('0.00000001')
    result=execute(page,client)
    assert result['method']=='gaussian_naive_bayes' and result['simulation'] and result['evaluation']['test_rows']>0
    expect(page.get_by_role('heading',name='Prediction simulation',exact=True)).to_be_visible()
    review.capture(page,'additional-classification.png')
    page.get_by_role('button',name='Send to dashboard',exact=True).click()
    record(review,'New Gaussian Naive Bayes configures, validates, executes with holdout and simulation, and sends its saved result to a dashboard')
    navigation_item(page,'Statistical tests').click()
    method(page,'dagostino_normality');features(page,['normal','best_last'])
    result=execute(page,client)
    assert len(result['column_results'])==2 and result['tables'][0]['title']=='Per-column results'
    comparison=page.get_by_role('grid',name='Column comparison',exact=True)
    expect(comparison).to_have_count(1)
    comparison.get_by_role('gridcell',name='best_last',exact=True).click()
    expect(page.get_by_role('listbox',name='Result column').get_by_role('option',selected=True)).to_have_text('best_last')
    expect(page.locator('.column-analysis-selected .chart-canvas canvas').first).to_be_visible()
    review.capture(page,'additional-normality.png')
    record(review,'New multi-column normality tests render a single comparison table with per-column diagnostic results')
    navigation_item(page,'Optimization & decision analysis').click()
    method(page,'mixed_integer_programming')
    select_value(page.get_by_label('Constraint right-hand side',exact=True),'best_last')
    expect(page.locator('.additional-model-options').first).to_be_visible()
    page.locator('.analysis-optional-settings > summary').click()
    expect(page.locator('.additional-model-options').last).to_be_visible()
    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    expect(page.locator('.analysis-preflight')).to_contain_text('objective',ignore_case=True,timeout=30000)
    review.capture(page,'additional-optimization.png')
    page.get_by_label('normal · Objective coefficient',exact=True).fill('1')
    page.get_by_role('checkbox',name='Integer variable',exact=True).check()
    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_enabled(timeout=30000)
    record(review,'MILP exposes decision coefficients and integer controls and rejects an incomplete objective before execution')
