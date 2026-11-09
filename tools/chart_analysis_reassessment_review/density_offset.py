"""R06 actual tight Float64 density edges, offsets and native replay."""
import math
import re
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import csv_bytes
from .helpers import api_chart,physical_canvas,assert_grid,open_chart


_INSPECT="""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const m=c.getModel(),s=m.getSeries()[0],d=s.getData();const cells=Array.from({length:d.count()},(_,i)=>{const g=d.getItemGraphicEl(i);let v=g;if(g?.type==='group')g.traverse(ch=>{if(ch.name==='occupied-bin')v=ch;});return {i,raw:d.getRawDataItem(i).sourceRow,shape:v?.shape,center:[v.shape.x+v.shape.width/2,v.shape.y+v.shape.height/2]};});return {cells,axes:['xAxis','yAxis'].map(key=>({name:m.getComponent(key).get('name'),extent:m.getComponent(key).axis.scale.getExtent()})),grid:m.getComponent('grid').coordinateSystem.getRect(),areas:m.getComponent('brush')?.areas||[]};}}return null;}"""


def inspect(canvas):return canvas.evaluate(_INSPECT)


def pixel(canvas,values):
    return canvas.evaluate("""(node,values)=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e)return values.map(v=>c.convertToPixel({xAxisIndex:0,yAxisIndex:0},v));}return null;}""",values)


def expected_bar(response):
    return response.request.method=='POST' and '/chart' in response.url and response.request.post_data_json.get('kind')=='bar' and bool(response.request.post_data_json.get('cross_filters'))


def offset_checks(review,page,url,client,builder_only=False,replay_only=False):
    name='R06 representable tight density.csv';origin=1e16
    dataset=review.upload(client,name,csv_bytes(('numeric_x','numeric_y','cohort','subset'),[(origin+offset,1,'All','Later' if offset else 'First') for offset in (0,2,4) for _ in range(4)]))
    config={'kind':'density2d','title':'Representable tight density','x':'numeric_x','y':'numeric_y','bins':20}
    body=api_chart(client,dataset,config);rows=body['data'];meta=body['density2d']
    assert meta['bins_requested']==20 and meta['bins_actual']=={'x':2,'y':1},meta
    assert [r['value'] for r in rows]==[4,8] and sum(r['value'] for r in rows)==12,rows
    assert all(r['x']<r['x_end'] for r in rows),rows
    review.report['tight_density']={'metadata':meta,'raw_cells':rows}
    if not replay_only:
        open_chart(page,url,name,'2D density')
        select_value(page.get_by_role('combobox',name='X · category, numeric or time',exact=True),'numeric_x')
        select_value(page.get_by_role('combobox',name='Y · measure / coordinate',exact=True),'numeric_y')
        # Existing bins control uses a range input; fill emits the native input/change events.
        bins=page.get_by_role('slider',name=re.compile(r'^(Bins|can be)$'))
        bins.fill('20')
        details=page.locator('.distribution-data');details.locator('summary').click()
        receipt=details.locator('[data-density-resolution]');expect(receipt).to_contain_text('Requested bins: 20');expect(receipt).to_contain_text('Effective bins: X 2, Y 1')
        expect(details.get_by_role('gridcell',name='10,000,000,000,000,000',exact=True)).to_be_visible();expect(details.get_by_role('gridcell',name='10,000,000,000,000,004',exact=True)).to_be_visible()
        review.capture(page,'18-density-effective-edges-builder.png')
        review.check('Tight Float64 density exposes requested20/effective2×1 and two raw nonempty intervals with counts4/8 over all12 source rows')
        if builder_only:
            expect(page.get_by_role('slider',name='Bins',exact=True)).to_be_visible()
            return
    widgets=[{'id':'density','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
      {'id':'matches','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','title':'Original matching rows','x':'cohort','y':'numeric_y','aggregation':'count'}},
      {'id':'subset','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':840,'y':0,'w':400,'h':300,'z':3},'config':{'kind':'bar','title':'Incoming native subset','x':'subset','y':'numeric_y','aggregation':'count'}}]
    board='reassessment-tight-density';client.put('/api/dashboards/'+board,json={'name':'Tight offset density: native source membership','widgets':widgets}).raise_for_status()
    page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click();widget=page.locator('[data-widget-id="density"]');canvas=widget.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget)
    state=inspect(canvas);assert_grid(canvas)
    assert len(state['cells'])==2 and all(c['shape']['width']>100 for c in state['cells']),state
    assert all(math.isfinite(v) for a in state['axes'] for v in a['extent']),state
    review.report['tight_density']['compact']=state
    if not replay_only:
        for i,n in [(0,4),(1,8)]:
            if i:page.get_by_role('button',name='Clear linked filters',exact=True).click()
            current=inspect(canvas);box=canvas.bounding_box();x,y=current['cells'][i]['center']
            with page.expect_response(expected_bar) as clicked:page.mouse.click(box['x']+x,box['y']+y)
            assert clicked.value.ok and clicked.value.json()['source_rows']==n,(n,clicked.value.json())
            review.report['tight_density'][f'click_{i}']={'rows':n,'conditions':clicked.value.request.post_data_json['cross_filters']}
        page.get_by_role('button',name='Clear linked filters',exact=True).click()
        widget.get_by_role('button',name='Select chart range',exact=True).click()
        # The render offset is raw-origin, so the middle native value is coordinate2.
        for label,lo,hi,n in [('middle',1.5,2.5,4),('full',0,4,12)]:
            page.wait_for_timeout(400)  # Settle the preceding linked-filter layout before reading mouse geometry.
            coords=pixel(canvas,[[lo,.92],[hi,1.08]]);box=canvas.bounding_box()
            review.report['tight_density'][label+'_drag']={'pixels':coords,'canvas':box,'before':inspect(canvas)}
            with page.expect_response(expected_bar) as brushed:
                page.mouse.move(box['x']+coords[0][0],box['y']+coords[0][1]);page.mouse.down();page.mouse.move(box['x']+coords[1][0],box['y']+coords[1][1],steps=14);page.mouse.up()
            assert brushed.value.ok and brushed.value.json()['source_rows']==n,(label,brushed.value.request.post_data_json,brushed.value.json())
            review.report['tight_density'][label]={'rows':n,'conditions':brushed.value.request.post_data_json['cross_filters']}
        review.capture(page,'18b-density-tight-offset-native-membership.png')
        review.check('Actual400px tight-offset density has useful finite cell widths and native first/last clicks4/8; real original-coordinate brushes select middle4 and full12')
    # Keep a nonconstant mid/high cohort while another native filter changes the origin.
    if not replay_only:page.get_by_role('button',name='Clear linked filters',exact=True).click()
    else:widget.get_by_role('button',name='Select chart range',exact=True).click()
    page.wait_for_timeout(400)
    coords=pixel(canvas,[[1.5,.92],[4,1.08]]);box=canvas.bounding_box()
    with page.expect_response(expected_bar) as selected:
        page.mouse.move(box['x']+coords[0][0],box['y']+coords[0][1]);page.mouse.down();page.mouse.move(box['x']+coords[1][0],box['y']+coords[1][1],steps=14);page.mouse.up()
    assert selected.value.json()['source_rows']==8
    original_conditions=selected.value.request.post_data_json['cross_filters']
    page.wait_for_timeout(400)
    other=page.locator('[data-widget-id="subset"] canvas').first;other.scroll_into_view_if_needed()
    target=other.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const d=c.getModel().getSeries()[0].getData();for(let i=0;i<d.count();i++){const row=d.getRawDataItem(i);if(row.linkedSelection?.conditions?.some(p=>p.values?.includes('Later'))){const g=d.getItemGraphicEl(i),r=g.getBoundingRect().clone();if(g.getComputedTransform())r.applyTransform(g.getComputedTransform());return {center:[r.x+r.width/2,r.y+r.height/2],row};}}}}return null;}""")
    assert target,target
    box=other.bounding_box()
    with page.expect_response(lambda response:response.request.method=='POST' and '/chart' in response.url and response.request.post_data_json.get('kind')=='density2d' and any(c.get('column')=='subset' for c in response.request.post_data_json.get('cross_filters',[]))) as incoming:
        page.mouse.click(box['x']+target['center'][0],box['y']+target['center'][1])
    assert incoming.value.ok and incoming.value.json()['density2d']['valid_rows']==8
    page.wait_for_timeout(500);canvas.scroll_into_view_if_needed();replay=inspect(canvas)
    assert len(replay['cells'])>=1 and min(c['raw']['x'] for c in replay['cells'])==origin+2,replay
    assert replay['areas'] and abs(replay['areas'][0]['coordRange'][0][0])<1e-8,replay
    assert abs(replay['areas'][0]['coordRange'][0][1]-2)<1e-8,replay
    review.report['tight_density']['origin_replay']={'original_raw_conditions':original_conditions,'incoming_conditions':incoming.value.request.post_data_json['cross_filters'],'rendered':replay}
    if replay_only:
        chip=page.locator('.filter-chip').filter(has_text='numeric_x:')
        expect(chip).to_contain_text('10000000000000002')
        expect(chip).to_contain_text('10000000000000004')
        review.report['tight_density']['chip_text']=chip.inner_text()
    review.capture(page,'18c-density-origin-change-replay.png')
    if replay_only:
        review.check('Tight density chip retains distinct original Float64 +2/+4 endpoints while incoming subset replays the same native8-row selection at the changed origin')
        return
    # The valid zero-origin requested20 control has20 edges, not the translated2.
    zero=review.upload(client,'R06 zero-origin control.csv',csv_bytes(('numeric_x','numeric_y'),[(offset,1) for offset in (0,2,4) for _ in range(4)]))
    zero20=api_chart(client,zero,{**config,'bins':20})
    assert zero20['density2d']['bins_actual']['x']==20
    assert [r['value'] for r in zero20['data']]==[4,4,4]
    zero_widget={**widgets[0],'datasetId':zero,'config':{**config,'bins':20,'title':'Zero-origin requested20 control'}}
    client.put('/api/dashboards/reassessment-density-zero-control',json={'name':'Zero-origin requested20: distinct effective resolution','widgets':[zero_widget]}).raise_for_status()
    page.goto(url+'/?board=reassessment-density-zero-control');page.get_by_label('The whole widget.',exact=True).click();canvas=page.locator('[data-widget-id="density"] canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,page.locator('[data-widget-id="density"]'));control=inspect(canvas)
    assert len(control['cells'])==3
    for actual in control['cells']:
        fraction=(actual['raw']['x_end']-actual['raw']['x'])/4
        assert abs(actual['shape']['width']/control['grid']['width']-fraction)<1e-6,(control,state)
    for actual in state['cells']:
        fraction=(actual['raw']['x_end']-actual['raw']['x'])/4
        assert abs(actual['shape']['width']/state['grid']['width']-fraction)<1e-6,(control,state)
    review.report['tight_density']['zero_control']={'requested20_metadata':zero20['density2d'],'rendered':control,'comparison':'Each actual width divided by its physical plot width equals its own raw interval width/full raw span; no assertion that effective resolutions match.'}
    review.capture(page,'18d-density-zero-origin-requested20-control.png')
    review.check('Native incoming subset shifts tight density origin while raw mid/high selection replays from coordinate0; translated and zero-origin cell widths match their own effective raw intervals without conflating2 versus20 bins')


def offset_builder_checks(review,page,url,client):
    offset_checks(review,page,url,client,builder_only=True)


def offset_chip_checks(review,page,url,client):
    offset_checks(review,page,url,client,replay_only=True)
