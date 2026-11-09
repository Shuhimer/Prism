"""R05 constant-axis density rendering and native interval interactions."""
import math
import sys
import json
import re
from playwright.sync_api import expect
from .fixtures import csv_bytes
from .helpers import api_chart,physical_canvas,assert_grid


def cell_state(canvas):
    return canvas.evaluate("""node=>{
      const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));
      for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){
       const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){
        const m=c.getModel(),s=m.getSeries()[0],d=s.getData(),i=Math.floor(d.count()/2),item=d.getRawDataItem(i),g=d.getItemGraphicEl(i);if(!g)return null;
        let visible=g,hitTarget=null;if(g.type==='group')g.traverse(child=>{if(child.name==='occupied-bin')visible=child;if(child.name==='constant-axis-hit-target')hitTarget=child;});
        const box=child=>{const r=child.getBoundingRect().clone();if(child.getComputedTransform())r.applyTransform(child.getComputedTransform());return {x:r.x,y:r.y,width:r.width,height:r.height};};
        const r=box(g),target=box(hitTarget||visible),center=[target.x+target.width/2,target.y+target.height/2];
        const owns=child=>{for(let p=child;p;p=p.parent)if(p===g)return true;return false;};
        const candidates=[[Math.round(center[0]),Math.round(center[1])],[Math.floor(center[0]),Math.floor(center[1])],[Math.ceil(center[0]),Math.ceil(center[1])]];
        const hit=candidates.find(([x,y])=>owns(c.getZr().handler.findHover(x,y).target))||null,t=m.getComponent('tooltip').get('formatter');
        return {count:d.count(),shape:visible.shape,hitShape:hitTarget?.shape||null,bounds:r,center,integerHit:hit,raw:item.sourceRow,display:item.value,tooltip:typeof t==='function'?t({data:item}):null,xType:m.getComponent('xAxis').get('type'),xName:m.getComponent('xAxis').get('name'),yName:m.getComponent('yAxis').get('name'),innerY:[2.5,6.5].map(v=>c.convertToPixel({yAxisIndex:0},v)),axisTicks:['xAxis','yAxis'].map(key=>{const a=m.getComponent(key),fmt=a.get('axisLabel.formatter');return a.axis.scale.getTicks().map(t=>({value:t.value,label:typeof fmt==='function'?fmt(t.value):String(t.value)}));}),axisExtents:[m.getComponent('xAxis').axis.scale.getExtent(),m.getComponent('yAxis').axis.scale.getExtent()]};
       }}return null;}""")


def density_checks(review,page,url,client,only=None):
    variants=[('constant-1e16',1e16,False),('constant-1e308',1e308,False),('both-MAX',sys.float_info.max,True),('constant-time','2026-01-01T00:00:00+00:00',False)]
    evidence={}
    for key,x,both in variants:
        if only and key not in only:continue
        dataset=review.upload(client,f'R05 density {key}.csv',csv_bytes(('numeric_x','numeric_y','cohort'),[(x,sys.float_info.max if both else i,'All') for i in range(10)]))
        config={'kind':'density2d','title':f'Observed density {key}','x':'numeric_x','y':'numeric_y','bins':10}
        body=api_chart(client,dataset,config)
        assert body['density2d']['valid_rows']==10 and body['density2d']['excluded_rows']==0
        assert 'x' in body['density2d']['constant_axes']
        assert all(row['x']==row['x_end'] for row in body['data'])
        if both:assert len(body['data'])==1 and body['data'][0]['value']==10 and body['data'][0]['y']==body['data'][0]['y_end']
        widgets=[{'id':'density','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,
            'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},'config':config},
            {'id':'matches','kind':'chart','datasetId':dataset,'placed':True,'showTitle':False,
             'layout':{'x':420,'y':0,'w':400,'h':300,'z':2},'config':{'kind':'bar','title':'Original matching rows','x':'cohort','y':'numeric_y','aggregation':'count'}}]
        board='reassessment-density-'+key
        client.put('/api/dashboards/'+board,json={'name':f'Constant coordinate density: {key}','widgets':widgets}).raise_for_status()
        page.goto(url+'/?board='+board);page.get_by_label('The whole widget.',exact=True).click()
        widget=page.locator('[data-widget-id="density"]');canvas=widget.locator('canvas').first
        expect(canvas).to_be_visible(timeout=30000);physical_canvas(page,widget)
        grid=assert_grid(canvas);state=cell_state(canvas)
        assert state and all(math.isfinite(v) for pair in state['axisExtents'] for v in pair),state
        assert all(math.isfinite(state['shape'][field]) for field in ('x','y','width','height')) and state['shape']['width']>=1 and state['shape']['height']>=1,state
        assert state['hitShape'] and state['hitShape']['width']==6,state
        assert state['shape']['width']==1
        assert state['hitShape']['height']==(6 if both else state['shape']['height'])
        assert 'Constant value' in state['xName'] and 'Count:' in state['tooltip'],state
        if key=='constant-time':assert state['xType']=='time' and state['raw']['x']==body['data'][0]['x']
        if both:
            assert 'Constant value' in state['yName']
            assert all(len(tick['label'])<=12 for axis in state['axisTicks'] for tick in axis),state['axisTicks']
        evidence[key]={'metadata':body['density2d'],'physical_grid':grid,'rendered':state}
        review.report['constant_density2d']=evidence
        box=canvas.bounding_box();px,py=state['integerHit'] or state['center'];page.mouse.move(box['x']+px,box['y']+py)
        tooltip=widget.locator('.chart-canvas').get_by_text(re.compile(r'Count:\s*'+str(state['raw']['value'])+r'\b'))
        expect(tooltip).to_be_visible(timeout=10000)
        pointer_events=tooltip.evaluate('(e)=>getComputedStyle(e).pointerEvents')
        assert pointer_events=='none',pointer_events
        evidence[key]['visible_tooltip']={'text':tooltip.inner_text(),'pointer_events':pointer_events,'bounds':tooltip.bounding_box()}
        review.capture(page,f'17-density-{key}-native-cell.png')
        # Capture scrolls the document to its origin; use current viewport coordinates.
        box=canvas.bounding_box();after_capture=cell_state(canvas)
        evidence[key]['after_capture']=after_capture
        evidence[key]['canvas_bounds_after_capture']=box
        px,py=after_capture['integerHit'] or after_capture['center']
        expect(tooltip).to_be_visible()
        evidence[key]['click_events']=[]
        def observe(message,key=key):
            if message.text.startswith('qa-density-event:'):
                evidence[key].setdefault('click_events',[]).append(json.loads(message.text.split(':',1)[1]))
        page.on('console',observe)
        canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e){const log=o=>console.info('qa-density-event:'+JSON.stringify(o)),describe=t=>{const a=[];for(let p=t;p&&a.length<5;p=p.parent)a.push({name:p.name,type:p.type,silent:p.silent});return a;};node.addEventListener('click',event=>log({kind:'dom',client:[event.clientX,event.clientY],offset:[event.offsetX,event.offsetY],box:e.getBoundingClientRect().toJSON()}),true);c.getZr().on('click',event=>log({kind:'zrender',offset:[event.offsetX,event.offsetY],target:describe(event.target),hover:describe(c.getZr().handler.findHover(event.offsetX,event.offsetY).target)}));c.on('click',event=>log({kind:'chart',component:event.componentType,dataIndex:event.dataIndex,selection:event.data?.linkedSelection,data:event.data?.sourceRow}));return;}}}""")
        with page.expect_response(lambda response:response.request.method=='POST' and '/chart' in response.url and response.request.post_data_json.get('kind')=='bar' and len(response.request.post_data_json.get('cross_filters',[]))==2) as clicked:
            page.mouse.click(box['x']+px,box['y']+py)
        expected=10 if both else 1
        assert clicked.value.ok and clicked.value.json()['source_rows']==expected,(key,clicked.value.json())
        conditions=clicked.value.request.post_data_json['cross_filters'];constant=next(c for c in conditions if c['column']=='numeric_x')
        assert constant['lower']==constant['upper']==state['raw']['x'] and constant.get('upper_inclusive') is True,constant
        widget.get_by_role('button',name='Select chart range',exact=True).click()
        current=cell_state(canvas);box=canvas.bounding_box();px,py=current['center']
        start_y,end_y=(py-12,py+12) if both else (current['innerY'][1],current['innerY'][0])
        with page.expect_response(lambda response:response.request.method=='POST' and '/chart' in response.url and response.request.post_data_json.get('kind')=='bar' and len(response.request.post_data_json.get('cross_filters',[]))==2) as brushed:
            page.mouse.move(box['x']+px-12,box['y']+start_y);page.mouse.down()
            page.mouse.move(box['x']+px+12,box['y']+end_y,steps=12);page.mouse.up()
        expected=10 if both else 4
        assert brushed.value.ok and brushed.value.json()['source_rows']==expected,(key,brushed.value.request.post_data_json,brushed.value.json())
        raw=brushed.value.request.post_data_json['cross_filters']
        assert all(all(math.isfinite(c[bound]) for bound in ('lower','upper')) for c in raw)
        if key=='constant-1e308':assert next(c for c in raw if c['column']=='numeric_x')['lower']>1e307
        if both:assert all(c['upper']==sys.float_info.max for c in raw),raw
        evidence[key].update({'native_click':conditions,'click_rows':10 if both else 1,'raw_brush':raw,'brush_rows':expected,'post_selection_grid':assert_grid(canvas)})
        review.capture(page,f'17b-density-{key}-original-membership.png')
        review.check(f'Density {key}: actual400px finite constant-coordinate strip/cell retains raw bin equality; native click matches{10 if both else 1}, inverse brush matches{expected}, and count/constant axis meaning is explicit')
        page.remove_listener('console',observe)
    review.report['constant_density2d']=evidence


def density_remaining(review,page,url,client):
    density_checks(review,page,url,client,only={'both-MAX','constant-time'})


def density_max_probe(review,page,url,client):
    density_checks(review,page,url,client,only={'both-MAX'})
