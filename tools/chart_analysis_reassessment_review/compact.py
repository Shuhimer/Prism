"""Physical saved artifacts: supplied intervals, genuine survival steps,1D PCA."""
import math
from playwright.sync_api import expect
from browser_navigation import navigation_item
from browser_inputs import select_value
from .fixtures import forest_cap,survival,one_dimension
from .charts import forest_config
from .helpers import execute_analysis,open_analysis,open_dataset,no_refit,physical_canvas,assert_grid,wait_render_state
from .references import kaplan_meier


def compact_checks(review,page,url,client):
    forest_id=review.upload(client,'Reassessment dense500 supplied intervals.csv',forest_cap(500))
    survival_id=review.upload(client,'Reassessment exact tied survival.csv',survival())
    pca_id=review.upload(client,'Reassessment one-dimensional PCA.csv',one_dimension())
    open_dataset(page,url,'Reassessment exact tied survival.csv');navigation_item(page,'Survival analysis').click()
    page.locator('.picker-search input').fill('Kaplan–Meier survival')
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    select_value(page.get_by_role('combobox',name='Duration column',exact=True),'duration')
    select_value(page.get_by_role('combobox',name='Event column (1 event, 0 censored)',exact=True),'event')
    km_run,km=execute_analysis(page,client)
    open_analysis(page,url,'Reassessment one-dimensional PCA.csv','Clustering & dimension reduction','PCA',('measure',))
    page.get_by_role('spinbutton',name='PCA component count',exact=True).fill('1')
    pca_run,pca=execute_analysis(page,client)
    assert km['plot']['kind']=='line' and km['plot']['step']=='end'
    assert km['plot']['data'][0]['x']==0 and km['plot']['data'][0]['value']==1
    expected=kaplan_meier([(1,1),(1,0),(2,1),(3,0),(3,1),(4,1),(5,0),(6,1)])
    table=km['tables'][0]['rows'];assert len(table)==6
    for reference,actual in zip(expected,table):
        for key in ('time','at_risk','events','censored'):assert actual[key]==reference[key],(actual,reference)
        assert math.isclose(actual['survival'],reference['survival'],rel_tol=1e-12)
    assert km['survival']['used_rows']==8 and km['survival']['censored']==3
    assert len(km['plot']['censor_marks'])==3
    assert pca['plot']['projection']['y_display_only'] is True
    widgets=[{'id':'intervals','kind':'chart','datasetId':forest_id,'config':forest_config()},
        {'id':'survival','kind':'analysis','datasetId':survival_id,'runId':km_run,'view':'plot',
         'config':{'kind':'bar','title':'Survival with real risk and censor counts','x':'duration','y':'event'}},
        {'id':'pca','kind':'analysis','datasetId':pca_id,'runId':pca_run,'view':'plot',
         'config':{'kind':'bar','title':'One principal component','x':'measure','y':'measure'}}]
    for index,widget in enumerate(widgets):widget.update(placed=True,showTitle=False,
        layout={'x':index*420,'y':0,'w':400,'h':300,'z':index+1})
    client.put('/api/dashboards/reassessment-compact',json={'name':'Supplied, survival and1D artifacts','widgets':widgets}).raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=reassessment-compact');page.get_by_role('button',name='View report',exact=True).click()
        # Wait for the report route; editing canvases can survive briefly during navigation.
        expect(page.locator('.report-heading')).to_be_visible(timeout=30000)
        expect(page.locator('[data-widget-id="survival"] [data-survival-receipt]')).to_be_visible(timeout=30000)
        expect(page.locator('[data-widget-id="pca"] [data-model-strip]')).to_be_visible(timeout=30000)
        page.wait_for_load_state('networkidle');page.wait_for_timeout(500)
        first_widget=page.locator('[data-widget-id="intervals"]')
        physical_canvas(page,first_widget)
        page.wait_for_timeout(500)
        expect(page.locator('[data-widget-id="survival"] [data-survival-receipt]')).to_be_visible(timeout=30000)
        expect(page.locator('[data-widget-id="pca"] [data-model-strip]')).to_be_visible(timeout=30000)
        evidence={}
        for key in ('intervals','survival','pca'):
            widget=page.locator(f'[data-widget-id="{key}"]');canvas=widget.locator('canvas').first
            expect(canvas).to_be_visible(timeout=30000)
            evidence[key]={'physical':physical_canvas(page,widget),'grid':assert_grid(canvas)}
        state=wait_render_state(page.locator('[data-widget-id="survival"] canvas').first,
            lambda value:any(series['type']=='line' and series['step']=='end' for series in value['series']))
        evidence['survival']['renderer']=state
        dense=page.locator('[data-widget-id="intervals"] canvas').first
        bounds=dense.evaluate("""node=>{const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
        for(let f=el[key];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===el){const m=c.getModel(),a=m.getComponent('yAxis'),v=c.getViewOfComponentModel(a),labels=[];v.group.traverse(e=>{if(e.type==='text'&&String(e.style?.text).startsWith('Study')){const r=e.getBoundingRect().clone();if(e.getComputedTransform())r.applyTransform(e.getComputedTransform());labels.push({text:e.style.text,x:r.x,y:r.y,width:r.width,height:r.height});}});return {labels:labels.sort((a,b)=>a.y-b.y),retained:m.getSeries()[0].getRawData().count(),zoom:m.findComponents({mainType:'dataZoom'}).map(z=>({start:z.get('startValue'),end:z.get('endValue')}))};}}return null;}""")
        assert bounds and bounds['retained']==500,bounds
        assert 2<=len(bounds['labels'])<=10,bounds
        assert all(a['y']+a['height']<=b['y']+.5 for a,b in zip(bounds['labels'],bounds['labels'][1:])),bounds
        evidence['intervals']['native_axis_label_bounds']=bounds
        page.wait_for_load_state('networkidle');page.wait_for_timeout(300)
        expect(page.locator('[data-widget-id="survival"] [data-survival-receipt]')).to_be_visible()
        expect(page.locator('[data-widget-id="pca"] [data-model-strip]')).to_be_visible()
        expect(page.locator('.canvas-stage .loading')).to_have_count(0)
        review.capture(page,'08-physical400-supplied-survival-and-pca.png')
    review.report['compact']=evidence
    review.report['kaplan_meier_reference']=expected
    review.check('Kaplan–Meier time-zero baseline and tied risk/event/censor counts match direct risk-set references; actual saved ECharts draws right-continuous steps rather than interpolated scatter')
    review.check('Three saved400×300 supplied-interval/survival/one-component-PCA figures restore without refitting and retain actual≥100px plotting grids; PCA declares its second coordinate display-only')
