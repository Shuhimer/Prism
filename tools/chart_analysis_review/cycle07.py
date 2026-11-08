"""Regular calendar/window ACF diagnostics and classical seasonal decomposition."""
from datetime import date
import math
import numpy as np
from playwright.sync_api import expect,sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium,execute_analysis
from .cycle05_ks import features

SUPPORTED_PARTS = ('full', 'charts', 'analysis', 'preflight')


def series_content():
    rows=['time,value,positive']
    for i in range(48):
        time=date(2022+i//12,1+i%12,1)
        value=10+i*.2+[-3,-1,1,3][i%4]
        rows.append(f'{time},{value:.8f},{value:.8f}')
    return ('\n'.join(rows)+'\n').encode()


def open_dataset(page,url,name):
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()


def chart_config(**updates):
    return {'kind':'acf','title':'Monthly dependence diagnostic','x':'time','y':'value',
            'acf_lags':6,'series_scope':'auto','series_window_rows':100000,'series_grid':'auto',**updates}


def chart_checks(review,page,url,client,dataset):
    result=client.post(f'/api/datasets/{dataset}/chart',json=chart_config());result.raise_for_status();body=result.json()
    values=np.array([10+i*.2+[-3,-1,1,3][i%4] for i in range(48)]);centered=values-values.mean()
    reference=np.array([np.dot(centered[:len(values)-lag],centered[lag:])/np.dot(centered,centered) for lag in range(7)])
    assert np.allclose([row['value'] for row in body['data']],reference,rtol=1e-10,atol=1e-12)
    assert body['selections']==[] and body['acf']['effective_lags']==6
    open_dataset(page,url,'C07 monthly regular series.csv');navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('autocorrelation')
    choice=page.locator('.chart-gallery-grid button');expect(choice).to_have_count(1);choice.click()
    select_value(page.get_by_role('combobox',name='Order column',exact=True),'time')
    select_value(page.get_by_role('combobox',name='Measured column (numeric)',exact=True),'value')
    page.get_by_role('spinbutton',name='Maximum lag',exact=True).fill('6')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','8')
    review.capture(page,'01-acf-calendar-native-lag-diagnostic.png')
    review.check('A 48-month calendar series yields seven ACF lag points matching a direct biased-covariance reference; lag zero is one and no source selectors are fabricated')
    select_value(page.get_by_role('combobox',name='Series scope',exact=True),'latest')
    page.get_by_role('spinbutton',name='Series window rows',exact=True).fill('32')
    page.wait_for_load_state('networkidle')
    selected=client.post(f'/api/datasets/{dataset}/chart',json=chart_config(series_scope='latest',series_window_rows=32)).json()
    assert selected['acf']['cohort']['selected_rows']==32 and selected['acf']['cohort']['older_rows']==16
    expect(details.locator('summary')).to_be_visible(timeout=30000)
    if not details.evaluate('(node)=>node.open'):details.locator('summary').click()
    expect(details).to_contain_text('32')
    review.exports(page)
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='Send to dashboard',exact=True).click()
    assert saved.value.ok
    review.check('Explicit latest32 preserves a contiguous ordered window and discloses sixteen earlier observations; actual PNG/SVG and UI dashboard save succeed')
    board={'name':'C07 lag diagnostics are not timestamp filters','widgets':[{
        'id':'acf','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,
        'layout':{'x':0,'y':0,'w':650,'h':400,'z':1},'config':chart_config()}]}
    client.put('/api/dashboards/c07-acf-review',json=board).raise_for_status()
    page.goto(url+'/?board=c07-acf-review');page.get_by_role('button',name='View report',exact=True).click()
    widget=page.locator('[data-widget-id="acf"]');expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    expect(widget.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
    expect(widget.locator('.widget-selector')).to_have_count(0)
    review.capture(page,'02-acf-quiet-report-no-false-time-filter.png')
    review.check('A saved ACF report renders the lag diagnostic without treating its derived lag axis as an original timestamp range or item filter')
    gap=review.upload(client,'C07 missing month.csv',b'time,value\n2024-01-01,1\n2024-02-01,2\n2024-04-01,3\n2024-05-01,4\n')
    invalid=client.post(f'/api/datasets/{gap}/chart',json=chart_config())
    assert invalid.status_code==422 and ('regular' in invalid.text.lower() or 'gap' in invalid.text.lower())
    review.check('A missing calendar period explains regular-grid preparation instead of silently interpolating or compressing the observations')


def open_seasonal(page,url):
    open_dataset(page,url,'C07 monthly regular series.csv');navigation_item(page,'Time series & change detection').click()
    page.locator('.picker-search input').fill('Classical seasonal decomposition')
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    features(page,('value',))
    select_value(page.get_by_role('combobox',name='Order column',exact=True),'time')
    page.get_by_role('spinbutton',name='Observations per cycle',exact=True).fill('4')


def analysis_checks(review,page,url,client,dataset):
    open_seasonal(page,url)
    expect(page.locator('[data-series-preflight=true]')).to_be_visible(timeout=30000)
    run,result=execute_analysis(page,client,'[data-seasonal-receipt=true]')
    assert result['used_rows']==48
    assert result['decomposition']['period']==4 and result['decomposition']['edge_null_rows']==4
    phases=next(table['rows'] for table in result['tables'] if table['title']=='Seasonal phase profile')
    assert np.allclose([row['seasonal'] for row in phases],[-3,-1,1,3],atol=1e-11)
    review.capture(page,'03-classical-additive-calendar-decomposition.png')
    review.check('Classical additive decomposition executes with an explicit four-observation cycle on the same regular monthly cohort, with component/edge assumptions visible')
    select_value(page.get_by_role('combobox',name='Decomposition model',exact=True),'multiplicative')
    select_value(page.get_by_role('combobox',name='Displayed component',exact=True),'seasonal')
    _,multiplicative=execute_analysis(page,client,'[data-seasonal-receipt=true]')
    assert multiplicative['used_rows']==48
    expect(page.locator('[data-seasonal-receipt=true]')).to_contain_text('ratio')
    review.capture(page,'04-multiplicative-seasonal-ratio-component.png')
    review.check('Multiplicative seasonal output uses a single dimensionless-ratio plot rather than overlaying it on original-unit observations/trend')
    select_value(page.get_by_role('combobox',name='Displayed component',exact=True),'residual')
    _,residual=execute_analysis(page,client,'[data-seasonal-receipt=true]')
    assert residual['decomposition']['component_view']=='residual' and residual['plot']['units']=='dimensionless'
    assert {row['group'] for row in residual['plot']['data']}=={'Residual'}
    review.check('Residual view preserves the same multiplicative cohort and displays only dimensionless residuals, with trend edge nulls retained')
    insufficient_cycles(review,page)
    board={'name':'C07 saved classical component artifacts','widgets':[
        {'id':view,'kind':'analysis','datasetId':dataset,'runId':run,'view':view,'placed':True,'showTitle':False,
         'layout':{'x':i*650,'y':0,'w':620,'h':430,'z':i+1},'config':{'kind':'line','title':'Classical '+view,'x':'time','y':'value'}}
        for i,view in enumerate(('summary','plot'))]}
    client.put('/api/dashboards/c07-seasonal-review',json=board).raise_for_status()
    page.goto(url+'/?board=c07-seasonal-review');page.get_by_role('button',name='View report',exact=True).click()
    expect(page.locator('[data-seasonal-receipt=true]')).to_have_count(2,timeout=30000)
    expect(page.locator('.dashboard-widget canvas').first).to_be_visible(timeout=30000)
    review.capture(page,'06-classical-saved-component-report.png')
    review.check('Saved summary and the chosen original-unit component plot retain decomposition window, period and retrospective assumptions without refitting')


def insufficient_cycles(review,page):
    period=page.get_by_role('spinbutton',name='Observations per cycle',exact=True)
    with page.expect_response(lambda response:response.url.endswith('/analysis/validate')
            and response.request.method=='POST'
            and response.request.post_data_json.get('hyperparameters',{}).get('seasonal_period')==30) as validated:
        period.fill('30')
    assert validated.value.ok
    payload=validated.value.json()
    assert payload['valid'] is False and any('two cycles' in error and '60' in error and '48' in error for error in payload['errors']),payload
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs')
    error=page.locator('.analysis-preflight .error-banner')
    expect(error).to_contain_text('two cycles')
    expect(error).to_contain_text('60')
    expect(error).to_contain_text('48')
    expect(period).to_have_value('30')
    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    review.report['settled_cycle_preflight']=payload
    review.capture(page,'05-seasonal-insufficient-cycles-preflight.png')
    review.check('After the actual validation response settles, period30 remains unchanged and its explicit two-cycle/60-required/48-selected explanation disables Run')


def run(review):
    with review.server() as url,review.client(url) as client:
        review.profile(client);dataset=review.upload(client,'C07 monthly regular series.csv',series_content())
        with sync_playwright() as playwright:
            browser,page=chromium(playwright,review)
            try:
                if review.part in ('full','charts'):chart_checks(review,page,url,client,dataset)
                if review.part in ('full','analysis'):analysis_checks(review,page,url,client,dataset)
                if review.part=='preflight':
                    open_seasonal(page,url)
                    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_enabled(timeout=30000)
                    insufficient_cycles(review,page)
            finally:browser.close()
