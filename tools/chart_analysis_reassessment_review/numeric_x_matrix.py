"""R08 selected numeric-X geometry/inverse brushes and actual matrix colors."""
import math
import re
from playwright.sync_api import expect
from .fixtures import csv_bytes
from .helpers import api_chart,physical_canvas,assert_grid
from .numeric_axes import model,finite_numbers


def view_state(canvas):
    return canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const m=c.getModel(),g=m.getComponent('grid').coordinateSystem.getRect();return {grid:g,axisPixels:['xAxis','yAxis'].map(key=>{const a=m.getComponent(key),i=key==='xAxis'?'xAxisIndex':'yAxisIndex';return a.axis.scale.getExtent().map(v=>c.convertToPixel({[i]:0},v));}),axes:['xAxis','yAxis'].map(key=>({name:m.getComponent(key).get('name'),extent:m.getComponent(key).axis.scale.getExtent()}))};}}return null;}""")


def point_pixels(canvas,xvalues):
    return canvas.evaluate("""(node,values)=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e)return values.map(v=>c.convertToPixel({xAxisIndex:0},v));}return null;}""",xvalues)


def chart_reply(r):return r.request.method=='POST' and '/chart' in r.url and r.request.post_data_json.get('kind')=='bar' and bool(r.request.post_data_json.get('cross_filters'))


def numeric_x_checks(review,page,url,client,representative=False):
    evidence={};review.report['numeric_x']=evidence
    variants=[('line-endpoints',1e308)] if representative else [('line',1.6e308),('bar',1.6e308),('interval',1.6e308),('line-endpoints',1e308)]
    for kind,magnitude in variants:
        actual_kind=kind.split('-')[0];dataset=review.upload(client,f'R08 native numeric X {kind}.csv',csv_bytes(('position','measure','lower','upper','cohort'),[(x,y,y-.25,y+.25,'All') for x,y in zip((-magnitude,0,magnitude),(-1,0,1))]))
        config={'kind':actual_kind,'x':'position','x_type':'value','y':'measure','aggregation':'mean','title':f'Native numeric X: {kind}'}
        if actual_kind=='interval':config.update(lower='lower',upper='upper')
        body=api_chart(client,dataset,config);assert len(body['data'])==3
        widgets=[{'id':'numeric','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
          {'id':'matching','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','x':'cohort','y':'measure','aggregation':'count','title':'Original source membership'}}]
        board='reassessment-numeric-x-'+kind;client.put('/api/dashboards/'+board,json={'name':f'Numeric X coordinates and raw membership: {kind}','widgets':widgets}).raise_for_status()
        page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click();widget=page.locator('[data-widget-id="numeric"]');canvas=widget.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget);grid=assert_grid(canvas);state=model(canvas)
        assert finite_numbers(state['axes']) and '308' in state['axes'][0]['name'],state
        for series in state['series']:
            for item in series['items']:assert item['bounds'] is not None and finite_numbers(item['layout']) and finite_numbers(item['bounds']) and finite_numbers(item['shapes']),(kind,item)
        points=next(s for s in state['series'] if s['name']=='measure') if actual_kind=='interval' else state['series'][0]
        point_index=0 if representative else 2
        item=points['items'][point_index];r=item['bounds'];xy=item['layout'] if isinstance(item['layout'],list) else [r['x']+r['width']/2,r['y']+r['height']/2]
        evidence[kind]={'api_rows':body['data'],'rendered':state,'grid':grid};page.mouse.move(280,120)
        if not representative:review.capture(page,f'22-numeric-x-{kind}-finite-geometry.png')
        box=canvas.bounding_box();page.mouse.move(box['x']+xy[0],box['y']+xy[1]);page.wait_for_timeout(200)
        if not representative:review.capture(page,f'22b-numeric-x-{kind}-raw-tooltip.png')
        box=canvas.bounding_box()
        with page.expect_response(chart_reply) as selected:page.mouse.click(box['x']+xy[0],box['y']+xy[1])
        assert selected.value.ok and selected.value.json()['source_rows']==1,(kind,selected.value.json())
        raw=selected.value.request.post_data_json['cross_filters'];condition=next(c for c in raw if c['column']=='position');assert condition['lower']==condition['upper']==(-magnitude if representative else magnitude),condition
        evidence[kind]['native_click']=raw
        page.get_by_role('button',name='Clear linked filters',exact=True).click();page.wait_for_timeout(400);widget.get_by_role('button',name='Select chart range',exact=True).click();page.wait_for_timeout(250)
        if representative:
            before=view_state(canvas);box=canvas.bounding_box();xs=point_pixels(canvas,[-.25,.25]);y=before['grid']['y']+before['grid']['height']/2
            with page.expect_response(chart_reply) as middle:
                page.mouse.move(box['x']+xs[0],box['y']+y);page.mouse.down();page.mouse.move(box['x']+xs[1],box['y']+y,steps=12);page.mouse.up()
            evidence[kind]['middle_brush']={'conditions':middle.value.request.post_data_json['cross_filters'],'rows':middle.value.json()['source_rows']}
            assert middle.value.ok and middle.value.json()['source_rows']==1,evidence[kind]
            page.wait_for_timeout(400)
        before=view_state(canvas);box=canvas.bounding_box();xs=before['axisPixels'][0] if kind=='line-endpoints' else point_pixels(canvas,[.5,1.8]);y=before['grid']['y']+before['grid']['height']/2
        events=[]
        def observe(message):
            if message.text.startswith('qa-numericx-brush:'):events.append(__import__('json').loads(message.text.split(':',1)[1]))
        page.on('console',observe)
        canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){c.on('brushEnd',event=>console.info('qa-numericx-brush:'+JSON.stringify(event)));return;}}}""")
        evidence[kind]['brush_before']={'state':before,'canvas_bounds':box,'mouse_range':xs}
        evidence[kind]['brush_events']=events
        with page.expect_response(chart_reply) as brushed:
            page.mouse.move(box['x']+xs[0],box['y']+y);page.mouse.down();page.mouse.move(box['x']+xs[1],box['y']+y,steps=16);page.mouse.up()
        expected=3 if kind=='line-endpoints' else 1
        evidence[kind]['brush_response']={'conditions':brushed.value.request.post_data_json['cross_filters'],'rows':brushed.value.json()['source_rows']}
        assert brushed.value.ok and brushed.value.json()['source_rows']==expected,(kind,evidence[kind])
        assert all(math.isfinite(c[b]) for c in brushed.value.request.post_data_json['cross_filters'] for b in ('lower','upper'))
        page.remove_listener('console',observe);page.wait_for_timeout(300);review.capture(page,f'22c-numeric-x-{kind}-raw-brush-membership.png')
        review.check(f'Numeric X {kind}: finite400px layouts with qualified engineering axis retain raw point identity; actual inverse brush matches{expected} original rows')


def matrix_state(canvas):
    return canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const m=c.getModel(),v=m.getComponent('visualMap'),d=m.getSeries()[0].getData(),fmt=v.get('formatter');return {min:v.get('min'),max:v.get('max'),palette:v.get('inRange.color'),legend_labels:[v.get('min'),v.get('max')].map(value=>v.formatValueText(value)),cells:Array.from({length:d.count()},(_,i)=>{const row=d.getRawDataItem(i),g=d.getItemGraphicEl(i);return {i,raw:row.sourceRow,coordinates:row.value,fill:g?.style?.fill,shape:g?.shape,color:d.getItemVisual(i,'style')?.fill,selection:row.linkedSelection};})};}}return null;}""")


def rgb(color):
    if color.startswith('#'):return tuple(int(color[i:i+2],16) for i in (1,3,5))
    return tuple(float(v) for v in re.findall(r'[\d.]+',color)[:3])


def matrix_checks(review,page,url,client,representative=False):
    variants=[('ordinary',[-1.6,0,1.6]),('huge',[-1.6e308,0,1.6e308]),('tiny',[-1.6e-300,0,1.6e-300]),('subunit',[-.16,0,.16]),('positive',[.04,.08,.16]),('negative',[-.16,-.08,-.04]),('all-zero',[0,0,0])]
    if representative:variants=variants[:4]
    evidence={};review.report['matrix_colors']=evidence
    for key,values in variants:
        rows=[(label,'Row',value,'All') for label,value in zip(('A','B','C'),values)]+[('Missing','Row',None,'All')]
        dataset=review.upload(client,f'R08 matrix color {key}.csv',csv_bytes(('column','row','measure','cohort'),rows));config={'kind':'matrix_heatmap','x':'column','group':'row','y':'measure','aggregation':'mean','title':f'Raw matrix values: {key}'};body=api_chart(client,dataset,config)
        widgets=[{'id':'matrix','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
          {'id':'matching','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','x':'cohort','y':'measure','aggregation':'count','title':'Original pair membership'}}]
        board='reassessment-matrix-'+key;client.put('/api/dashboards/'+board,json={'name':f'Matrix color geometry: {key}','widgets':widgets}).raise_for_status()
        page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click();widget=page.locator('[data-widget-id="matrix"]');canvas=widget.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget);grid=assert_grid(canvas);state=matrix_state(canvas)
        factor=1e308 if key=='huge' else 1e-300 if key=='tiny' else 1;projected=[v/factor for v in values];low=min(0,*projected);high=max(0,*projected);high=high if low!=high else low+1
        assert math.isclose(state['min'],low,rel_tol=1e-12,abs_tol=0) and math.isclose(state['max'],high,rel_tol=1e-12,abs_tol=0),(key,state)
        assert state['legend_labels'][0]!=state['legend_labels'][1],state
        if key=='subunit':assert '-0.16' in state['legend_labels'][0] and '0.16' in state['legend_labels'][1],state
        if factor!=1:assert all(('308' if key=='huge' else '-300') in label for label in state['legend_labels']),state
        palette=[rgb(c) for c in state['palette']];colors={}
        for cell in state['cells']:
            assert finite_numbers(cell['shape']),cell
            value=cell['raw']['value']
            if value is None:
                assert cell['coordinates'][4] is None,cell
                assert cell.get('fill') in (None,'transparent','rgba(0,0,0,0)','rgba(0, 0, 0, 0)'),cell
                continue
            unit=(value/factor-low)/(high-low);segment=min(1,math.floor(unit*2));local=unit*2-segment;expected=[a+(b-a)*local for a,b in zip(palette[segment],palette[segment+1])];observed=rgb(cell['fill'])
            assert all(abs(a-b)<=1 for a,b in zip(expected,observed)),(key,cell,expected)
            colors[cell['raw']['x']]=observed
        evidence[key]={'api_rows':body['data'],'rendered':state,'grid':grid,'independent_rgb':colors}
        page.mouse.move(280,120)
        if not representative or key=='subunit':review.capture(page,f'23-matrix-{key}-actual-color-scale.png')
        item=next(c for c in state['cells'] if c['raw']['x']=='B');shape=item['shape'];box=canvas.bounding_box();xy=[shape['x']+shape['width']/2,shape['y']+shape['height']/2]
        with page.expect_response(chart_reply) as selected:page.mouse.click(box['x']+xy[0],box['y']+xy[1])
        assert selected.value.ok and selected.value.json()['source_rows']==1,(key,selected.value.json())
        predicates=selected.value.request.post_data_json['cross_filters'];assert {c['column'] for c in predicates}=={'column','row'} and all(c['operator']=='in' for c in predicates),predicates
        evidence[key]['native_pair']=predicates
        if not representative:review.check(f'Matrix {key}: actual low/mid/high cell colors agree with independent palette interpolation on the zero-anchored scale; NULL is uncolored, legend units/raw native pair membership preserved')
    if representative:review.check('Representative matrix unit colors and subunit legend agree with independent palette interpolation; NULL remains uncolored and raw native pair membership is preserved')


def matrix_native_rows_checks(review,page,url,client,representative=False):
    import io
    import pyarrow as pa
    import pyarrow.parquet as pq
    table=pa.table({'column':pa.array(['A']*5),'row':pa.array([None]*2+['(결측)']*3,type=pa.string()),'measure':pa.array([1.]*5),'cohort':pa.array(['All']*5)})
    buffer=io.BytesIO();pq.write_table(table,buffer);dataset=review.upload(client,'R08 native NULL matrix rows.parquet',buffer.getvalue())
    config={'kind':'matrix_heatmap','x':'column','group':'row','y':'measure','aggregation':'mean','title':'Native NULL and literal rows'};body=api_chart(client,dataset,config);assert len(body['data'])==2
    widgets=[{'id':'matrix','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
      {'id':'matching','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','x':'cohort','y':'measure','aggregation':'count','title':'Original native row membership'}}]
    board='reassessment-matrix-native-rows';client.put('/api/dashboards/'+board,json={'name':'Native matrix NULL versus literal rows','widgets':widgets}).raise_for_status()
    page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click();widget=page.locator('[data-widget-id="matrix"]');canvas=widget.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget);state=matrix_state(canvas);assert_grid(canvas)
    assert len(state['cells'])==2 and state['cells'][0]['shape']['y']!=state['cells'][1]['shape']['y'],state
    review.report['matrix_native_rows']={'api_rows':body['data'],'rendered':state,'cases':{}}
    for value,n in [(None,2),('(결측)',3)]:
        if value is not None:page.get_by_role('button',name='Clear linked filters',exact=True).click();page.wait_for_timeout(400)
        if value is None:widget.get_by_role('button',name='Select chart range',exact=True).click()
        page.wait_for_timeout(250);current=matrix_state(canvas)
        cell=next(c for c in current['cells'] if any(p['column']=='row' and p.get('values')==[value] for p in c['selection']['conditions']))
        shape=cell['shape'];box=canvas.bounding_box();a=[shape['x']+shape['width']*.2,shape['y']+shape['height']*.2];b=[shape['x']+shape['width']*.8,shape['y']+shape['height']*.8]
        with page.expect_response(chart_reply) as brushed:
            page.mouse.move(box['x']+a[0],box['y']+a[1]);page.mouse.down();page.mouse.move(box['x']+b[0],box['y']+b[1],steps=14);page.mouse.up()
        predicates=brushed.value.request.post_data_json['cross_filters'];assert brushed.value.ok and brushed.value.json()['source_rows']==n,(value,predicates,brushed.value.json())
        assert next(c for c in predicates if c['column']=='row')['values']==[value],predicates
        review.report['matrix_native_rows']['cases']['NULL' if value is None else 'literal']={'conditions':predicates,'rows':n,'shape':shape}
        page.wait_for_timeout(350)
        if not representative or value is not None:review.capture(page,'24-matrix-native-'+('NULL' if value is None else 'literal')+'-brush.png')
    review.check('Actual native matrix rectangles retain distinct NULL and literal missing-label rows: original server IN[null] brushes2, literal IN[(결측)] brushes3, without deriving source IDs from display text')


def r08_representative_checks(review,page,url,client):
    numeric_x_checks(review,page,url,client,representative=True)
    matrix_checks(review,page,url,client,representative=True)
    matrix_native_rows_checks(review,page,url,client,representative=True)
