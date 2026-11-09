"""R07 finite cartesian value coordinates and represented histogram partitions."""
import math
import re
import sys
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import csv_bytes
from .helpers import api_chart,open_chart,physical_canvas,assert_grid


_MODEL="""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const m=c.getModel(),legend=[];const lv=m.getComponent('legend');if(lv)c.getViewOfComponentModel(lv).group.traverse(ch=>{if(ch.type==='text'&&ch.style?.text==='Supplied interval'){const fills=[];ch.parent?.traverse(v=>{if(v.type!=='text'&&v.style?.fill)fills.push(v.style.fill);});legend.push({text:ch.style.text,fills});}});return {legend,axes:['xAxis','yAxis'].map(key=>({name:m.getComponent(key)?.get('name'),extent:m.getComponent(key)?.axis.scale.getExtent()})),series:m.getSeries().map(s=>{const d=s.getData();return {name:s.name,type:s.subType,items:Array.from({length:d.count()},(_,i)=>{const raw=d.getRawDataItem(i),g=d.getItemGraphicEl(i),shapes=[];if(g?.type==='group')g.traverse(child=>{if(child.shape)shapes.push({type:child.type,shape:child.shape,style:{stroke:child.style?.stroke,fill:child.style?.fill}});});else if(g?.shape)shapes.push({type:g.type,shape:g.shape,style:{stroke:g.style?.stroke,fill:g.style?.fill}});let bounds=null;if(g){const r=g.getBoundingRect().clone();if(g.getComputedTransform())r.applyTransform(g.getComputedTransform());bounds={x:r.x,y:r.y,width:r.width,height:r.height};}return {i,raw,layout:d.getItemLayout(i),shapes,bounds};})};})};}}return null;}"""


def model(canvas):return canvas.evaluate(_MODEL)


def finite_numbers(value):
    if isinstance(value,(int,float)):return math.isfinite(value)
    if isinstance(value,dict):return all(finite_numbers(v) for v in value.values())
    if isinstance(value,list):return all(finite_numbers(v) for v in value)
    return True


def axis_checks(review,page,url,client,only=None):
    name='R07 finite supplied extreme intervals.csv'
    dataset=review.upload(client,name,csv_bytes(('x','estimate','lower','upper','cohort'),[(i,0,-1.6e308,1.6e308,'All') for i in range(3)]))
    configs=[{'kind':'interval','x':'x','x_type':'value','y':'estimate','lower':'lower','upper':'upper'},
      *[{'kind':kind,'x':'x','x_type':'value','y':'measure','aggregation':'mean'} for kind in ('line','area','bar')]]
    measure=review.upload(client,'R07 finite signed value axes.csv',csv_bytes(('x','measure','cohort'),[(i,v,'All') for i,v in enumerate((-1.6e308,0,1.6e308))]))
    evidence={};review.report['cartesian_extremes']=evidence
    for config in configs:
        kind=config['kind']
        if only and kind not in only:continue
        source=dataset if kind=='interval' else measure;body=api_chart(client,source,config)
        assert len(body['data'])==3 and len(body['selections'])==3
        widgets=[{'id':'extreme','kind':'chart','datasetId':source,'placed':True,'showTitle':False,'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':{**config,'title':f'Finite {kind} source coordinates'}},
          {'id':'matching','kind':'chart','datasetId':source,'placed':True,'showTitle':False,'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','x':'cohort','y':config['y'],'aggregation':'count','title':'Original X membership'}}]
        board='reassessment-cartesian-'+kind;client.put('/api/dashboards/'+board,json={'name':f'Finite source {kind}: original coordinates','widgets':widgets}).raise_for_status()
        page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click();widget=page.locator('[data-widget-id="extreme"]');canvas=widget.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget);grid=assert_grid(canvas);state=model(canvas)
        assert finite_numbers(state['axes']) and '308' in state['axes'][1]['name'],state
        for series in state['series']:
            for item in series['items']:
                assert finite_numbers(item.get('layout')) and finite_numbers(item['shapes']) and finite_numbers(item['bounds']),(kind,series['name'],item)
                assert item['bounds'] is not None,(kind,item)
        if kind=='interval':
            envelope=next(s for s in state['series'] if s['name']=='Interval envelope')
            polygon=next(v for v in envelope['items'][0]['shapes'] if v['type']=='polygon')
            assert len(polygon['shape']['points'])==6
            interval=next(s for s in state['series'] if s['name']=='Supplied interval')
            assert len(interval['items'])==3 and all(len(item['shapes'])==3 for item in interval['items'])
            cap_colors={shape['style']['stroke'] for item in interval['items'] for shape in item['shapes']}
            if state['legend']:
                assert len(cap_colors)==1 and next(iter(cap_colors)) in state['legend'][0]['fills'],(cap_colors,state['legend'])
            else:raise AssertionError(('Actual supplied-interval legend entry missing',state))
            points=next(s for s in state['series'] if s['name']==config['y'])
        else:points=state['series'][0]
        index=0 if kind=='bar' else 1
        item=points['items'][index];layout=item['layout'];bounds=item['bounds']
        xy=layout if isinstance(layout,list) else [bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2]
        evidence[kind]={'api_data':body['data'],'grid':grid,'rendered':state,'mouse_point':xy}
        page.mouse.move(300,120);page.wait_for_timeout(200)
        review.capture(page,f'19-{kind}-clean-qualified-axis.png')
        box=canvas.bounding_box();page.mouse.move(box['x']+xy[0],box['y']+xy[1]);page.wait_for_timeout(250)
        review.capture(page,f'19-{kind}-finite-engineering-axis.png')
        box=canvas.bounding_box();state=model(canvas);item=next(s for s in state['series'] if s['name']==points['name'])['items'][index];layout=item['layout'];bounds=item['bounds'];xy=layout if isinstance(layout,list) else [bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2]
        with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url and r.request.post_data_json.get('kind')=='bar' and bool(r.request.post_data_json.get('cross_filters'))) as linked:
            page.mouse.click(box['x']+xy[0],box['y']+xy[1])
        assert linked.value.ok and linked.value.json()['source_rows']==1,(kind,linked.value.json())
        evidence[kind]['native_x_conditions']=linked.value.request.post_data_json['cross_filters']
        review.check(f'Actual400px {kind}: finite source±1.6e308 uses qualified engineering axis, all item layouts/custom shapes stay finite and native X click replays one original row')


def histogram_checks(review,page,url,client):
    variants=[('opposite-MAX',[-sys.float_info.max]*2+[0]+[sys.float_info.max]*2,20),('tight',[1e16+i for i in (0,2,4) for _ in range(4)],2),('constant',[1e308]*10,1)]
    evidence={};review.report['represented_histograms']=evidence
    for key,values,effective in variants:
        name=f'R07 histogram {key}.csv';dataset=review.upload(client,name,csv_bytes(('measure','cohort'),[(v,'All') for v in values]));config={'kind':'histogram','y':'measure','bins':20};body=api_chart(client,dataset,config);meta=body['histogram']
        assert meta['bins_requested']==20 and meta['bins_actual']==effective and meta['valid_rows']==len(values),meta
        assert all(math.isfinite(v) for v in meta['edges']) and sum(r['value'] for r in body['data'])==len(values)
        for i,row in enumerate(body['data']):
            lo,hi=meta['edges'][i:i+2];expected=sum(lo<=v and (v<=hi if i==effective-1 else v<hi) for v in values)
            assert row['value']==expected,(key,i,row,expected)
            if row['value']:
                counter=api_chart(client,dataset,{'kind':'bar','x':'cohort','y':'measure','aggregation':'count','cross_filters':body['selections'][i]['conditions']})
                assert counter['source_rows']==expected,(key,i,counter)
        open_chart(page,url,name,'Histogram');select_value(page.get_by_role('combobox',name='Y · measure / coordinate',exact=True),'measure');page.get_by_role('slider',name='Bins',exact=True).fill('20')
        expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
        details=page.locator('.distribution-data');details.locator('summary').click();receipt=details.locator('[data-histogram-resolution]');expect(receipt).to_contain_text('Requested bins: 20');expect(receipt).to_contain_text(f'Effective bins: {effective}');expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount',str(effective+1))
        evidence[key]={'metadata':meta,'raw_counts':[r['value'] for r in body['data']],'raw_selections':body['selections']}
        review.capture(page,f'20-histogram-{key}-represented-edges.png')
        review.check(f'Histogram {key}: requested20/effective{effective}, finite raw bounds and full{len(values)} counts partition native source rows exactly, with visible resolution/raw-table evidence')


def interval_clean_checks(review,page,url,client):
    axis_checks(review,page,url,client,only={'interval'})


def waterfall_checks(review,page,url,client,only=None):
    evidence={};review.report['waterfall_prefixes']=evidence
    for key,values in [('single',[1.6e308]),('signed',[1.6e308,-1.6e308]),('unsafe',[1.6e308,1.6e308])]:
        if only and key not in only:continue
        dataset=review.upload(client,f'R07 waterfall {key}.csv',csv_bytes(('step','measure','cohort'),[(str(i),v,'All') for i,v in enumerate(values)]))
        config={'kind':'waterfall','x':'step','y':'measure','aggregation':'mean','title':f'Original signed increments: {key}'}
        body=api_chart(client,dataset,config);assert len(body['data'])==len(values) and all(math.isfinite(row['value']) for row in body['data'])
        widgets=[{'id':'waterfall','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
          {'id':'matching','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','x':'cohort','y':'measure','aggregation':'count','title':'Native source membership'}}]
        board='reassessment-waterfall-'+key;client.put('/api/dashboards/'+board,json={'name':f'Raw-prefix validity: {key}','widgets':widgets}).raise_for_status()
        page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click();widget=page.locator('[data-widget-id="waterfall"]');canvas=widget.locator('.chart-canvas') if key=='unsafe' else widget.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget)
        if key=='unsafe':
            for _ in range(10):
                sentinel=canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e)return c.getZr().storage.getDisplayList().filter(v=>v.type==='text'||v.type==='tspan').map(v=>v.style.text).filter(Boolean);}return [];}""")
                if 'Exceeds numeric range' in sentinel:break
                page.wait_for_timeout(200)
            assert 'Exceeds numeric range' in sentinel,('Actual sentinel text was not painted',sentinel)
            shown=widget.get_by_role('img',name='Exceeds numeric range',exact=True)
            expect(shown).to_be_visible()
            evidence[key]={'api_rows':body['data'],'visible_sentinel':'Exceeds numeric range','native_display_list':sentinel,'actual_sentinel_element':shown.evaluate('(e)=>e.outerHTML')}
            review.capture(page,'21-waterfall-unsafe-original-prefix-sentinel.png')
            review.check('Unsafe finite increments with an overflowing original cumulative prefix keep the actual frontend Exceeds numeric range sentinel; HTTP API remains valid')
            continue
        state=model(canvas);grid=assert_grid(canvas);assert finite_numbers(state['axes']) and '308' in state['axes'][1]['name'],state
        for series in state['series']:
            for item in series['items']:
                assert finite_numbers(item['layout']) and finite_numbers(item['bounds']),(key,item)
                layout=item['layout'];assert isinstance(layout,dict),(key,item)
                xa,xb=sorted((layout['x'],layout['x']+layout['width']));ya,yb=sorted((layout['y'],layout['y']+layout['height']))
                assert xa>=grid['x']-1 and xb<=grid['x']+grid['width']+1 and ya>=grid['y']-1 and yb<=grid['y']+grid['height']+1,(key,item,grid)
        page.mouse.move(280,120);review.capture(page,f'21-waterfall-{key}-finite-in-grid.png')
        bar=state['series'][-1]['items'][0];rect=bar['layout'];xy=[rect['x']+rect['width']/2,rect['y']+rect['height']/2];box=canvas.bounding_box();page.mouse.move(box['x']+xy[0],box['y']+xy[1]);page.wait_for_timeout(250)
        tooltip=widget.locator('.chart-canvas').get_by_text(re.compile(r'measure:'))
        expect(tooltip).to_be_visible()
        pointer_events=tooltip.evaluate('(e)=>getComputedStyle(e).pointerEvents')
        assert pointer_events=='none',pointer_events
        review.capture(page,f'21b-waterfall-{key}-original-raw-tooltip.png')
        box=canvas.bounding_box()
        hover=canvas.evaluate("""(node,xy)=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const found=c.getZr().handler.findHover(...xy),chain=[];for(let p=found.target;p&&chain.length<5;p=p.parent)chain.push({name:p.name,type:p.type,silent:p.silent,text:p.style?.text});return chain;}}return null;}""",xy)
        evidence[key]={'api_rows':body['data'],'rendered':state,'grid':grid,'center_hover_target':hover,'tooltip_pointer_events':pointer_events,'visible_tooltip':tooltip.inner_text()}
        expect(tooltip).to_be_visible()
        with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url and r.request.post_data_json.get('kind')=='bar' and bool(r.request.post_data_json.get('cross_filters'))) as selected:
            page.mouse.click(box['x']+xy[0],box['y']+xy[1])
        assert selected.value.ok and selected.value.json()['source_rows']==1,(key,selected.value.json())
        evidence[key].update({'native_conditions':selected.value.request.post_data_json['cross_filters'],'native_rows':1,'selection_surface':'Real mouse click at original bar center with tooltip visibly open'})
        review.check(f'Safe waterfall {key}: all cumulative bar layouts stay finite inside the400px plot with qualified extent, original raw increments and native choice matching one source row')


def waterfall_guard_checks(review,page,url,client):
    waterfall_checks(review,page,url,client,only={'unsafe'})
