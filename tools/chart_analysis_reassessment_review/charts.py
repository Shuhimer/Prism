"""Root-selected reported-interval authoring and original-row interaction."""
import re
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import forest,forest_cap
from .helpers import api_chart,open_chart


def forest_config(**updates):
    return {'kind':'forest','title':'Reported effects and supplied limits','x':'study','y':'estimate',
        'lower':'lower','upper':'upper','forest_reference':0,**updates}


def forest_checks(review,page,url,client):
    name='Reassessment reported effects with supplied intervals.csv'
    dataset=review.upload(client,name,forest())
    body=api_chart(client,dataset,forest_config())
    assert len(body['data'])==5 and len(body['selections'])==5
    assert body['forest']['valid_rows']==body['forest']['source_rows']==5
    assert body['forest']['reference_value']==0
    assert len({row['lane'] for row in body['data']})==5
    for reference in (None,1):
        changed=api_chart(client,dataset,forest_config(forest_reference=reference))
        assert changed['forest']['reference_value']==reference
        assert len(changed['data'])==5
    open_chart(page,url,name,'Reported estimates with intervals')
    for label,value in [('Estimate label','study'),('Supplied estimate','estimate'),
            ('Supplied lower bound','lower'),('Supplied upper bound','upper')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    select_value(page.get_by_role('combobox',name='Reference annotation',exact=True),'0')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    expect(page.get_by_label('Aggregation',exact=True)).to_have_count(0)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details).to_contain_text('Outside supplied limits')
    expect(details.get_by_role('grid')).to_have_attribute('aria-rowcount','6')
    review.capture(page,'01-reported-intervals-native-rows-and-reference.png')
    review.check('Five supplied intervals retain duplicate lanes, an estimate outside ordered bounds and a zero-width interval; optional0/1 references annotate without calculating confidence intervals')
    page.wait_for_load_state('networkidle');review.exports(page)
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='Send to dashboard',exact=True).click()
    assert saved.value.ok
    widgets=[{'id':'forest','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
        'layout':{'x':0,'y':0,'w':660,'h':480,'z':1},'config':forest_config()},
        {'id':'matching','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
        'layout':{'x':680,'y':0,'w':620,'h':480,'z':2},'config':{
            'kind':'bar','title':'Matching original rows','x':'study','y':'estimate','aggregation':'count'}}]
    client.put('/api/dashboards/reassessment-forest',json={'name':'Reported interval evidence','widgets':widgets}).raise_for_status()
    page.goto(url+'/?board=reassessment-forest');page.get_by_label('The whole widget.',exact=True).click()
    widget=page.locator('[data-widget-id="forest"]')
    expect(widget.locator('canvas').first).to_be_visible(timeout=30000)
    widget.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector=widget.locator('.widget-selector select');expect(selector.locator('option')).to_have_count(6)
    with page.expect_response(lambda r:r.request.method=='POST' and '/chart' in r.url
            and r.request.post_data_json.get('kind')=='bar'
            and len(r.request.post_data_json.get('cross_filters',[]))==4) as linked:
        selector.select_option(str(next(i for i,row in enumerate(body['data']) if row['label']=='Study A')))
    assert linked.value.ok
    conditions=linked.value.request.post_data_json['cross_filters']
    assert {condition['column'] for condition in conditions}=={'study','estimate','lower','upper'}
    assert all(condition['operator']=='in' for condition in conditions)
    assert linked.value.json()['source_rows']==2
    expect(widget.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
    review.capture(page,'02-reported-interval-native-duplicate-linked-selection.png')
    review.check('Actual authoring export/save/restore works; native label/estimate/bounds membership selects both identical original rows without an interval-overlap brush')
    oversized=review.upload(client,'Reassessment501 valid reported intervals.csv',forest_cap())
    rejected=client.post(f'/api/datasets/{oversized}/chart',json=forest_config())
    assert rejected.status_code==422 and '500' in rejected.text
    review.check('501 valid supplied intervals explain the full500-row cap instead of silently truncating or aggregating')


def forest_numeric_checks(review,page,url,client):
    name='Reassessment forest exact numeric table.csv'
    review.upload(client,name,forest([('A',10,0,1),('B',2,0,1),('C',9007199254740993,0,1),('D',9007199254740992,0,1)]))
    open_chart(page,url,name,'Reported estimates with intervals')
    for label,value in [('Estimate label','study'),('Supplied estimate','estimate'),('Supplied lower bound','lower'),('Supplied upper bound','upper')]:
        select_value(page.get_by_role('combobox',name=label,exact=True),value)
    details=page.locator('.distribution-data');details.locator('summary').click()
    grid=details.get_by_role('grid');expect(grid).to_have_attribute('aria-rowcount','5')
    details.get_by_role('button',name='Sort by Supplied estimate',exact=True).click()
    rows=grid.locator('[role="row"]').filter(has=page.locator('[role="gridcell"]'))
    expect(rows).to_have_count(4)
    values=[rows.nth(i).get_by_role('gridcell').nth(2).inner_text() for i in range(4)]
    assert list(map(int,values))==[2,10,9007199254740992,9007199254740993],values
    details.get_by_role('button',name='Filter Supplied estimate',exact=True).click()
    dialog=page.get_by_role('dialog')
    select_value(dialog.get_by_role('combobox',name='Filter condition',exact=True),'eq')
    dialog.get_by_label('Filter value',exact=True).fill('9007199254740993')
    dialog.get_by_role('button',name='Add filter',exact=True).click()
    page.keyboard.press('Escape')
    expect(grid).to_have_attribute('aria-rowcount','2')
    expect(grid).to_contain_text('9007199254740993')
    review.capture(page,'13-supplied-estimate-exact-numeric-sort-filter.png')
    review.check('Supplied raw numeric estimates sort2before10 and preserve adjacent integers beyond2^53; an exact table equality filter isolates the requested original numeric text')
