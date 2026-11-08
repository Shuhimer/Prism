"""Native task intervals and resource-bounded hierarchical clustering, actual app."""
import re
from datetime import datetime,timedelta,timezone
from playwright.sync_api import expect,sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium,execute_analysis
from .cycle05_ks import features
from .cycle08_fixtures import intervals,clusters

SUPPORTED_PARTS=('full','charts','analysis','large')


def gantt_config(**updates):
    return {'kind':'gantt','title':'Native task intervals','x':'start','y':'end','group':'task',
            'resource':'resource',**updates}


def chart_checks(review,page,url,client):
    name='C08 native task intervals.parquet';dataset=review.upload(client,name,intervals())
    response=client.post(f'/api/datasets/{dataset}/chart',json=gantt_config());response.raise_for_status();body=response.json()
    assert body['gantt']['source_rows']==body['gantt']['lane_count']==19
    assert body['gantt']['milestone_count']==1 and body['gantt']['collapsed_count']==1
    assert len(body['selections'])==19
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click();navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('gantt')
    choice=page.locator('.chart-gallery-grid button');expect(choice).to_have_count(1);choice.click()
    for label,value in [('Start time','start'),('End time','end'),('Task label','task'),('Resource column (optional)','resource')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    expect(page.get_by_label('Aggregation',exact=True)).to_have_count(0)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','20')
    review.capture(page,'01-gantt-native-intervals-milestone-collapse.png')
    review.check('Nineteen full native intervals retain duplicate task lanes, a true milestone and a positive one-nanosecond interval whose display coordinates collapse')
    page.wait_for_load_state('networkidle');review.exports(page)
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='Send to dashboard',exact=True).click()
    assert saved.value.ok
    board={'name':'C08 native interval tuple interaction','widgets':[
        {'id':'tasks','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
         'layout':{'x':0,'y':0,'w':660,'h':480,'z':1},'config':gantt_config()},
        {'id':'count','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
         'layout':{'x':680,'y':0,'w':620,'h':480,'z':2},
         'config':{'kind':'bar','title':'Native matching records','x':'resource','y':'duration','aggregation':'count'}}]}
    client.put('/api/dashboards/c08-gantt-review',json=board).raise_for_status()
    page.goto(url+'/?board=c08-gantt-review');page.get_by_label('The whole widget.',exact=True).click()
    widget=page.locator('[data-widget-id="tasks"]');expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector=widget.locator('.widget-selector select');expect(selector.locator('option')).to_have_count(20)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==4) as filtered:
        selector.select_option('0')
    conditions=filtered.value.request.post_data_json['cross_filters']
    assert {item['column'] for item in conditions}=={'start','end','task','resource'}
    assert all(item['operator']=='in' for item in conditions)
    assert filtered.value.json()['source_rows']==2
    expect(widget.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
    review.capture(page,'02-gantt-lossless-native-tuple-linked-filter.png')
    review.check('Actual PNG/SVG and dashboard save succeed; a task point uses four native membership predicates and selects both exact duplicate records, without a false overlap brush')
    # Explicit source filtering, not hidden task truncation, is required above2k.
    too_many=review.upload(client,'C08 too many intervals.csv',('start,end,task,resource\n'+'\n'.join(f'2024-01-01,2024-01-02,t{i},R' for i in range(2001))).encode())
    cap=client.post(f'/api/datasets/{too_many}/chart',json=gantt_config())
    assert cap.status_code==422 and '2000' in cap.text
    review.check('A 2001-task source explains explicit filtering instead of hiding a latest or random task subset')


def large_checks(review,page,url,client):
    start=datetime(2024,1,1,tzinfo=timezone.utc)
    lines=['start,end,task,resource']
    for index in range(2000):
        a=start+timedelta(minutes=index)
        lines.append(f'{a.isoformat()},{(a+timedelta(minutes=30)).isoformat()},Task {index+1},Team {index%3}')
    name='C08 full two-thousand interval viewport.csv'
    dataset=review.upload(client,name,('\n'.join(lines)+'\n').encode())
    result=client.post(f'/api/datasets/{dataset}/chart',json=gantt_config());result.raise_for_status()
    assert len(result.json()['data'])==2000 and result.json()['gantt']['displayed_rows']==2000
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click();navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('gantt');page.locator('.chart-gallery-grid button').click()
    for label,value in [('Start time','start'),('End time','end'),('Task label','task'),('Resource column (optional)','resource')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    canvas=page.locator('.chart-preview canvas').first
    expect(canvas).to_be_visible(timeout=30000)
    page.wait_for_load_state('networkidle')
    counts=canvas.evaluate("""node=>{
        const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
        for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
            const chart=hook.memoizedState?.current;
            if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
                const series=chart.getModel().getSeries();
                const groups=series.map(item=>({name:item.name,raw:item.getRawData().count(),visible:item.getData().count()}));
                return {raw:groups.reduce((n,item)=>n+item.raw,0),visible:groups.reduce((n,item)=>n+item.visible,0),groups,zoom:chart.getOption().dataZoom};
            }
        }
        return null;
    }""")
    assert counts and counts['raw']==2000 and 1<=counts['visible']<=30,counts
    details=page.locator('.distribution-data');details.locator('summary').click()
    grid=details.get_by_role('grid');expect(grid).to_have_attribute('aria-rowcount','2001')
    assert grid.get_by_role('row').count()<100
    review.report['full_gantt_viewport']=counts
    review.capture(page,'06-gantt-full-2000-virtualized-lanes.png')
    review.check('An actual full2000-interval chart retains all2000 raw events with a bounded lane viewport; its2000-row data alternative renders fewer than100 DOM rows')


def open_agglomerative(page,url,name,columns):
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page,'Clustering & dimension reduction').click()
    page.locator('.picker-search input').fill('Agglomerative clustering')
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    features(page,columns)


def analysis_checks(review,page,url,client):
    name='C08 hierarchical observations.csv';dataset=review.upload(client,name,clusters())
    open_agglomerative(page,url,name,('x','y'))
    page.get_by_role('spinbutton',name='Cluster count',exact=True).fill('3')
    expect(page.locator('[data-agglomerative-preflight=true]')).to_be_visible(timeout=30000)
    run,result=execute_analysis(page,client,'[data-agglomerative-receipt=true]')
    model=result['agglomerative_model'];assert model['clusters']==3 and model['fitted_rows']==600
    assert model['linkage']=='ward' and model['metric']=='euclidean'
    assert model['merge_count']==599 and model['displayed_merges']<=40 and model['omitted_merges']>=559
    sizes=next(table['rows'] for table in result['tables'] if table['title']=='Cluster sizes')
    assert sorted(row['count'] for row in sizes)==[200,200,200]
    expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
    review.capture(page,'03-agglomerative-joint-cohort-and-merge-profile.png')
    review.check('Ward clustering fits the same 600 standardized observations into three expected groups; the bounded merge profile reports all omitted merges without leaf identities')
    select_value(page.get_by_role('combobox',name='Linkage',exact=True),'average')
    select_value(page.get_by_role('combobox',name='Distance metric',exact=True),'manhattan')
    _,changed=execute_analysis(page,client,'[data-agglomerative-receipt=true]')
    assert changed['agglomerative_model']['linkage']=='average' and changed['agglomerative_model']['metric']=='manhattan'
    select_value(page.get_by_role('combobox',name='Linkage',exact=True),'ward')
    expect(page.get_by_role('combobox',name='Distance metric',exact=True)).to_have_value('euclidean')
    review.check('Users can execute average/Manhattan and switching to Ward visibly restores its required Euclidean metric')
    constant=review.upload(client,'C08 constant one-feature baseline.csv',b'x\n7\n7\n7\n7\n')
    open_agglomerative(page,url,'C08 constant one-feature baseline.csv',('x',))
    page.get_by_role('spinbutton',name='Cluster count',exact=True).fill('1')
    _,single=execute_analysis(page,client,'[data-agglomerative-receipt=true]')
    assert single['agglomerative_model']['clusters']==1 and single['used_rows']==4
    assert single['plot']['projection_features']==['x']
    expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
    review.capture(page,'04-agglomerative-one-feature-constant-baseline.png')
    review.check('A constant one-feature/one-cluster baseline remains executable and explicitly provides no evidence of natural separation; its plot does not invent a measured second feature')
    count=page.get_by_role('spinbutton',name='Cluster count',exact=True)
    with page.expect_response(lambda response:response.url.endswith('/analysis/validate')
            and response.request.method=='POST'
            and response.request.post_data_json.get('hyperparameters',{}).get('agglomerative_clusters')==5) as validated:
        count.fill('5')
    assert validated.value.ok and validated.value.json()['valid'] is False,validated.value.text()
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs')
    expect(page.locator('.analysis-preflight .error-banner')).to_contain_text('complete observations')
    expect(count).to_have_value('5')
    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    review.capture(page,'04b-agglomerative-clusters-exceed-observations-preflight.png')
    review.check('After matching validation settles, five clusters on four observations explains the unsupported cohort before Run, without changing the requested count')
    board={'name':'C08 saved hierarchical artifacts','widgets':[
        {'id':view,'kind':'analysis','datasetId':dataset,'runId':run,'view':view,'placed':True,'showTitle':False,
         'layout':{'x':i*650,'y':0,'w':620,'h':430,'z':i+1},'config':{'kind':'scatter','title':'Hierarchy '+view,'x':'x','y':'y'}}
        for i,view in enumerate(('summary','plot'))]}
    client.put('/api/dashboards/c08-hierarchy-review',json=board).raise_for_status()
    page.goto(url+'/?board=c08-hierarchy-review');page.get_by_role('button',name='View report',exact=True).click()
    expect(page.locator('[data-agglomerative-receipt=true]')).to_have_count(2,timeout=30000)
    expect(page.locator('.dashboard-widget canvas').first).to_be_visible(timeout=30000)
    review.capture(page,'05-agglomerative-saved-summary-projection.png')
    review.check('Saved hierarchical summary/projection preserves the fitted scope and fixed-standardization meaning without refitting or adding unseen feature statistics')


def run(review):
    with review.server() as url,review.client(url) as client:
        review.profile(client)
        with sync_playwright() as playwright:
            browser,page=chromium(playwright,review)
            try:
                if review.part in ('full','charts'):chart_checks(review,page,url,client)
                if review.part in ('full','analysis'):analysis_checks(review,page,url,client)
                if review.part in ('full','large'):large_checks(review,page,url,client)
            finally:browser.close()
