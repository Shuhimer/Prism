"""Real pointer/keyboard context menus and dashboard brushing against disposable API."""
import argparse,os,shutil,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp');parser.add_argument('--dashboard-only',action='store_true');args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/en.json').read_text())
    def navigation(table):
        if table.locator('.virtual-table-navigation').count()==0:
            table.hover();table.get_by_role('button',name=labels['행 이동'],exact=True).click()
        return table.locator('.virtual-table-navigation')
    page=browser.new_page(viewport={'width':1600,'height':1100},locale='en-US');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='en',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    response=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Interactions.csv','mimeType':'text/csv','buffer':('group,x,y,date,lat\n'+''.join(f'{"ABC"[i%3]},{i+1},{(i+1)*2},2026-10-{i%30+1:02d},{(i+1)*.5}\n' for i in range(90))).encode()}})
    assert response.ok,response.text();dataset=response.json()['id']
    config=dict(kind='bar',x='group',y='y',title='Category sales',aggregation='sum',color='#6c5ce7',bins=10,filter_column='',filter_value='',filter_op='contains',group='',size='')
    saved_population=[dict(column='group',operator='in',values=['A','B','C'])]
    widgets=[dict(id='bar',datasetId=dataset,kind='chart',config=config,placed=True,wide=False,layout=dict(x=0,y=0,w=550,h=420,z=1)),dict(id='table',datasetId=dataset,kind='table',config=dict(config,title='Linked rows',cross_filters=saved_population),tableColumns=['group','x','y'],placed=True,wide=False,layout=dict(x=570,y=0,w=550,h=420,z=2)),dict(id='scatter',datasetId=dataset,kind='chart',config=dict(config,kind='scatter',x='x',title='Raw points'),placed=True,wide=False,layout=dict(x=0,y=440,w=550,h=420,z=3))]
    response=page.request.put(args.url+'/api/dashboards/interactions',data={'name':'Interaction review','widgets':widgets});assert response.ok,response.text()
    if not args.dashboard_only:
        page.goto(args.url.rstrip('/')+'/?view=work');page.locator('#library-data-tab').click()
        row=page.locator('.dataset-list button').filter(has_text='Interactions.csv');row.click(button='right')
        menu=page.get_by_role('menu');expect(menu.get_by_role('menuitem',name='Explore data',exact=True)).to_be_visible()
        menu.get_by_role('menuitem',name='Explore data',exact=True).click()
        table=page.locator('.dataset-viewport');cell=table.get_by_role('gridcell').first;expect(cell).to_have_text('A',timeout=15000)
        cell.click(button='right');page.get_by_role('menuitem',name='Filter to this value',exact=True).click()
        expect(navigation(table)).to_contain_text('30',timeout=15000)
        header=table.get_by_role('columnheader').filter(has=page.get_by_role('button',name='Sort by x',exact=True));header.click(button='right')
        page.get_by_role('menuitem',name='Descending',exact=True).click()
        expect(table.get_by_role('row').nth(1).get_by_role('gridcell').nth(1)).to_have_text('88',timeout=15000)
        header.click(button='right');page.get_by_role('menuitem',name='Reset table view',exact=True).click()
        expect(navigation(table)).to_contain_text('90',timeout=15000)
        cell.focus();cell.press('Shift+F10');expect(page.get_by_role('menu')).to_be_visible();page.keyboard.press('End');expect(page.get_by_role('menuitem',name='Copy column name',exact=True)).to_be_focused();page.keyboard.press('Escape');expect(cell).to_be_focused()
        # Clipboard HTTP fallback, not merely checking that the button exists.
        page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});window.copied='';document.execCommand=(cmd)=>{window.copied=document.activeElement.value;return cmd==='copy'}")
        cell.click(button='right');page.get_by_role('menuitem',name='Copy cell value',exact=True).click();assert page.evaluate('window.copied')=='A'
        page.set_viewport_size({'width':390,'height':500});cell.scroll_into_view_if_needed();page.wait_for_timeout(200);cell.dispatch_event('contextmenu',{'clientX':385,'clientY':490,'bubbles':True})
        menu=page.get_by_role('menu');menu.evaluate('(n)=>n.scrollTop=n.scrollHeight');expect(menu).to_be_visible()
        bounds=menu.bounding_box();assert bounds['x']>=0 and bounds['y']>=0 and bounds['x']+bounds['width']<=391 and bounds['y']+bounds['height']<=501
        page.keyboard.press('Escape');page.set_viewport_size({'width':1600,'height':1100})
    page.goto(args.url+'?board=interactions');bar=page.locator('[data-widget-id="bar"]');expect(bar.locator('.chart-canvas')).to_be_visible(timeout=15000)
    # Copy is a new persisted object, not shared mutable config.
    bar.locator('h3').click(button='right');page.get_by_role('menuitem',name='Duplicate widget',exact=True).click()
    expect(page.locator('.canvas-item')).to_have_count(4)
    duplicate=page.locator('.canvas-item.selected');duplicate.click(button='right');page.get_by_role('menuitem',name='Delete widget',exact=True).click()
    expect(page.locator('.canvas-item')).to_have_count(3)
    table=page.locator('[data-widget-id="table"]');expect(navigation(table)).to_contain_text('90',timeout=15000)
    bar.get_by_role('button',name='Select chart range',exact=True).click()
    chart=bar.locator('.chart-canvas');box=chart.bounding_box()
    # Compact grid: left=60 right=24, select first two category centers.
    left=box['x']+60;right=box['x']+box['width']-24;width=right-left
    page.mouse.move(left+width*.03,box['y']+50);page.mouse.down();page.mouse.move(left+width*.65,box['y']+150,steps=15);page.mouse.up()
    expect(page.locator('.filter-chip')).to_have_count(1,timeout=10000)
    expect(navigation(table)).to_contain_text('60',timeout=15000)
    page.screenshot(path=str(out/'dashboard-brush-review.png'))
    page.locator('.filter-chip').click();expect(navigation(table)).to_contain_text('90',timeout=15000)
    undo=page.get_by_role('button',name='Undo linked filter change',exact=True);expect(undo).to_be_visible();undo.click()
    expect(page.locator('.filter-chip')).to_have_count(1);expect(navigation(table)).to_contain_text('60',timeout=15000)
    expect(page.get_by_role('button',name='Redo linked filter change',exact=True)).to_be_visible()
    undo.click();expect(page.locator('.filter-chip')).to_have_count(0)
    redo=page.get_by_role('button',name='Redo linked filter change',exact=True)
    redo.click();expect(navigation(table)).to_contain_text('60',timeout=15000)
    redo.click();expect(navigation(table)).to_contain_text('90',timeout=15000)
    # Turn brush off, then use the chart's normal point/bar click.
    bar.get_by_role('button',name='Select chart range',exact=True).click();expect(bar.get_by_role('button',name='Select chart range',exact=True)).to_have_attribute('aria-pressed','false');page.wait_for_timeout(200);box=chart.bounding_box()
    expect(page.locator('.canvas-geometry')).to_have_count(0);page.screenshot(path=str(out/'before-point-click.png'));chart.click(position={'x':60+(box['width']-84)/6,'y':box['height']*.5});page.screenshot(path=str(out/'after-point-click.png'))
    expect(page.locator('.filter-chip')).to_have_count(1,timeout=10000)
    expect(navigation(table)).to_contain_text('30',timeout=15000);expect(page.locator('.canvas-geometry')).to_have_count(0);page.mouse.move(0,0);page.wait_for_timeout(200);page.screenshot(path=str(out/'point-filtered-settled.png'))
    page.locator('.filter-chip').click()
    expect(navigation(table)).to_contain_text('90',timeout=15000)
    undo=page.get_by_role('button',name='Undo linked filter change',exact=True);expect(undo).to_be_visible();undo.click()
    expect(page.locator('.filter-chip')).to_have_count(1);expect(navigation(table)).to_contain_text('30',timeout=15000)
    expect(page.get_by_role('button',name='Redo linked filter change',exact=True)).to_be_visible()
    page.locator('.filter-chip').click()
    # Table selection flows back to charts through the same cross-filter state.
    expect(navigation(table)).to_contain_text('90',timeout=15000);expect(table.get_by_role('gridcell').first).to_have_text('A');table.get_by_role('gridcell').first.click();expect(page.locator('.filter-chip')).to_have_count(1)
    expect(bar.locator('.widget-status')).to_contain_text(json.loads((__import__('pathlib').Path(__file__).resolve().parents[1]/'frontend/src/locales/en.json').read_text())['연동 필터 적용'],timeout=15000)
    page.locator('.filter-chip').click();expect(bar.locator('.chart-canvas')).to_be_visible(timeout=15000);expect(page.locator('[data-widget-id="scatter"] .chart-canvas')).to_be_visible(timeout=15000);bar.locator('h3').click(button='right');page.screenshot(path=str(out/'context-menu-review.png'));page.keyboard.press('Escape')
    # Exercise coordinate orientation, typed time and numeric rectangles with real drags.
    for kind,xcol in [('horizontal','group'),('line','date'),('scatter','x'),('parallel','x'),('scatter_matrix','x'),('geo','x'),('matrix_heatmap','date')]:
        saved=next(b for b in page.request.get(args.url+'/api/dashboards').json() if b['id']=='interactions')
        subject=dict(widgets[0],config=dict(config,kind=kind,x=xcol,y='lat' if kind=='geo' else 'y',group='group' if kind=='matrix_heatmap' else '',dimensions=['x','y'] if kind in ['parallel','scatter_matrix'] else [],title='Subject'))
        response=page.request.put(args.url+'/api/dashboards/interactions',data={'name':'Interaction review','widgets':[subject,widgets[1]],'revision':saved['revision']});assert response.ok,response.text()
        page.reload();bar=page.locator('[data-widget-id="bar"]');chart=bar.locator('.chart-canvas');expect(chart).to_be_visible(timeout=15000)
        expect(navigation(page.locator('[data-widget-id="table"]'))).to_contain_text('90',timeout=15000)
        if kind!='parallel':bar.get_by_role('button',name='Select chart range',exact=True).click()
        expect(chart.locator('canvas').first).to_be_visible();page.wait_for_timeout(250);box=chart.bounding_box();page.screenshot(path=str(out/f'before-brush-{kind}.png'))
        if kind=='horizontal':start=(box['x']+150,box['y']+box['height']*.18);end=(box['x']+200,box['y']+box['height']*.38)
        elif kind=='parallel':
            scale=chart.evaluate('(node)=>node.getBoundingClientRect().width/node.clientWidth');start=(box['x']+80*scale,box['y']+box['height']*.35);end=(box['x']+80*scale,box['y']+box['height']*.65)
        elif kind=='scatter_matrix':start=(box['x']+box['width']*.13,box['y']+box['height']*.58);end=(box['x']+box['width']*.35,box['y']+box['height']*.76)
        elif kind=='geo':start=(box['x']+box['width']*.5,box['y']+box['height']*.15);end=(box['x']+box['width']*.65,box['y']+box['height']*.48)
        else:start=(box['x']+box['width']*.2,box['y']+box['height']*.4);end=(box['x']+box['width']*.6,box['y']+box['height']*.8)
        with page.expect_response(lambda r:'/query' in r.url and r.request.method=='POST' and bool((r.request.post_data_json or {}).get('filters')),timeout=15000) as filtered:
            page.mouse.move(*start);page.mouse.down();page.mouse.move(*end,steps=15);page.mouse.up();page.screenshot(path=str(out/f'after-brush-{kind}.png'))
        body=filtered.value.json();print('Brush',kind,filtered.value.request.post_data_json['filters'],body.get('total_rows'),flush=True);assert 0<body['total_rows']<90,(kind,body)
        conditions=filtered.value.request.post_data_json['filters'];assert conditions[0]['column']==xcol,(kind,conditions)
        if len(conditions)>1:
            expect(page.locator('.filter-chip')).to_have_count(len(conditions))
            xchip=page.locator('.filter-chip[data-filter-condition-index="0"]')
            ychip=page.locator('.filter-chip[data-filter-condition-index="1"]')
            expect(xchip).to_contain_text(f'{conditions[0]["column"]}:');expect(ychip).to_contain_text(f'{conditions[1]["column"]}:')
            with page.expect_response(lambda r:'/query' in r.url and r.request.method=='POST' and len((r.request.post_data_json or {}).get('filters',[]))==1,timeout=15000) as one_condition:
                xchip.click()
            expect(page.locator('.filter-chip')).to_have_count(1)
            expect(page.locator('.filter-chip')).to_contain_text(f'{conditions[1]["column"]}:')
            remaining=one_condition.value.json();assert 0<remaining['total_rows']<90
            undo=page.get_by_role('button',name='Undo linked filter change',exact=True);expect(undo).to_be_visible();undo.click()
            expect(page.locator('.filter-chip')).to_have_count(2)
            with page.expect_response(lambda r:'/query' in r.url and r.request.method=='POST' and len((r.request.post_data_json or {}).get('filters',[]))==1,timeout=15000):
                page.locator('.filter-chip[data-filter-condition-index="0"]').click()
            expect(page.locator('.filter-chip')).to_have_count(1)
            persisted=next(board for board in page.request.get(args.url+'/api/dashboards').json() if board['id']=='interactions')
            assert next(widget for widget in persisted['widgets'] if widget['id']=='table')['config']['cross_filters']==saved_population
            page.locator('.filter-chip').click()
            expect(page.locator('.filter-chip')).to_have_count(0)
            expect(navigation(page.locator('[data-widget-id="table"]'))).to_contain_text('90',timeout=15000)
            undo=page.get_by_role('button',name='Undo linked filter change',exact=True);expect(undo).to_be_visible();undo.click()
            expect(page.locator('.filter-chip')).to_have_count(1)
            expect(page.get_by_role('button',name='Redo linked filter change',exact=True)).to_be_visible()
        else:
            expect(page.locator('.filter-chip')).to_have_count(1)
            page.locator('.filter-chip').click();expect(navigation(page.locator('[data-widget-id="table"]'))).to_contain_text('90',timeout=15000)
    saved=next(b for b in page.request.get(args.url+'/api/dashboards').json() if b['id']=='interactions')
    subject=dict(widgets[0],config=dict(config,kind='radar',title='Radar axes'))
    response=page.request.put(args.url+'/api/dashboards/interactions',data={'name':'Interaction review','widgets':[subject,widgets[1]],'revision':saved['revision']});assert response.ok
    page.reload();chart=page.locator('[data-widget-id="bar"] .chart-canvas');expect(chart).to_be_visible(timeout=15000);page.wait_for_timeout(250)
    box=chart.bounding_box();chart.click(position={'x':box['width']/2,'y':box['height']*.18-21})
    expect(page.locator('.filter-chip')).to_have_count(1,timeout=10000)
    expect(navigation(page.locator('[data-widget-id="table"]'))).to_contain_text('30',timeout=15000)
    page.locator('[data-widget-id="bar"] h3').click(button='right')
    with page.expect_download() as exported:page.get_by_role('menuitem',name='PNG image',exact=True).click()
    assert exported.value.suggested_filename.endswith('.png')
    # UI permission regression; actual server authorization is tested separately.
    def viewer_response(route):
        response=route.fetch();boards=response.json()
        route.fulfill(response=response,json=[dict(board,role='viewer') for board in boards])
    page.route('**/api/dashboards',viewer_response);page.reload()
    expect(page.locator('[data-widget-id="bar"] .chart-canvas')).to_be_visible(timeout=15000)
    page.locator('[data-widget-id="bar"] h3').click(button='right')
    expect(page.get_by_role('menuitem',name='Duplicate widget',exact=True)).to_be_disabled()
    expect(page.get_by_role('menuitem',name='Delete widget',exact=True)).to_be_disabled()
    page.keyboard.press('Escape')
    assert not errors,errors
    browser.close();print('PASS: context navigation, server sort/filter, keyboard/focus, HTTP copy, mobile menu scroll/bounds, widget duplication, real category brush and click, chart/table bidirectional filtering, temporal/matrix/geo/parallel/radar selections, PNG export and viewer restrictions')
