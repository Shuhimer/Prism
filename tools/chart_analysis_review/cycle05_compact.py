"""Actual physical 400x300 reporting widgets must expose primary results."""
import math
import time

from playwright.sync_api import expect


def submitted(client, dataset, config):
    response = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
    response.raise_for_status()
    identifier = response.json()['id']
    deadline = time.monotonic()+40
    while time.monotonic()<deadline:
        job = client.get('/api/jobs/'+identifier).json()
        assert job['status'] not in {'failed', 'cancelled'}, job
        if job['status']=='succeeded':
            return identifier, job['result']['analysis']
        time.sleep(.1)
    raise AssertionError('Compact fixture analysis did not finish')


def contained(child, parent, label):
    inner, outer = child.bounding_box(), parent.bounding_box()
    assert inner and outer, label
    assert inner['x']>=outer['x']-1 and inner['y']>=outer['y']-1, (label,inner,outer)
    assert inner['x']+inner['width']<=outer['x']+outer['width']+1, (label,inner,outer)
    assert inner['y']+inner['height']<=outer['y']+outer['height']+1, (label,inner,outer)


def compact_checks(review, page, url, client):
    content = ['g,x,y,c']
    content.extend(f'{"A" if i<6000 else "B"},{i if i<6000 else i+6000},{math.sin(i*.17)+(0 if i<6000 else .2):.8f},{i%2}' for i in range(12000))
    dataset = review.upload(client, 'C05 compact reporting cohort.csv', ('\n'.join(content)+'\n').encode())
    normal, normal_result = submitted(client, dataset, {'method':'ks_2samp','features':['y'],'group':'g'})
    underflow, underflow_result = submitted(client, dataset, {'method':'ks_2samp','features':['x'],'group':'g',
                                      'hyperparameters':{'ks_p_method':'exact'}})
    assert underflow_result['ks_test']['p_status']=='underflow'
    mixture, _ = submitted(client, dataset, {'method':'gaussian_mixture','features':['x','y'],
                                             'hyperparameters':{'mixture_components':2}})
    fisher, fisher_result = submitted(client, dataset, {'method':'fisher_exact','features':['g','c']})
    assert fisher_result['inference']['effect_status']=='unavailable_budget'
    tiny = review.upload(client, 'C05 compact tiny fallback.csv', b'g,x\nA,0\nB,1\n')
    fallback, _ = submitted(client, tiny, {'method':'ks_2samp','features':['x'],'group':'g',
                                          'hyperparameters':{'ks_p_method':'asymp'}})
    definitions = [('normal',dataset,normal,'summary'),('gmm-summary',dataset,mixture,'summary'),
                   ('gmm-plot',dataset,mixture,'plot'),('underflow',dataset,underflow,'summary'),
                   ('fallback',tiny,fallback,'summary'),('unavailable',dataset,fisher,'summary')]
    widgets = [{'id':identifier,'kind':'analysis','datasetId':source,'runId':run,'view':view,
                'showTitle':False,'placed':True,
                'layout':{'x':(i%3)*420,'y':(i//3)*320,'w':400,'h':300,'z':i+1},
                'config':{'kind':'scatter','title':identifier,'x':'x','y':'y'}}
               for i,(identifier,source,run,view) in enumerate(definitions)]
    client.put('/api/dashboards/c05-compact-review',json={'name':'Compact analysis reporting checks','widgets':widgets}).raise_for_status()
    page.goto(url+'/?board=c05-compact-review')
    page.get_by_role('button',name='View report',exact=True).click()
    stage = page.locator('.canvas-stage')
    expect(stage).to_be_visible()
    # Reset the fit transform so these are physical 400x300, not enlarged cards.
    stage.click(button='right',position={'x':stage.bounding_box()['width']-5,'y':5})
    page.get_by_role('menuitem',name='Reset zoom',exact=True).click()
    normal_widget = page.locator('.dashboard-widget[data-widget-id="normal"]')
    expect(normal_widget.locator('.analysis-metrics strong')).to_have_count(2,timeout=30000)
    page.wait_for_function("Math.abs(document.querySelector('.dashboard-widget[data-widget-id=normal]').closest('.canvas-item').getBoundingClientRect().width-400)<1")
    sizes = {}
    for identifier,_,_,view in definitions:
        widget = page.locator(f'.dashboard-widget[data-widget-id="{identifier}"]')
        expect(widget).to_be_visible()
        box = widget.bounding_box(); sizes[identifier]=box
        outer = widget.evaluate('(node)=>{const r=node.closest(".canvas-item").getBoundingClientRect();return {width:r.width,height:r.height}}')
        assert abs(outer['width']-400)<1 and abs(outer['height']-300)<1, outer
        assert 398<=box['width']<=402 and 298<=box['height']<=302, box
        if view=='summary':
            metrics = widget.locator('.analysis-metrics strong')
            expect(metrics).to_have_count(3 if identifier=='gmm-summary' else 2,timeout=30000)
            for index in range(metrics.count()):
                contained(metrics.nth(index),widget,identifier+' metric')
    review.report['physical_widget_bounds']=sizes
    review.check('At physical 400x300 report size, normal KS D/p and all summary primary metrics remain fully inside their widgets')
    gmm = page.locator('.dashboard-widget[data-widget-id="gmm-plot"]')
    canvas = gmm.locator('canvas').first
    expect(canvas).to_be_visible(timeout=30000)
    contained(canvas,gmm,'Mixture chart including its legend canvas')
    grid = canvas.evaluate("""node => {
        const el=node.closest('.chart-canvas');
        const key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
        for(let fiber=el[key];fiber;fiber=fiber.return){
            for(let hook=fiber.memoizedState;hook && typeof hook==='object';hook=hook.next){
                const chart=hook.memoizedState?.current;
                if(chart && typeof chart.getModel==='function' && chart.getDom()===el){
                    const r=chart.getModel().getComponent('grid').coordinateSystem.getRect();
                    return {x:r.x,y:r.y,width:r.width,height:r.height};
                }
            }
        }
        return null;
    }""")
    assert grid and grid['height']>=100, grid
    review.report['actual_echarts_grid']=grid
    expect(gmm.locator('.compact-receipt-details')).to_have_count(1)
    review.check('A physical 400x300 Gaussian mixture plot has a real ECharts grid at least 100px high, a contained legend canvas and one consolidated disclosure')
    disclosure = normal_widget.locator('.compact-receipt-details')
    expect(disclosure).not_to_have_attribute('open','')
    disclosure.locator(':scope > summary').focus(); page.keyboard.press('Enter')
    expect(disclosure).to_have_attribute('open','')
    expect(disclosure).to_contain_text('Requested calculation')
    page.keyboard.press('Enter')
    expect(disclosure).not_to_have_attribute('open','')
    review.check('The hidden normal-scope/method context remains keyboard-accessible through a native disclosure')
    states = [('underflow','Numerical underflow'),('fallback','Applied calculation'),('unavailable','component budget')]
    for identifier,text in states:
        widget = page.locator(f'.dashboard-widget[data-widget-id="{identifier}"]')
        expect(widget).to_contain_text(text)
    page.wait_for_load_state('networkidle')
    review.capture(page,'09-physical-400x300-analysis-report.png')
    review.check('Actual underflow, requested/applied fallback and unavailable-budget states remain explicit in compact report widgets')
