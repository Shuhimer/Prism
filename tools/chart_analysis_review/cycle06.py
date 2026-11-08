"""Full-period ranks and full-cohort unequal-variance inference, actual UI/API."""
import math
import re

from playwright.sync_api import expect, sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium, execute_analysis
from .cycle05_ks import features


def ranking_data():
    return b'period,entity,score\n1,A,10\n1,B,10\n1,C,5\n2,A,4\n2,B,8\n2,C,6\n3,A,9\n3,B,\n3,C,7\n'


def ranking_config(order='high'):
    return {'kind':'bump','title':'Rank over full periods','x':'period','group':'entity',
            'y':'score','aggregation':'mean','rank_order':order}


def chart_checks(review,page,url,client):
    name='C06 full-cohort period ranking.csv'
    dataset=review.upload(client,name,ranking_data())
    response=client.post(f'/api/datasets/{dataset}/chart',json=ranking_config())
    response.raise_for_status(); result=response.json()
    assert result['bump']['display_policy']=='all_bounded_periods'
    first=[row['rank'] for row in result['data'] if row['original_x']==1]
    assert first==[1,1,3],first
    assert next(row for row in result['data'] if row['original_x']==3 and row['entity_value']=='B')['rank'] is None
    page.goto(url+'/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('bump')
    choice=page.locator('.chart-gallery-grid button');expect(choice).to_have_count(1);choice.click()
    for label,value in [('Period column','period'),('Entity column','entity'),('Ranked measure','score')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','10')
    review.capture(page,'01-bump-competition-ties-and-gaps.png')
    review.check('Bump shows every period/entity, native competition ranks 1,1,3 and a missing rank gap; all nine source cells remain accessible')
    select_value(page.get_by_role('combobox',name='Rank order',exact=True),'low')
    low=client.post(f'/api/datasets/{dataset}/chart',json=ranking_config('low')).json()
    assert [row['rank'] for row in low['data'] if row['original_x']==1]==[2,2,1]
    page.wait_for_load_state('networkidle')
    expect(page.get_by_role('button',name='Export chart image',exact=True)).to_be_enabled(timeout=30000)
    review.exports(page)
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='Send to dashboard',exact=True).click()
    assert saved.value.ok
    review.check('Rank order can be changed without hiding participants; actual PNG/SVG export and UI dashboard save succeed')
    board={'name':'C06 native period/entity interaction','widgets':[
        {'id':'ranks','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
         'layout':{'x':0,'y':0,'w':650,'h':440,'z':1},'config':ranking_config()},
        {'id':'counts','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
         'layout':{'x':670,'y':0,'w':620,'h':440,'z':2},
         'config':{'kind':'bar','title':'Linked source rows','x':'entity','y':'score','aggregation':'count'}}]}
    client.put('/api/dashboards/c06-rank-review',json=board).raise_for_status()
    page.goto(url+'/?board=c06-rank-review');page.get_by_label('The whole widget.',exact=True).click()
    widget=page.locator('[data-widget-id="ranks"]');expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector=widget.locator('.widget-selector select');expect(selector.locator('option')).to_have_count(10)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==2) as filtered:
        selector.select_option('0')
    conditions=filtered.value.request.post_data_json['cross_filters']
    assert {item['column'] for item in conditions}=={'period','entity'}
    assert filtered.value.json()['source_rows']==1
    review.capture(page,'02-bump-native-period-entity-filter.png')
    review.check('A rank point filters other widgets by original period AND entity, with no derived rank condition')
    too_many=review.upload(client,'C06 explicit entity cap.csv',('period,entity,score\n'+'\n'.join(f'1,e{i},{i}' for i in range(21))).encode())
    failure=client.post(f'/api/datasets/{too_many}/chart',json=ranking_config())
    assert failure.status_code==422 and '20 entities' in failure.text
    review.check('An explicit 21-entity cohort explains filter recovery instead of silently selecting a top-k subset')


def welch_data():
    rows=['g,value,zero,short']
    for group,values in [('A',[1,2,3,4]),('B',[1,4,7,10,13]),('C',[3,4,4,5,5,6])]:
        for index,value in enumerate(values):
            short=value if group!='A' or index==0 else ''
            rows.append(f'{group},{value},{1 if group=="A" else value},{short}')
    return ('\n'.join(rows)+'\n').encode()


def open_welch(page,url):
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text='C06 full Welch group evidence.csv').click()
    navigation_item(page,'Statistical tests').click()
    page.locator('.picker-search input').fill('Welch ANOVA')
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    select_value(page.get_by_role('combobox',name='Group column',exact=True),'g')


def analysis_checks(review,page,url,client):
    dataset=review.upload(client,'C06 full Welch group evidence.csv',welch_data())
    open_welch(page,url)
    page.locator('.picker-search input').fill('Welch t-test')
    prior=page.locator('.picker-options button');expect(prior).to_have_count(1);prior.click()
    select_value(page.get_by_role('combobox',name='Processing scope',exact=True),'sample')
    page.locator('.picker-search input').fill('Welch ANOVA')
    page.locator('.picker-options button').click()
    expect(page.get_by_role('combobox',name='Processing scope',exact=True)).to_have_value('auto')
    review.check('Switching from explicit sampled Welch t-test to full-cohort Welch ANOVA visibly resets processing scope to auto instead of leaving a blank unsupported selection')
    features(page,('value',))
    expect(page.locator('[data-welch-preflight=true]')).to_be_visible(timeout=30000)
    run,result=execute_analysis(page,client,'[data-welch-receipt=true]')
    receipt=result['welch_test'];assert receipt['test_status']=='computed'
    assert math.isclose(receipt['statistic'],3.961113648764343,rel_tol=1e-11)
    assert math.isclose(receipt['p_value'],.0767642732851859,rel_tol=1e-11)
    assert [group['n'] for group in receipt['groups']]==[4,5,6]
    assert result['used_rows']==15 and result['plot'] is None
    review.capture(page,'03-welch-full-group-inference.png')
    review.check('Full-cohort Welch ANOVA matches an independent three-group reference, retains all group Ns and uses table-first output without inventing a plot')
    features(page,('value','zero','short'))
    _,batch=execute_analysis(page,client)
    assert len(batch['column_results'])==3
    statuses={entry['column']:entry['result']['welch_test']['test_status'] for entry in batch['column_results']}
    assert statuses=={'value':'computed','zero':'unavailable_zero_variance','short':'unavailable_group_size'},statuses
    expect(page.locator('.column-analysis-results').get_by_role('grid').first).to_have_attribute('aria-rowcount','4')
    assert batch['multiple_testing']['family_size']==3
    review.capture(page,'04-welch-mixed-family-descriptives.png')
    review.check('A mixed three-feature family preserves the valid test and both unavailable descriptive results, with the original Holm family and explicit statuses')
    features(page,('zero','short'))
    _,empty=execute_analysis(page,client)
    assert empty['multiple_testing']['family_size']==2 and empty['multiple_testing']['available_p_values']==0
    assert all(entry['result']['welch_test']['p_value'] is None for entry in empty['column_results'])
    review.capture(page,'05-welch-all-unavailable-family.png')
    review.check('All-unavailable features still run to useful group descriptives, retain family size two and display no fabricated p-value')
    board={'name':'C06 saved Welch inference','widgets':[
        {'id':view,'kind':'analysis','datasetId':dataset,'runId':run,'view':view,'placed':True,'showTitle':False,
         'layout':{'x':i*650,'y':0,'w':620,'h':400,'z':i+1},'config':{'kind':'bar','title':'Welch '+view,'x':'g','y':'value'}}
        for i,view in enumerate(('summary','table'))]}
    client.put('/api/dashboards/c06-welch-review',json=board).raise_for_status()
    page.goto(url+'/?board=c06-welch-review');page.get_by_role('button',name='View report',exact=True).click()
    expect(page.locator('.dashboard-widget [data-welch-receipt=true]')).to_have_count(2,timeout=30000)
    review.capture(page,'06-welch-saved-summary-table-report.png')
    review.check('Saved report summary and selected table preserve Welch availability and full-cohort inference without refitting or adding an unsupported plot')


def run(review):
    with review.server() as url,review.client(url) as client:
        review.profile(client)
        with sync_playwright() as playwright:
            browser,page=chromium(playwright,review)
            try:
                if review.part in ('full','charts'):chart_checks(review,page,url,client)
                if review.part in ('full','analysis'):analysis_checks(review,page,url,client)
            finally:browser.close()
