"""Production Gantt display zoom must retain spanning native intervals."""
from datetime import datetime,timedelta,timezone
from playwright.sync_api import expect
from browser_inputs import select_value
from browser_navigation import navigation_item

DIAGNOSTICS="""node=>{
 const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
 for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
  const chart=hook.memoizedState?.current;if(!chart||typeof chart.getModel!=='function'||chart.getDom()!==el)continue;
  const model=chart.getModel(),series=model.getSeries(),zoom=model.findComponents({mainType:'dataZoom'}).find(z=>z.id==='gantt-time-slider');
  if(!zoom)return null;
  const view=chart.getViewOfComponentModel(zoom),handles=view._displayables.handles.map(handle=>{const rect=handle.getBoundingRect().clone();rect.applyTransform(handle.getComputedTransform());return {x:rect.x+rect.width/2,y:rect.y+rect.height/2}});
  const counts=series.map(s=>({raw:s.getRawData().count(),visible:s.getData().count()}));
  let spanning=null;
  for(const s of series){const d=s.getData();for(let i=0;i<d.count();i++){const row=d.getRawDataItem(i)?.ganttRow;if(row?.label==='Spanning native interval'){const element=d.getItemGraphicEl(i);spanning={row,shape:element?.shape,type:element?.type};}}}
  const rect=model.getComponent('grid').coordinateSystem.getRect();
  return {raw:counts.reduce((n,c)=>n+c.raw,0),visible:counts.reduce((n,c)=>n+c.visible,0),handles,zoom:{start:zoom.option.start,end:zoom.option.end,filterMode:zoom.option.filterMode},grid:{x:rect.x,y:rect.y,width:rect.width,height:rect.height},spanning};
 }
 return null;
}"""


def viewport_checks(review,page,url,client):
    start=datetime(2024,1,1,tzinfo=timezone.utc)
    lines=['start,end,task,resource']
    for index in range(2000):
        a=start+timedelta(minutes=index);b=a+timedelta(minutes=30);label=f'Task {index+1}'
        if index==0:a=start-timedelta(hours=1);b=start+timedelta(hours=40);label='Spanning native interval'
        lines.append(f'{a.isoformat()},{b.isoformat()},{label},Team {index%3}')
    name='C09 full interval viewport overlap.csv'
    dataset=review.upload(client,name,('\n'.join(lines)+'\n').encode())
    config={'kind':'gantt','title':'Display-only task time zoom','x':'start','y':'end','group':'task','resource':'resource'}
    response=client.post(f'/api/datasets/{dataset}/chart',json=config);response.raise_for_status()
    original=response.json();assert len(original['data'])==2000
    long=next(row for row in original['data'] if row['label']=='Spanning native interval')
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click();navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill('gantt');page.locator('.chart-gallery-grid button').click()
    for label,value in [('Start time','start'),('End time','end'),('Task label','task'),('Resource column (optional)','resource')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    canvas=page.locator('.chart-preview canvas').first;expect(canvas).to_be_visible(timeout=30000)
    page.wait_for_load_state('networkidle');before=canvas.evaluate(DIAGNOSTICS)
    assert before and before['raw']==2000 and before['visible']==20,before
    rectangle=canvas.bounding_box();left,right=before['handles'];width=right['x']-left['x']
    requests=[]
    def requested(request):
        if request.method=='POST' and '/chart' in request.url:requests.append(request.url)
    page.on('request',requested)
    # Real pointer drags on the slider handles, not a test dispatchAction.
    page.mouse.move(rectangle['x']+right['x'],rectangle['y']+right['y']);page.mouse.down()
    page.mouse.move(rectangle['x']+left['x']+width*.4,rectangle['y']+right['y'],steps=12);page.mouse.up()
    page.wait_for_timeout(150)
    middle=canvas.evaluate(DIAGNOSTICS);handle=middle['handles'][0]
    page.mouse.move(rectangle['x']+handle['x'],rectangle['y']+handle['y']);page.mouse.down()
    page.mouse.move(rectangle['x']+left['x']+width*.2,rectangle['y']+handle['y'],steps=12);page.mouse.up()
    page.wait_for_timeout(350)
    after=canvas.evaluate(DIAGNOSTICS)
    page.remove_listener('request',requested)
    assert after['raw']==2000 and after['visible']==1,after
    assert 5<after['zoom']['start']<after['zoom']['end']<95 and after['zoom']['filterMode']=='weakFilter',after
    span=after['spanning'];assert span and span['type']=='rect',span
    assert span['row']['start_native']==long['start_native'] and span['row']['end_native']==long['end_native']
    assert abs(span['shape']['x']-after['grid']['x'])<1 and abs(span['shape']['width']-after['grid']['width'])<1,after
    assert not requests,requests
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','2001')
    review.report['gantt_time_viewport']={'before':before,'after':after,'source_chart_requests_during_zoom':requests}
    review.capture(page,'07-gantt-x-viewport-spanning-interval-preserved.png')
    review.check('Real Gantt X-slider drags retain all2000 native rows and the interval spanning both window ends; its rectangle is clipped to the full visible grid without issuing a source/filter request')
