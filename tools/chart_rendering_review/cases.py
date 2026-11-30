"""Themes, redundant resizes, real geometry gestures, complete PNG, warm WebGL."""
from pathlib import Path
from playwright.sync_api import expect
from chart_analysis_followup_review.helpers import physical_canvas
from .probes import snapshot,settle


def dashboard(review,page,url,client,optimized):
    page.goto(url+'/?board=rendering-review')
    expect(page.locator('.canvas-item')).to_have_count(20)
    expect(page.locator('[data-widget-id="chart-0"] canvas').first).to_be_visible()
    page.wait_for_function("document.querySelector('.canvas-item-content[data-chart-deferred=true]')")
    page.wait_for_timeout(500)
    initial=page.evaluate('window.__captureCharts()')
    review.report['initial_chart_instances']=initial
    review.report['initial_paints']=page.evaluate('window.__paints.slice()')
    if optimized:assert 0<initial<20,initial
    page.evaluate('window.__reset()')
    page.get_by_role('button',name='Dark theme',exact=True).click();settle(page)
    theme=snapshot(page);review.report['theme_change']=theme
    if optimized:assert theme['setOption']==initial,(initial,theme)
    page.evaluate("window.__reset();window.dispatchEvent(new Event('prism-theme-change'))")
    settle(page);same=snapshot(page);review.report['unchanged_theme_event']=same
    if optimized:assert same['setOption']==0,same
    page.evaluate('window.__reset();window.__sameResize()');settle(page)
    resize=snapshot(page);review.report['unchanged_resize_burst']=resize
    if optimized:assert resize['resize']==0,resize
    review.capture(page,'01-dashboard-initial.png')
    review.check('Theme and redundant-size renderer call counts recorded on a populated dashboard')
    source=page.locator('[data-widget-id="chart-0"]').first
    physical_canvas(page,source,width=360,height=280)
    bar=page.locator('.canvas-item').filter(has=source).locator('.canvas-item-bar')
    box=bar.bounding_box();start=(box['x']+30,box['y']+10)
    with page.expect_response(lambda r:'/api/dashboards/rendering-review' in r.url and r.request.method=='PUT') as saved:
        page.mouse.move(*start);page.mouse.down();page.mouse.move(start[0]+80,start[1]+60,steps=20);page.mouse.up()
    assert saved.value.ok
    board=next(board for board in client.get('/api/dashboards').json() if board['id']=='rendering-review')
    rect=next(widget['layout'] for widget in board['widgets'] if widget['id']=='chart-0')
    assert abs(rect['x']-80)<=1 and abs(rect['y']-60)<=1,rect
    box=bar.bounding_box();start=(box['x']+30,box['y']+10)
    page.mouse.move(*start);page.mouse.down();page.mouse.move(start[0]+100,start[1]+70,steps=10);page.keyboard.press('Escape');page.mouse.up();settle(page)
    board=next(board for board in client.get('/api/dashboards').json() if board['id']=='rendering-review')
    assert next(widget['layout'] for widget in board['widgets'] if widget['id']=='chart-0')==rect
    review.report['drag_committed_rect']=rect
    review.check('Actual pointer drag saves the final coordinates; Escape restores an uncommitted drag')
    # Export must wake every offscreen chart, not only those visited by the user.
    page.evaluate("""() => {
      window.__exportReady = new Set();
      const capture=()=>document.querySelectorAll('[data-widget-id] .chart-canvas[data-chart-ready="true"] canvas')
        .forEach(canvas=>window.__exportReady.add(canvas.closest('[data-widget-id]').dataset.widgetId));
      window.__exportObserver=new MutationObserver(capture);
      window.__exportObserver.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['data-chart-ready']});
      capture();
    }""")
    page.get_by_role('button',name='Export',exact=True).click()
    with page.expect_download(timeout=60000) as pending:
        page.get_by_role('button',name='Dashboard PNG',exact=True).click()
    download=pending.value;assert download.failure() is None
    image=review.output/'02-full-dashboard.png';download.save_as(image)
    assert image.read_bytes().startswith(b'\x89PNG')
    review.report['exported_chart_instances']=page.evaluate('() => {window.__exportObserver.disconnect();return window.__exportReady.size;}')
    assert review.report['exported_chart_instances']==20
    from PIL import Image,ImageStat
    png=Image.open(image).convert('RGB');bottom=png.crop((0,int(png.height*.8),png.width,png.height))
    assert max(ImageStat.Stat(bottom).stddev)>10
    review.report['export_png_size']=list(png.size)
    review.check('Real PNG download contains all 20 rendered charts including the unvisited bottom rows')


def gpu(review,page,url,optimized):
    print('GPU: opening original-point fixture',flush=True)
    page.goto(url+'/?board=rendering-gpu')
    chart=page.locator('[data-widget-id="points"] .chart-canvas')
    expect(chart).to_have_attribute('data-renderer','webgl')
    page.wait_for_function("document.querySelector('[data-widget-id=points] .chart-canvas').dataset.gpuPoints==='20000'")
    print('GPU: geometry ready',flush=True)
    settle(page);print('GPU: settled',flush=True)
    assert page.evaluate('window.__captureCharts()')==1
    print('GPU: captured',flush=True)
    page.evaluate('() => {window.__gpuChart=[...window.__charts.keys()][0];}')
    before=page.evaluate('({...window.__gl})')
    print('GPU: hover burst',flush=True)
    hover_ms=page.evaluate("() => {const start=performance.now();for(let i=0;i<100;i++)window.__gpuChart.trigger('mouseover',{seriesIndex:0,dataIndex:i});return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(performance.now()-start))));}")
    review.report['hover_burst_next_frame_ms']=hover_ms
    print('GPU: hover dispatched',flush=True)
    settle(page);after=page.evaluate('({...window.__gl})')
    delta={key:after.get(key,0)-before.get(key,0) for key in set(before)|set(after)}
    review.report['warm_hover_webgl_calls']=delta
    if optimized:
        assert delta.get('drawArrays')==1,delta
        assert delta.get('getAttribLocation',0)==0 and delta.get('getUniformLocation',0)==0,delta
        assert delta.get('scissor')==1 and delta.get('bufferData',0)==0,delta
        page.evaluate("() => {window.__gpuChart.trigger('mouseover',{seriesIndex:0,dataIndex:99});window.__gpuChart.trigger('finished');}")
        settle(page)
        repeated=page.evaluate('({...window.__gl})')
        assert repeated.get('drawArrays')==after.get('drawArrays'),(after,repeated)

    assert chart.get_attribute('data-gpu-error')=='0'
    assert chart.get_attribute('data-gpu-points')=='20000'
    review.capture(page,'03-webgl-original-points.png')
    review.check('20,000 original points remain rendered; a 100-event hover burst reuses geometry and shader bindings')


def editing(review,page,url,client,optimized):
    page.goto(url+'/?board=rendering-review')
    source=page.locator('[data-widget-id="chart-0"]').first
    physical_canvas(page,source,width=360,height=280)
    settle(page)
    page.evaluate('window.__captureCharts();window.__reset()')
    source.get_by_role('button',name='Chart Editing',exact=True).click()
    dialog=page.get_by_role('dialog',name='Chart Editing',exact=True)
    dialog.get_by_label('Chart title',exact=True).fill('Updated report heading')
    with page.expect_response(lambda r:'/api/dashboards/rendering-review' in r.url and r.request.method=='PUT') as saved:
        dialog.get_by_role('button',name='Save',exact=True).click()
    assert saved.value.ok
    expect(dialog).to_have_count(0)
    expect(source.get_by_text('Updated report heading',exact=True)).to_be_visible()
    settle(page)
    review.report['title_only_edit']=snapshot(page)
    if optimized:assert review.report['title_only_edit']['setOption']==0,review.report['title_only_edit']
    review.capture(page,'04-title-only-edit.png')
    review.check('A real saved title-only edit updates the heading without resubmitting mounted chart options')
