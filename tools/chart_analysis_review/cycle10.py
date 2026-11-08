"""Final native normal Q-Q and density hierarchy checks against the actual app."""
import math
import re
from playwright.sync_api import expect,sync_playwright
from browser_inputs import select_value
from browser_navigation import navigation_item
from .runtime import chromium,execute_analysis
from .cycle05_ks import features

SUPPORTED_PARTS=('full','charts','analysis','noise')


def chart_checks(review,page,url,client):
    name='C10 full quantile observations.csv'
    rows=['value,group']+[f'{i//2},A' for i in range(6000)]
    dataset=review.upload(client,name,('\n'.join(rows)+'\n').encode())
    config={'kind':'qq','title':'Full ranks, bounded quantiles','y':'value','group':'group','max_points':20}
    reply=client.post(f'/api/datasets/{dataset}/chart',json=config);reply.raise_for_status();result=reply.json()
    q=result['qq'];assert q['valid_rows']==6000 and q['displayed_rows']==20 and q['thinned']
    assert min(p['rank'] for p in result['data'])==1 and max(p['rank'] for p in result['data'])==6000
    assert 'Hazen' in q['plotting_positions'] and 'type-7' in q['reference_line']
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click();navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('Normal Q');page.locator('.chart-gallery-grid button').click()
    select_value(page.get_by_role('combobox',name='Measured column (numeric)',exact=True),'value')
    select_value(page.get_by_role('combobox',name='Comparison group (optional)',exact=True),'group')
    limit=page.get_by_role('spinbutton',name='Maximum displayed quantiles',exact=True)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='qq' and r.request.post_data_json.get('max_points')==20) as rendered:
        limit.fill('20')
    assert rendered.value.ok and rendered.value.json()['qq']['displayed_rows']==20
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    expect(page.get_by_label('Aggregation',exact=True)).to_have_count(0)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','21')
    review.capture(page,'01-qq-full-ranks-hazen-thinned-tails.png')
    review.check('All6000 native finite ranks determine Hazen quantiles and the full type7 quartile reference; displaying20 points retains both tails and reports thinning')
    page.wait_for_load_state('networkidle');review.exports(page)
    board={'name':'C10 native quantile ties','widgets':[
        {'id':'qq','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,'layout':{'x':0,'y':0,'w':650,'h':460,'z':1},'config':config},
        {'id':'count','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,'layout':{'x':670,'y':0,'w':620,'h':460,'z':2},'config':{'kind':'bar','title':'Matching original measurements','x':'group','y':'value','aggregation':'count'}}]}
    client.put('/api/dashboards/c10-qq-review',json=board).raise_for_status()
    page.goto(url+'/?board=c10-qq-review');page.get_by_label('The whole widget.',exact=True).click()
    widget=page.locator('[data-widget-id="qq"]');expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==2) as filtered:
        widget.locator('.widget-selector select').select_option('0')
    conditions=filtered.value.request.post_data_json['cross_filters']
    assert {c['column'] for c in conditions}=={'value','group'} and all(c['operator']=='in' for c in conditions)
    assert filtered.value.json()['source_rows']==2
    expect(widget.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
    review.capture(page,'02-qq-native-tied-measurement-linked-filter.png')
    review.check('PNG/SVG export and saved QQ work; a quantile point filters both original tied measurements through native measurement AND group, with no theoretical-axis brush')
    singleton=review.upload(client,'C10 singleton QQ.csv',b'value\n7\n')
    response=client.post(f'/api/datasets/{singleton}/chart',json={'kind':'qq','y':'value'});response.raise_for_status()
    assert response.json()['qq']['groups'][0]['status']=='singleton' and not response.json()['qq']['reference_segments']
    bad=client.post(f'/api/datasets/{dataset}/chart',json={**config,'max_points':1})
    assert bad.status_code==422 and 'tails' in bad.text
    review.check('A singleton remains a diagnostic point without an invented quartile line, and an insufficient display quota explicitly asks to preserve both tails')
    extreme_name='C10 extreme QQ measurement units.csv'
    extreme=review.upload(client,extreme_name,b'value\n-1.7e308\n1e-320\n1.7e308\n')
    projected=client.post(f'/api/datasets/{extreme}/chart',json={'kind':'qq','y':'value'});projected.raise_for_status()
    assert all(math.isfinite(p['y']) for p in projected.json()['data'])
    assert any(p['coordinate_status']=='underflow' for p in projected.json()['data'])
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=extreme_name).click();navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('Normal Q');page.locator('.chart-gallery-grid button').click()
    select_value(page.get_by_role('combobox',name='Measured column (numeric)',exact=True),'value')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','4')
    review.capture(page,'02b-qq-extreme-engineering-units.png')
    review.check('Extreme original measurement units render finite engineering coordinates with raw tiny values and explicit coordinate-underflow qualification, without changing native ranks')


def open_density(page,url,name,columns):
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()
    navigation_item(page,'Clustering & dimension reduction').click()
    page.locator('.picker-search input').fill('HDBSCAN density clustering')
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    features(page,columns)


def analysis_checks(review,page,url,client):
    rows=['x,y']
    for center in (-4,4):
        for i in range(100):rows.append(f'{center+math.sin(i)*.12},{center+math.cos(i)*.12}')
    rows += ['0,12','12,0','-12,0','0,-12']
    name='C10 density observations and noise.csv';dataset=review.upload(client,name,('\n'.join(rows)+'\n').encode())
    open_density(page,url,name,('x','y'))
    run,result=execute_analysis(page,client,'[data-density-receipt=true]')
    model=result['density_model'];assert model['fitted_rows']==204 and model['cluster_count']>=2
    assert model['noise_count']+sum(row['count'] for row in result['tables'][0]['rows'])==204
    assert model['settings']['algorithm']=='brute' and model['settings']['copy'] is True
    assert model['effective_min_samples']==5
    expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
    review.capture(page,'03-hdbscan-density-clusters-and-noise.png')
    review.check('HDBSCAN fits the declared standardized complete cohort with its fixed brute backend, reporting selected density groups and noise within all204 fitted observations')
    selection=page.get_by_role('combobox',name='Cluster selection method',exact=True)
    select_value(selection,'leaf')
    _,leaf=execute_analysis(page,client,'[data-density-receipt=true]')
    assert leaf['density_model']['settings']['cluster_selection_method']=='leaf'
    assert leaf['density_model']['settings']['cluster_selection_epsilon']==0
    select_value(selection,'eom')
    epsilon=page.get_by_role('spinbutton',name='Selection epsilon (standardized distance)',exact=True)
    epsilon.fill('0.1')
    _,changed=execute_analysis(page,client,'[data-density-receipt=true]')
    assert changed['density_model']['settings']['cluster_selection_method']=='eom'
    assert changed['density_model']['settings']['cluster_selection_epsilon']==.1
    with page.expect_response(lambda r:r.url.endswith('/analysis/validate') and r.request.method=='POST' and r.request.post_data_json.get('hyperparameters',{}).get('hdbscan_selection_method')=='leaf' and r.request.post_data_json.get('hyperparameters',{}).get('hdbscan_selection_epsilon')==.1) as unsupported:
        select_value(selection,'leaf')
    assert unsupported.value.ok and unsupported.value.json()['valid'] is False
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs')
    expect(page.locator('.analysis-preflight .error-banner')).to_contain_text(re.compile(r'leaf',re.I))
    expect(epsilon).to_have_value('0.1');expect(selection).to_have_value('leaf')
    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    review.capture(page,'03b-hdbscan-installed-runtime-combination-preflight.png')
    select_value(selection,'eom')
    review.check('Leaf with zero epsilon and EOM with positive standardized epsilon execute; the installed-runtime unsupported leaf/positive combination is specifically explained after validation, retaining both choices and disabling Run')
    constant_name='C10 constant density observations.csv';review.upload(client,constant_name,b'x\n7\n7\n7\n7\n')
    open_density(page,url,constant_name,('x',))
    samples=page.get_by_role('spinbutton',name='Minimum samples (0 = automatic)',exact=True)
    samples.fill('2')
    _,all_noise=execute_analysis(page,client,'[data-density-receipt=true]')
    assert all_noise['density_model']['status']=='all_noise' and all_noise['density_model']['noise_count']==4
    assert all_noise['density_model']['fitted_rows']==4 and all_noise['plot']['projection_features']==['x']
    review.capture(page,'04-hdbscan-valid-all-noise-one-feature.png')
    review.check('Four constant observations with explicit minimum-samples2 and minimum-cluster-size5 remain a valid all-noise one-feature result; noise is not counted as excluded data')
    with page.expect_response(lambda r:r.url.endswith('/analysis/validate') and r.request.method=='POST' and r.request.post_data_json.get('hyperparameters',{}).get('hdbscan_min_samples')==0) as validated:
        samples.fill('0')
    assert validated.value.ok and validated.value.json()['valid'] is False
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs')
    expect(page.locator('.analysis-preflight .error-banner')).to_contain_text(re.compile(r'minimum samples|selected N',re.I))
    expect(samples).to_have_value('0');expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    review.capture(page,'05-hdbscan-settled-effective-minimum-preflight.png')
    review.check('Matching validation explains that automatic minimum-samples5 exceeds selectedN4 after checking finishes, preserves automatic0 and disables Run without silently clipping the setting')
    board={'name':'C10 saved density diagnostics','widgets':[
        {'id':view,'kind':'analysis','datasetId':dataset,'runId':run,'view':view,'placed':True,'showTitle':False,'layout':{'x':i*420,'y':0,'w':400,'h':300,'z':i+1},'config':{'kind':'scatter','title':'Density '+view,'x':'x','y':'y'}}
        for i,view in enumerate(('summary','plot'))]}
    client.put('/api/dashboards/c10-density-review',json=board).raise_for_status()
    page.goto(url+'/?board=c10-density-review');page.get_by_role('button',name='View report',exact=True).click()
    expect(page.locator('[data-density-receipt=true]')).to_have_count(2,timeout=30000)
    expect(page.locator('.dashboard-widget canvas').first).to_be_visible(timeout=30000)
    stage=page.locator('.canvas-stage');stage.click(button='right',position={'x':stage.bounding_box()['width']-5,'y':5})
    page.get_by_role('menuitem',name='Reset zoom',exact=True).click()
    plot=page.locator('[data-widget-id="plot"]');canvas=plot.locator('canvas').first
    grid=canvas.evaluate("""node=>{
      const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
       const chart=hook.memoizedState?.current;if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
        const r=chart.getModel().getComponent('grid').coordinateSystem.getRect();return {height:r.height,width:r.width};
       }
      }return null;
    }""")
    assert grid and grid['height']>=100,grid
    review.report['density_physical_widget_grid']=grid
    summary=page.locator('[data-widget-id="summary"]');expect(summary.locator('.analysis-metrics strong')).to_have_count(3)
    for metric in summary.locator('.analysis-metrics strong').all():
        bounds=metric.bounding_box();outer=summary.bounding_box()
        assert bounds['y']+bounds['height']<=outer['y']+outer['height'],(bounds,outer)
    review.capture(page,'06-hdbscan-saved-summary-projection.png')
    review.check('Saved density summary and standardized projection retain cohort/noise and membership interpretation without refitting or adding hidden-feature statistics')


def failed_interval_followup(review,page,url,client):
    from .cycle09 import open_bootstrap
    name='C10 prior interval failed-status followup.csv'
    review.upload(client,name,b'x,insufficient\n1,1\n2,\n3,\n')
    open_bootstrap(page,url,name,('x','insufficient'))
    _,result=execute_analysis(page,client)
    assert result['interval_family']['failed_intervals']==1
    expect(page.locator('[data-bootstrap-receipt=true]:visible')).to_have_count(1)
    row=page.locator('.column-analysis-results').get_by_role('row').filter(has_text='insufficient')
    expect(row).to_have_count(1)
    expect(row).not_to_contain_text('Below numerical precision')
    review.capture(page,'07-prior-bootstrap-failed-status-remains-unavailable.png')
    review.check('Prior-cycle follow-up: an insufficient bootstrap child stays failed without mislabeling its absent estimate status as floating-point underflow')


def noise_followup(review,page,url,client):
    name='C10 explicit noise marker continuation.csv'
    review.upload(client,name,b'x\n7\n7\n7\n7\n')
    open_density(page,url,name,('x',))
    page.get_by_role('spinbutton',name='Minimum samples (0 = automatic)',exact=True).fill('2')
    _,result=execute_analysis(page,client,'[data-density-receipt=true]')
    assert result['density_model']['status']=='all_noise' and result['density_model']['noise_count']==4
    canvas=page.locator('.analysis-results canvas').first;expect(canvas).to_be_visible(timeout=30000)
    glyph=canvas.evaluate("""node=>{
      const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
       const chart=hook.memoizedState?.current;if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
        const s=chart.getModel().getSeries().find(series=>series.name==='Noise');
        const graphic=s?.getData().getItemGraphicEl(0),children=graphic?.children?.()||[];
        return {symbol:s?.get('symbol'),graphic:graphic?.type,children:children.map(child=>({type:child.type,shape:child.shape}))};
       }
      }return null;
    }""")
    assert glyph and str(glyph['symbol']).startswith('path://'),glyph
    review.report['actual_noise_glyph']=glyph
    review.capture(page,'04-noise-explicit-noncolor-plus-glyph.png')
    review.check('Continuation of the existing all-noise gate: all4 fitted observations render an explicit plus-path noise glyph rather than an unsupported symbol fallback, with count and one-feature strip unchanged')


def run(review):
    with review.server() as url,review.client(url) as client:
        review.profile(client)
        with sync_playwright() as playwright:
            browser,page=chromium(playwright,review)
            try:
                if review.part=='noise':noise_followup(review,page,url,client)
                if review.part in ('full','charts'):chart_checks(review,page,url,client)
                if review.part in ('full','analysis'):
                    analysis_checks(review,page,url,client)
                    failed_interval_followup(review,page,url,client)
            finally:browser.close()
