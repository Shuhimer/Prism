"""R04 native point coordinates/interaction using actual mouse input."""
import math
import csv
import io
import re
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import csv_bytes,kde_units,forest
from .charts import forest_config
from .helpers import physical_canvas,assert_grid,open_chart,api_chart


def kde_layout(canvas):
    bounds=canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const m=c.getModel(),a=m.getComponent('xAxis'),v=c.getViewOfComponentModel(a),name=a.get('name'),texts=[];const rect=o=>{const r=o.getBoundingRect().clone();if(o.getComputedTransform())r.applyTransform(o.getComputedTransform());return {x:r.x,y:r.y,width:r.width,height:r.height};};v.group.traverse(o=>{if(o.type==='text'&&o.style.text===name)texts.push(rect(o));});return {name,axis:texts,legend:rect(c.getViewOfComponentModel(m.getComponent('legend')).group),width:c.getWidth(),height:c.getHeight()};}}return null;}""")
    assert bounds and len(bounds['axis'])==1,bounds
    axis=bounds['axis'][0];legend=bounds['legend']
    overlap=axis['x']<legend['x']+legend['width'] and legend['x']<axis['x']+axis['width'] and axis['y']<legend['y']+legend['height'] and legend['y']<axis['y']+axis['height']
    assert not overlap,bounds
    assert axis['y']>=0 and axis['y']+axis['height']<=bounds['height']+.5,bounds
    return bounds


def point_state(canvas):
    return canvas.evaluate("""node=>{const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let f=el[key];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===el){
       const m=c.getModel();for(const s of m.getSeries()){const d=s.getData();for(let i=0;i<d.count();i++){const row=d.getRawDataItem(i);if(row.rawCoordinateRow?.x>1e308){const p=c.convertToPixel({seriesIndex:s.seriesIndex},row.value.slice(0,2));const formatter=m.getComponent('tooltip').get('formatter'),xe=m.getComponent('xAxis').axis.scale.getExtent(),ye=m.getComponent('yAxis').axis.scale.getExtent();return {pixel:p,display:row.value,raw:row.rawCoordinateRow,tooltip:typeof formatter==='function'?formatter({data:row}):null,xExtent:xe,yExtent:ye,xEndpointPixels:xe.map(v=>c.convertToPixel({xAxisIndex:0},v)),yEndpointPixels:ye.map(v=>c.convertToPixel({yAxisIndex:0},v)),brushAreas:(m.getComponent('brush')?.areas||[]).map(a=>({range:a.range,coordRange:a.coordRange,panelId:a.panelId,brushType:a.brushType}))};}}}
      }}return null;}""")


def point_checks(review,page,url,client):
    dataset=review.upload(client,'Reassessment extreme native point coordinates.csv',csv_bytes(
        ('numeric_x','numeric_y','weight','cohort'),[
            (-1.6e308,-2e-300,4,'A'),(0,0,9,'B'),(1.6e308,2e-300,16,'C'),(1.6e308,2e-300,16,'C')]))
    widgets=[]
    for i,kind in enumerate(('scatter','bubble')):
        widgets.append({'id':kind,'kind':'chart','datasetId':dataset,'showTitle':False,'placed':True,
            'layout':{'x':i*420,'y':0,'w':400,'h':300,'z':i+1},'config':{'kind':kind,
                'title':f'Native {kind} extreme coordinates','x':'numeric_x','y':'numeric_y','size':'weight','group':'cohort'}})
    widgets.append({'id':'matches','kind':'chart','datasetId':dataset,'showTitle':False,'placed':True,
        'layout':{'x':840,'y':0,'w':400,'h':300,'z':3},'config':{'kind':'bar','title':'Original matching rows',
            'x':'cohort','y':'numeric_x','aggregation':'count'}})
    client.put('/api/dashboards/reassessment-native-points',json={'name':'Finite native coordinates and original membership','widgets':widgets}).raise_for_status()
    evidence={}
    for kind in ('scatter','bubble'):
        page.goto(url+'/?board=reassessment-native-points');page.get_by_label('The whole widget.',exact=True).click()
        widget=page.locator(f'[data-widget-id="{kind}"]');canvas=widget.locator('canvas').first
        expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget)
        grid=assert_grid(canvas);state=point_state(canvas)
        assert state and all(math.isfinite(v) for v in state['pixel']+state['display'][:2]+state['xExtent']+state['yExtent']),state
        assert '1.6e+308' in state['tooltip'] and '2e-300' in state['tooltip'],state
        box=canvas.bounding_box();px,py=state['pixel']
        page.mouse.move(box['x']+px,box['y']+py)
        with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url
                and r.request.post_data_json.get('kind')=='bar' and bool(r.request.post_data_json.get('cross_filters'))) as clicked:
            page.mouse.click(box['x']+px,box['y']+py)
        assert clicked.value.ok and clicked.value.json()['source_rows']==2
        native=clicked.value.request.post_data_json['cross_filters']
        assert {'numeric_x','numeric_y'}.issubset({v['column'] for v in native}),native
        button=widget.get_by_role('button',name='Select chart range',exact=True);button.click()
        expect(button).to_have_attribute('aria-pressed','true')
        # Native selection adds a visible condition bar; measure the live canvas again.
        box=canvas.bounding_box();px,py=point_state(canvas)['pixel']
        evidence[kind]={'grid':grid,'native_click':native,'rendered':state}
        review.report['native_extreme_points']=evidence
        with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url
                and r.request.post_data_json.get('kind')=='bar'
                and len(r.request.post_data_json.get('cross_filters',[]))==2) as brushed:
            # This point is on the upper-right axis boundary: begin INSIDE the grid.
            page.mouse.move(box['x']+px-25,box['y']+py+25);page.mouse.down()
            page.mouse.move(box['x']+px+10,box['y']+py-10,steps=12);page.mouse.up()
        conditions=brushed.value.request.post_data_json['cross_filters']
        evidence[kind]['raw_brush_state']=point_state(canvas)
        evidence[kind]['raw_brush']=conditions
        evidence[kind]['matching_rows']=brushed.value.json().get('source_rows')
        assert brushed.value.ok and brushed.value.json()['source_rows']==2,(conditions,brushed.value.json())
        assert all(v['operator']=='range' and all(math.isfinite(v[k]) for k in ('lower','upper')) for v in conditions)
        x=next(v for v in conditions if v['column']=='numeric_x');y=next(v for v in conditions if v['column']=='numeric_y')
        assert x['lower']>1e308 and 0<y['lower']<1e-299,(x,y)
        evidence[kind]={'grid':grid,'native_click':native,'raw_brush':conditions,'rendered':state}
        review.capture(page,f'14-{kind}-native-extreme-click-and-raw-brush.png')
        inner=canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e)return {x:[.3,.7].map(v=>c.convertToPixel({xAxisIndex:0},v)),y:[.3,.7].map(v=>c.convertToPixel({yAxisIndex:0},v))};}return null;}""")
        box=canvas.bounding_box()
        with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==2) as empty:
            page.mouse.move(box['x']+inner['x'][0],box['y']+inner['y'][0]);page.mouse.down()
            page.mouse.move(box['x']+inner['x'][1],box['y']+inner['y'][1],steps=12);page.mouse.up()
        assert empty.value.ok and empty.value.json()['source_rows']==0
        evidence[kind]['empty_interior']={'conditions':empty.value.request.post_data_json['cross_filters'],'rows':0}
        review.capture(page,f'14b-{kind}-empty-interior-brush.png')
    review.report['native_extreme_points']=evidence
    review.check('Actual400px native scatter and bubble render finite±1.6e308/tiny-Y geometry and raw tooltips; real point clicks and inverse-projected rectangle brushes each replay both duplicate original rows')


def kde_brush_checks(review,page,url,client):
    values=[float(row['measure']) for row in csv.DictReader(io.StringIO(kde_units(1e-20).decode()))]
    dataset=review.upload(client,'Reassessment tiny KDE native brush.csv',csv_bytes(('measure','cohort'),[(v,'All') for v in values]))
    config={'kind':'kde','title':'Tiny-unit density original membership','y':'measure'}
    body=api_chart(client,dataset,config)
    meta=body['distribution_summary'];factor=meta['measurement_coordinate_scale'];origin=float(meta['measurement_origin_text'])
    widgets=[{'id':'density','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,
        'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
        {'id':'matching','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,
        'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','title':'Original tiny measurements','x':'cohort','y':'measure','aggregation':'count'}}]
    client.put('/api/dashboards/reassessment-kde-brush',json={'name':'Density brush in original measurement units','widgets':widgets}).raise_for_status()
    page.goto(url+'/?board=reassessment-kde-brush');page.get_by_label('The whole widget.',exact=True).click()
    widget=page.locator('[data-widget-id="density"]');canvas=widget.locator('canvas').first
    expect(canvas).to_be_visible(timeout=30000);assert_grid(canvas);physical_canvas(page,widget)
    widget.get_by_role('button',name='Select chart range',exact=True).click()
    pixels=canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const r=c.getModel().getComponent('grid').coordinateSystem.getRect();return {lo:c.convertToPixel({xAxisIndex:0},.6856127886323269),hi:c.convertToPixel({xAxisIndex:0},1.2717584369449377),y:r.y+r.height/2};}}return null;}""")
    box=canvas.bounding_box()
    canvas_dimensions=canvas.evaluate('e=>({width:e.width/devicePixelRatio,height:e.height/devicePixelRatio})')
    scale_x=box['width']/canvas_dimensions['width'];scale_y=box['height']/canvas_dimensions['height']
    with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==1) as filtered:
        page.mouse.move(box['x']+pixels['lo']*scale_x,box['y']+pixels['y']*scale_y);page.mouse.down()
        page.mouse.move(box['x']+pixels['hi']*scale_x,box['y']+pixels['y']*scale_y,steps=12);page.mouse.up()
    condition=filtered.value.request.post_data_json['cross_filters'][0]
    actual=filtered.value.json()['source_rows'];expected=sum(origin+.6856127886323269*factor<=v<=origin+1.2717584369449377*factor for v in values)
    review.report['tiny_kde_brush']={'condition':condition,'actual_rows':actual,'expected_rows':expected,'factor':factor,'origin':origin}
    review.report['tiny_kde_layout']=kde_layout(canvas)
    review.report['tiny_kde_grid']=assert_grid(canvas)
    review.capture(page,'15-tiny-kde-brush-original-measurement-membership.png')
    assert expected>0 and actual==expected,review.report['tiny_kde_brush']
    assert abs(condition['upper'])<1e-19,condition
    offset=review.upload(client,'Reassessment offset KDE original group.csv',csv_bytes(('measure','cohort'),[(1e16+i*2,'All') for i in range(10)]))
    offset_config={**config,'group':'cohort'}
    offset_body=api_chart(client,offset,offset_config)
    assert float(offset_body['distribution_summary']['measurement_origin_text'])!=0
    for widget in widgets:widget['datasetId']=offset
    widgets[0]['config']=offset_config
    client.put('/api/dashboards/reassessment-offset-kde',json={'name':'Offset density group-only selection','widgets':widgets}).raise_for_status()
    page.goto(url+'/?board=reassessment-offset-kde');page.get_by_label('The whole widget.',exact=True).click()
    offset_widget=page.locator('[data-widget-id="density"]')
    expect(offset_widget.locator('canvas').first).to_be_visible(timeout=30000)
    expect(offset_widget.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
    offset_widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url and r.request.post_data_json.get('kind')=='bar' and len(r.request.post_data_json.get('cross_filters',[]))==1) as grouped:
        offset_widget.locator('.widget-selector select').select_option('0')
    assert grouped.value.ok and grouped.value.json()['source_rows']==10
    assert grouped.value.request.post_data_json['cross_filters'][0]['column']=='cohort'
    offset_widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    physical_canvas(page,offset_widget)
    review.report['offset_kde_layout']=kde_layout(offset_widget.locator('canvas').first)
    review.report['offset_kde_grid']=assert_grid(offset_widget.locator('canvas').first)
    review.capture(page,'15b-offset-kde-original-group-only.png')
    review.check('A real tiny-unit KDE brush emits original measurement bounds and replays the independently counted original cohort; offset density explicitly disables range selection while retaining native group membership')


def header_checks(review,page,url,client):
    for label,values in [('unavailable',[-1.6e308,1.6e308]),('zero-recovery',[0,0,0])]:
        name=f'Reassessment local header {label}.csv'
        review.upload(client,name,forest([(f'Row{i}',value,-1,1) for i,value in enumerate(values)]))
        open_chart(page,url,name,'Reported estimates with intervals')
        for field,value in [('Estimate label','study'),('Supplied estimate','estimate'),('Supplied lower bound','lower'),('Supplied upper bound','upper')]:select_value(page.get_by_role('combobox',name=field,exact=True),value)
        details=page.locator('.distribution-data');details.locator('summary').click()
        details.get_by_role('button',name='Header summary',exact=True).click()
        column=details.get_by_role('columnheader').filter(has=page.get_by_role('button',name='Sort by Supplied estimate',exact=True))
        if label=='unavailable':
            note=column.locator('.header-summary-note[role="note"]')
            expect(note).to_contain_text('Distribution unavailable')
            expect(note).to_have_attribute('tabindex','0')
            assert note.get_attribute('aria-label')
            expect(column.locator('.header-summary-plot')).to_have_count(0)
        else:expect(column.locator('.header-summary-plot')).to_be_visible()
        review.capture(page,f'16-local-header-{label}.png')
    review.check('Local numeric header summaries honestly expose an accessible unavailable state for overflowing ranges and recover to a real histogram for valid zero-valued rows')


def affected_checks(review,page,url,client):
    point_checks(review,page,url,client)
    header_checks(review,page,url,client)
    kde_brush_checks(review,page,url,client)
