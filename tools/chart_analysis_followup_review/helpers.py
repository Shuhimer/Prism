"""Shared actual-app navigation, validation and same-run evidence helpers."""
import time
from contextlib import contextmanager
from playwright.sync_api import expect
from browser_inputs import select_value
from browser_navigation import navigation_item
from chart_analysis_review.cycle05_ks import features
from chart_analysis_review.runtime import execute_analysis


def open_dataset(page,url,name):
    page.goto(url+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).click()


def open_chart(page,url,name,search):
    open_dataset(page,url,name);navigation_item(page,'Chart builder').click()
    page.get_by_label('Search chart types').fill(search)
    choice=page.locator('.chart-gallery-grid button');expect(choice).to_have_count(1);choice.click()


def open_analysis(page,url,name,category,method,columns):
    open_dataset(page,url,name);navigation_item(page,category).click()
    page.locator('.picker-search input').fill(method)
    choice=page.locator('.picker-options button');expect(choice).to_have_count(1);choice.click()
    features(page,columns)


@contextmanager
def no_refit(page):
    requests=[]
    def record(request):
        if request.method=='POST' and (request.url.split('?',1)[0].endswith('/analysis') or '/jobs' in request.url):
            requests.append({'method':request.method,'url':request.url})
    page.on('request',record)
    try:yield requests
    finally:page.remove_listener('request',record)
    assert not requests,requests


def wait_job(client,identifier,timeout=45):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        reply=client.get('/api/jobs/'+identifier);reply.raise_for_status();job=reply.json()
        assert job['status'] not in ('failed','cancelled'),job
        if job['status']=='succeeded':return job['result']['analysis']
        time.sleep(.1)
    raise AssertionError('Stored analysis did not finish within the review budget.')


def api_analysis(client,dataset,config):
    reply=client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config);reply.raise_for_status()
    identifier=reply.json()['id'];return identifier,wait_job(client,identifier)


def numeric_tables(result):
    return [row for table in result.get('tables',[]) for row in table.get('rows',[])]


def assert_scalar_finite(value):
    import math
    assert isinstance(value,(int,float)) and math.isfinite(value),value


def actual_grid(canvas):
    return canvas.evaluate("""node=>{
      const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
        const chart=hook.memoizedState?.current;
        if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
          const component=chart.getModel().getComponent('grid');
          if(!component?.coordinateSystem)return null;
          const r=component.coordinateSystem.getRect();return {x:r.x,y:r.y,width:r.width,height:r.height};
        }
      }return null;
    }""")


def physical_canvas(page,widget,width=400,height=300):
    stage=page.locator('.canvas-stage');expect(stage).to_be_visible()
    stage.click(button='right',position={'x':stage.bounding_box()['width']-5,'y':5})
    page.get_by_role('menuitem',name='Reset zoom',exact=True).click()
    expect(widget).to_be_visible()
    box=widget.evaluate('(node)=>{const r=node.closest(".canvas-item").getBoundingClientRect();return {width:r.width,height:r.height}}')
    assert abs(box['width']-width)<1 and abs(box['height']-height)<1,box
    return box


def diagnostic_render_state(canvas):
    return canvas.evaluate("""node=>{
      const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
       const chart=hook.memoizedState?.current;if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
        const model=chart.getModel(),x=model.getComponent('xAxis'),y=model.getComponent('yAxis');
        return {x:{type:x?.get('type'),min:x?.get('min'),max:x?.get('max')},y:{type:y?.get('type'),min:y?.get('min'),max:y?.get('max')},
          series:model.getSeries().map(series=>({type:series.subType,name:series.name,points:series.getData().count(),step:series.get('step'),connectNulls:series.get('connectNulls')}))};
       }
      }return null;
    }""")


def wait_render_state(canvas,predicate,timeout=8):
    deadline=time.monotonic()+timeout;last=None
    while time.monotonic()<deadline:
        last=diagnostic_render_state(canvas)
        if last and predicate(last):return last
        time.sleep(.1)
    raise AssertionError(f'Diagnostic renderer did not settle to the selected artifact: {last}')
