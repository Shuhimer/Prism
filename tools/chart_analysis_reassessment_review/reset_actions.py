"""R05 copy-only actions: actual keyboard behavior, preserved scope and objects."""
import re
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import forest,classification
from .helpers import open_chart,open_analysis,execute_analysis,no_refit


def keyboard_click(page,button):
    expect(button).to_be_visible();button.focus();page.keyboard.press('Enter')


def chart_values(page):
    labels=('Estimate label','Supplied estimate','Supplied lower bound','Supplied upper bound','Reference annotation')
    return {label:page.get_by_role('combobox',name=label,exact=True).input_value() for label in labels}


def reset_checks(review,page,url,client):
    name='R05 preserved reported-interval choices.csv';review.upload(client,name,forest())
    open_chart(page,url,name,'Reported estimates with intervals')
    for label,value in [('Estimate label','study'),('Supplied estimate','estimate'),('Supplied lower bound','lower'),('Supplied upper bound','upper')]:select_value(page.get_by_role('combobox',name=label,exact=True),value)
    select_value(page.get_by_role('combobox',name='Reference annotation',exact=True),'1')
    title=page.get_by_role('textbox',name='Chart title',exact=True);title.fill('Preserved interval audit')
    gallery=page.locator('.chart-gallery');query=gallery.get_by_role('searchbox',name='Search chart types',exact=True)
    query.fill('');full=gallery.locator('.chart-gallery-grid button').count();assert full>10
    chart_count=full
    before=chart_values(page)
    gallery.locator('.chart-gallery-categories button').nth(1).click();query.fill('no matching purpose reset fixture')
    expect(gallery.locator('.chart-gallery-grid button')).to_have_count(0)
    with no_refit(page):keyboard_click(page,gallery.get_by_role('button',name='Reset search and category',exact=True))
    expect(query).to_have_value('');expect(gallery.locator('.chart-gallery-categories button').first).to_have_attribute('aria-pressed','true')
    expect(gallery.locator('.chart-gallery-grid button')).to_have_count(full)
    expect(gallery.locator('.chart-gallery-grid button[aria-pressed="true"]')).to_contain_text('Reported estimates with intervals')
    assert chart_values(page)==before;expect(title).to_have_value('Preserved interval audit')
    review.capture(page,'01-chart-keyboard-reset-preserves-selected-config.png')
    review.check('Keyboard Reset search and category clears chart query/category and restores the full gallery while preserving the selected supplied-interval kind, roles, reference and title')

    name='R05 completed PCA and linked-filter observations.csv';dataset=review.upload(client,name,classification())
    open_analysis(page,url,name,'Clustering & dimension reduction','PCA',('predictor','second'))
    components=page.get_by_role('spinbutton',name='PCA component count',exact=True);components.fill('1')
    identifier,_=execute_analysis(page,client)
    meta=page.locator('.analysis-meta').text_content()
    picker=page.locator('.method-picker');query=picker.locator('.picker-search input');query.fill('')
    full=picker.locator('.picker-options button').count();assert full>1
    picker.locator('.picker-categories button').nth(1).click();query.fill('no matching analysis reset fixture')
    expect(picker.locator('.picker-options button')).to_have_count(0)
    with no_refit(page):
        keyboard_click(page,picker.get_by_role('button',name='Reset search and category',exact=True))
        expect(query).to_have_value('');expect(picker.locator('.picker-categories button').first).to_have_attribute('aria-pressed','true')
        expect(picker.locator('.picker-options button')).to_have_count(full)
        expect(picker.locator('.picker-options button[aria-pressed="true"]')).to_contain_text('PCA')
        expect(components).to_have_value('1')
        for column in ('predictor','second'):expect(page.locator('.feature-selector').get_by_role('checkbox',name=column,exact=True)).to_be_checked()
        expect(page.locator('.analysis-meta')).to_have_text(meta)
        review.capture(page,'02-analysis-keyboard-reset-retains-completed-run.png')
    review.check('Keyboard Reset search and category restores all methods in the current analysis taxonomy while preserving PCA, its two features, component count1 and the completed run without refitting')

    widgets=[{'id':key,'kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
        'layout':{'x':index*460,'y':0,'w':440,'h':340,'z':index+1},
        'config':{'kind':'bar','title':f'{key} original cohort counts','x':'outcome','y':'predictor','aggregation':'count'}}
        for index,key in enumerate(('source','target'))]
    board_id='reassessment-copy-reset'
    client.put('/api/dashboards/'+board_id,json={'name':'Separate clear actions','widgets':widgets}).raise_for_status()
    def stored():return next(board for board in client.get('/api/dashboards').json() if board['id']==board_id)['widgets']
    before=stored()
    with no_refit(page):
        page.goto(url+'/?board='+board_id);page.get_by_label('The whole widget.',exact=True).click()
        source=page.locator('[data-widget-id="source"]');expect(source.locator('canvas').first).to_be_visible(timeout=30000)
        source.get_by_role('button',name=re.compile(r'^(Select items|Choice of item)$')).click()
        with page.expect_response(lambda response:response.request.method=='POST' and '/chart' in response.url and bool(response.request.post_data_json.get('cross_filters'))) as linked:
            source.locator('.widget-selector select').select_option('0')
        assert linked.value.ok and 0<linked.value.json()['source_rows']<240
        expect(page.locator('.filter-chip')).to_have_count(1)
        item=page.locator('.canvas-item').filter(has=source)
        item.locator('.canvas-item-bar').click(position={'x':10,'y':10})
        expect(page.locator('.canvas-geometry')).to_be_visible()
        keyboard_click(page,page.locator('.canvas-geometry').get_by_role('button',name='Clear selection',exact=True))
        expect(page.locator('.canvas-geometry')).to_have_count(0)
        expect(page.locator('.filter-chip')).to_have_count(1)
        expect(page.locator('.canvas-item')).to_have_count(2)
        assert stored()==before
        review.capture(page,'03-canvas-clear-selection-keeps-linked-filter-and-objects.png')
        review.check('Canvas Clear selection closes only geometry selection; the linked filter, both objects and every saved widget setting remain intact')
        item.locator('.canvas-item-bar').click(position={'x':10,'y':10});expect(page.locator('.canvas-geometry')).to_be_visible()
        with page.expect_response(lambda response:response.request.method=='POST' and '/chart' in response.url and response.request.post_data_json.get('kind')=='bar' and not response.request.post_data_json.get('cross_filters')) as cleared:
            keyboard_click(page,page.get_by_role('button',name='Clear linked filters',exact=True))
        assert cleared.value.ok and cleared.value.json()['source_rows']==240
        expect(page.locator('.filter-chip')).to_have_count(0)
        expect(page.locator('.canvas-geometry')).to_be_visible()
        expect(page.locator('.canvas-item')).to_have_count(2)
        assert stored()==before
        review.capture(page,'04-dashboard-clear-linked-filters-keeps-canvas-selection.png')
        review.check('Dashboard Clear linked filters restores the original240-row cohort while retaining the selected canvas object, both objects and all widget settings without refitting')
    review.report['copy_actions']={'translation_values':3,'actual_action_checks':4,'completed_pca_run':identifier,'chart_gallery_count':chart_count,'analysis_taxonomy_count':full,'saved_widgets_unchanged':True}
