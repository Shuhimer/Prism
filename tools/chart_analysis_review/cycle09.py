"""Visible directed loops, IID mean intervals and pure task viewport zoom."""
import json
import re
from playwright.sync_api import expect,sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium,execute_analysis
from .cycle05_ks import features

SUPPORTED_PARTS=('full','charts','analysis','viewport')


def network_config(**updates):
    return {'kind':'network','title':'Cycles and native relationships','x':'source','group':'target',**updates}


def chart_checks(review,page,url,client):
    name='C09 directed cyclic relationships.csv'
    dataset=review.upload(client,name,b'source,target,weight\nA,B,10\nB,C,3\nC,A,4\nB,A,1\nA,A,5\nA,B,0\nC,C,0\n')
    counted=client.post(f'/api/datasets/{dataset}/chart',json=network_config());counted.raise_for_status()
    assert counted.json()['network']['aggregation']=='count'
    weighted=client.post(f'/api/datasets/{dataset}/chart',json=network_config(y='weight'));weighted.raise_for_status();graph=weighted.json()
    assert graph['network']['node_count']==3 and graph['network']['edge_count']==6
    assert sum(edge['self_loop'] for edge in graph['data'])==2
    assert sum(edge['reciprocal'] for edge in graph['data'])==2
    assert any(edge['value']==0 for edge in graph['data'])
    edge_index=next(i for i,edge in enumerate(graph['data']) if json.loads(edge['source'])[1]=='A' and json.loads(edge['target'])[1]=='B')
    assert graph['data'][edge_index]['value']==10 and graph['data'][edge_index]['count']==2
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click();navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('network')
    choice=page.locator('.chart-gallery-grid button');expect(choice).to_have_count(1);choice.click()
    for label,value in [('Source node','source'),('Target node','target'),('Edge weight (optional)','weight')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','7')
    review.capture(page,'01-network-visible-loops-reciprocal-zero-edge.png')
    review.check('A full directed cycle retains both self-loops, distinguishable reciprocal edges and a zero-weight relationship; count default and weighted sums agree with native source occurrences')
    page.wait_for_load_state('networkidle');review.exports(page)
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='Send to dashboard',exact=True).click()
    assert saved.value.ok
    board={'name':'C09 directed edge interaction','widgets':[
        {'id':'network','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,
         'layout':{'x':0,'y':0,'w':650,'h':450,'z':1},'config':network_config(y='weight')},
        {'id':'rows','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
         'layout':{'x':670,'y':0,'w':620,'h':450,'z':2},
         'config':{'kind':'bar','title':'Matching native edges','x':'source','y':'weight','aggregation':'count'}}]}
    client.put('/api/dashboards/c09-network-review',json=board).raise_for_status()
    page.goto(url+'/?board=c09-network-review');page.get_by_label('The whole widget.',exact=True).click()
    widget=page.locator('[data-widget-id="network"]');expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector=widget.locator('.widget-selector select');expect(selector.locator('option')).to_have_count(7)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==2) as filtered:
        selector.select_option(str(edge_index))
    conditions=filtered.value.request.post_data_json['cross_filters']
    assert {item['column'] for item in conditions}=={'source','target'} and all(item['operator']=='in' for item in conditions)
    assert filtered.value.json()['source_rows']==2
    expect(widget.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
    review.capture(page,'02-network-native-edge-and-linked-count.png')
    review.check('Actual PNG/SVG and dashboard save work; selecting A→B applies source AND target and retains both original rows, with no false incident-node or coordinate brush')


def open_bootstrap(page,url,name,columns):
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page,'Descriptive statistics & distributions').click()
    page.locator('.picker-search input').fill('Bootstrap mean confidence interval')
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    features(page,columns)
    page.get_by_role('spinbutton',name='Bootstrap resamples',exact=True).fill('999')
    page.get_by_role('spinbutton',name='Resampling seed',exact=True).fill('12')
    select_value(page.get_by_role('combobox',name='Observation unit',exact=True),'independent')


def analysis_checks(review,page,url,client):
    name='C09 mixed-scale mean observations.csv'
    dataset=review.upload(client,name,b'value\n10000000000000000\n1\n1\n')
    open_bootstrap(page,url,name,('value',))
    run,result=execute_analysis(page,client,'[data-bootstrap-receipt=true]')
    interval=result['bootstrap_interval']
    assert interval['lower']==1 and interval['resamples']==999 and interval['resampling_seed']==12
    assert interval['cohort_sampling_seed']==42 and result['plot'] is None
    expect(page.locator('.analysis-metrics strong')).to_have_count(3)
    expect(page.locator('.analysis-metrics strong').first).to_contain_text(re.compile(r'e\+15'))
    review.capture(page,'03-bootstrap-raw-mean-tail-and-interval.png')
    review.check('The actual percentile mean interval uses stable original-unit resampling: mixed 1e16/1/1 lower tail is one, with three mean/lower/upper metrics and distinct resampling/cohort seeds')
    select_value(page.get_by_role('combobox',name='Interval method',exact=True),'basic')
    _,basic=execute_analysis(page,client,'[data-bootstrap-receipt=true]')
    assert basic['bootstrap_interval']['lower']<1 and basic['bootstrap_interval']['method']=='basic'
    review.check('Basic intervals are executed as reverse-percentile bounds without incorrectly clipping them to observed data support')
    # The invalid-design proof waits for its exact server response, never just pending-disabled.
    unit=page.get_by_role('combobox',name='Observation unit',exact=True)
    with page.expect_response(lambda r:r.url.endswith('/analysis/validate') and r.request.method=='POST' and r.request.post_data_json.get('observation_unit')=='time') as validated:
        select_value(unit,'time')
    assert validated.value.ok and validated.value.json()['valid'] is False
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs')
    expect(page.locator('.analysis-preflight .error-banner')).to_contain_text(re.compile(r'independent|time|grouped',re.I))
    expect(unit).to_have_value('time');expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    review.capture(page,'04-bootstrap-settled-dependent-design-preflight.png')
    review.check('A declared time-dependent design is specifically explained after matching validation settles; the choice stays unchanged and Run is disabled')
    rows=['x,y,constant,insufficient']
    rows += [f'{i%13},{i%7},7,{1 if i==0 else ""}' for i in range(300)]
    batch_name='C09 pointwise interval family.csv';batch_id=review.upload(client,batch_name,('\n'.join(rows)+'\n').encode())
    open_bootstrap(page,url,batch_name,('x','y','constant','insufficient'))
    expect(page.locator('[data-bootstrap-preflight=true]')).to_contain_text('F=4',timeout=30000)
    _,batch=execute_analysis(page,client)
    assert batch['interval_family']['requested_intervals']==4 and batch['interval_family']['successful_intervals']==3
    assert batch['interval_family']['failed_intervals']==1
    assert 'multiple_testing' not in batch
    for entry in batch['column_results']:
        if entry['status']=='succeeded':assert 'multiple_testing' not in entry['result']
    expect(page.locator('[data-bootstrap-receipt=true]:visible')).to_have_count(1)
    expect(page.locator('.column-analysis-results').get_by_role('grid').first).to_have_attribute('aria-rowcount','5')
    review.capture(page,'05-bootstrap-pointwise-family-budget-and-failed-child.png')
    review.check('Four requested features show their parent F=4 budget before Run and one combined pointwise-CI table; the insufficient child remains visible and no p-value/Holm or simultaneous coverage is invented')
    board={'name':'C09 saved mean interval artifacts','widgets':[
        {'id':view,'kind':'analysis','datasetId':dataset,'runId':run,'view':view,'placed':True,'showTitle':False,
         'layout':{'x':i*650,'y':0,'w':620,'h':420,'z':i+1},'config':{'kind':'bar','title':'Bootstrap '+view,'x':'','y':'value'}}
        for i,view in enumerate(('summary','table'))]}
    client.put('/api/dashboards/c09-ci-review',json=board).raise_for_status()
    page.goto(url+'/?board=c09-ci-review');page.get_by_role('button',name='View report',exact=True).click()
    expect(page.locator('[data-bootstrap-receipt=true]')).to_have_count(2,timeout=30000)
    expect(page.locator('[data-widget-id="summary"] .analysis-metrics strong')).to_have_count(3)
    review.capture(page,'06-bootstrap-saved-summary-bounds-and-table.png')
    review.check('Saved summary intentionally includes both CI bounds alongside the mean, and the selected CI table preserves confidence/method/status without refitting or exposing another feature')


def run(review):
    with review.server() as url,review.client(url) as client:
        review.profile(client)
        with sync_playwright() as playwright:
            browser,page=chromium(playwright,review)
            try:
                if review.part in ('full','charts'):chart_checks(review,page,url,client)
                if review.part in ('full','analysis'):analysis_checks(review,page,url,client)
                if review.part in ('full','viewport'):
                    from .cycle09_viewport import viewport_checks
                    viewport_checks(review,page,url,client)
            finally:browser.close()
