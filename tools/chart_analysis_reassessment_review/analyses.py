"""Actual extensions of existing analysis IDs, with independent small references."""
import csv
import io
import json
import math
from playwright.sync_api import expect
from browser_inputs import select_value,select_diagnostic
from .fixtures import welch_groups,classification
from .helpers import open_analysis,execute_analysis,no_refit,features
from .references import welch_family


def contrast_rows(result):
    direct=[row for table in result.get('tables',[]) if table.get('title')=='Welch pairwise contrasts' for row in table['rows']]
    if direct:return direct
    return [row for child in result.get('column_results',[]) if child.get('status')=='succeeded'
        for row in contrast_rows(child['result'])]


def contrast_receipt(result):
    if result.get('welch_contrasts'):return result['welch_contrasts']
    return next(contrast_receipt(child['result']) for child in result['column_results'] if child.get('status')=='succeeded')


def close(actual,expected):
    assert isinstance(actual,(int,float)) and math.isclose(actual,expected,rel_tol=3e-9,abs_tol=2e-11),(actual,expected)


def welch_checks(review,page,url,client):
    name='Reassessment two-feature typed Welch pairs.csv';raw=welch_groups()
    dataset=review.upload(client,name,raw)
    open_analysis(page,url,name,'Statistical tests','Welch ANOVA',('measure','partly_constant'))
    select_value(page.get_by_role('combobox',name='Group column',exact=True),'cohort')
    page.get_by_role('checkbox',name='Pairwise mean contrasts',exact=True).check()
    select_value(page.get_by_role('combobox',name='Confidence level',exact=True),'0.9')
    expect(page.locator('[data-contrast-preflight]')).to_contain_text('6',timeout=30000)
    identifier,result=execute_analysis(page,client)
    receipt=contrast_receipt(result);rows=contrast_rows(result)
    assert receipt['requested_comparisons']==6 and receipt['feature_count']==2
    assert receipt['coverage']=='pointwise' and receipt['confidence_level']==.9
    assert receipt['unavailable_comparisons']==1 and receipt['available_p_values']==5
    assert len(rows)==6
    source=list(csv.DictReader(io.StringIO(raw.decode())))
    columns={feature:{group:[float(row[feature]) for row in source if row['cohort']==group]
        for group in ('A','B','C')} for feature in ('measure','partly_constant')}
    expected=welch_family(columns,('A','B','C'),.9)
    for record in expected:
        row=next(row for row in rows if (row['feature'],row['first_group'],row['second_group'])==
            (record['feature'],record['first'],record['second']))
        reference=record['reference']
        if reference is None:
            assert row['test_status']=='unavailable_zero_variance'
            assert row['p_value'] is None and row['p_value_holm'] is None
        else:
            for field in ('estimate','standard_error','df','statistic','p_value','ci_lower','ci_upper'):
                close(row[field],reference[field])
            close(row['p_value_holm'],record['holm_p_value'])
        assert row['coverage']=='pointwise' and row['confidence_level']==.9
    expect(page.locator('[data-welch-contrasts]').first).to_contain_text('6')
    page.get_by_text('Column details',exact=True).click()
    page.get_by_text('Welch pairwise contrasts',exact=True).click()
    contrast_table=page.locator('.column-result-table').filter(has=page.get_by_text('Welch pairwise contrasts',exact=True))
    expect(contrast_table.get_by_role('grid')).to_have_attribute('aria-rowcount','4')
    review.capture(page,'04-welch-pointwise-contrasts-global-holm-family.png')
    review.check('Opt-in existing Welch produces all6 typed feature×group pairs with requested90% pointwise intervals; independent Welch-t and global Holm references agree, including an unavailable zero-variance pair')
    # Save the actual contrast table, never invent a new analysis or refit on view.
    selected=next(child for child in result.get('column_results',[]) if child.get('column')=='measure')
    table_index=next(i for i,table in enumerate(selected['result']['tables']) if table['title']=='Welch pairwise contrasts')
    widget={'id':'contrasts','kind':'analysis','datasetId':dataset,'runId':identifier,
        'columnIndex':next(i for i,child in enumerate(result['column_results']) if child['column']=='measure'),
        'view':'table','tableIndex':table_index,'placed':True,'showTitle':True,
        'layout':{'x':0,'y':0,'w':1200,'h':500,'z':1},
        'config':{'kind':'bar','title':'Pointwise Welch comparisons; global family6','x':'cohort','y':'measure'}}
    client.put('/api/dashboards/reassessment-contrasts',json={'name':'Existing Welch contrast artifact','widgets':[widget]}).raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=reassessment-contrasts');page.get_by_role('button',name='View report',exact=True).click()
        saved=page.locator('[data-widget-id="contrasts"]')
        expect(saved.get_by_role('grid')).to_be_visible(timeout=30000)
        expect(saved).to_contain_text('A')
        review.capture(page,'05-saved-welch-selected-pairwise-table.png')
    review.check('The completed Welch run restores its selected contrast table without refitting or changing the parent6-comparison Holm family')
    review.report['welch_contrasts']={'family':receipt,'independent_reference':expected}


def positive_class_checks(review,page,url,client):
    name='Reassessment explicit event orientation.csv'
    dataset=review.upload(client,name,classification())
    open_analysis(page,url,name,'Regression & classification','Logistic classification',())
    select_value(page.get_by_role('combobox',name='Category to predict',exact=True),'outcome')
    features(page,('predictor','second'))
    positive=page.get_by_role('combobox',name='Positive class',exact=True)
    expect(page.locator('[data-positive-class]')).to_contain_text('no_event',timeout=30000)
    _,automatic=execute_analysis(page,client)
    assert automatic['classification']['positive_class']=='no_event'
    assert automatic['classification']['positive_class_source']=='legacy_class_order'
    diagnostic=page.get_by_role('group',name='Diagnostic view',exact=True)
    expect(diagnostic.locator('[aria-pressed=true]')).to_have_text('Original result')
    with no_refit(page):
        for key in ('reliability','precision_recall','roc'):
            select_diagnostic(diagnostic,key)
            expect(page.locator(f'[data-diagnostic-receipt="{key}"]').first).to_contain_text('no_event')
        select_diagnostic(diagnostic,'__original_result__')
        expect(diagnostic.locator('[aria-pressed=true]')).to_have_text('Original result')
    with page.expect_response(lambda response:response.request.method=='POST'
            and response.url.split('?',1)[0].endswith('/analysis/validate')
            and response.request.post_data_json.get('classification_positive_class')=='event') as validated:
        select_value(positive,json.dumps('event'))
    validation=validated.value.json()
    assert validated.value.ok and validation['valid'] is True
    assert {row['label'] for row in validation['class_levels']}=={'event','no_event'}
    assert sum(row['count'] for row in validation['class_levels'])==240
    expect(page.locator('[data-positive-class]')).to_contain_text('event')
    identifier,explicit=execute_analysis(page,client)
    assert explicit['classification']['positive_class']=='event'
    assert explicit['classification']['positive_class_source']=='explicit'
    assert explicit['classification']['probability_column']==0
    for key in ('train_rows','test_rows','seed','split'):
        if key in automatic.get('evaluation',{}):assert automatic['evaluation'][key]==explicit['evaluation'][key]
    for metric in ('Accuracy','Balanced accuracy','Macro F1','Log loss'):
        before=next(row['value'] for row in automatic['metrics'] if row['label']==metric)
        after=next(row['value'] for row in explicit['metrics'] if row['label']==metric)
        close(after,before)
    assert automatic['tables'][0]==explicit['tables'][0]
    for key in ('reliability','precision_recall','roc'):
        assert explicit['diagnostics'][key]['receipt']['positive_class']=='event'
    review.capture(page,'06-explicit-positive-class-and-recorded-orientation.png')
    review.check('Actual selected-cohort class counts populate the explicit event selector; selecting event changes probability/diagnostic orientation while fixed-seed holdout, confusion counts and orientation-invariant model metrics remain unchanged')
    widget={'id':'event-roc','kind':'analysis','datasetId':dataset,'runId':identifier,
        'diagnosticKey':'roc','view':'plot','placed':True,'showTitle':True,
        'layout':{'x':0,'y':0,'w':600,'h':420,'z':1},
        'config':{'kind':'bar','title':'Recorded positive event ROC','x':'predictor','y':'second'}}
    client.put('/api/dashboards/reassessment-event',json={'name':'Explicit event diagnostic','widgets':[widget]}).raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=reassessment-event');page.get_by_role('button',name='View report',exact=True).click()
        saved=page.locator('[data-widget-id="event-roc"]')
        expect(saved.locator('[data-diagnostic-receipt="roc"]')).to_contain_text('Positive class: event',timeout=30000)
        expect(saved.locator('canvas').first).to_be_visible(timeout=30000)
        review.capture(page,'07-saved-explicit-event-diagnostic.png')
    review.check('A selected ROC artifact restores the recorded explicit positive event from its completed run without refitting or reverting to legacy class order')
    review.report['positive_class']={'run_id':identifier,'classification':explicit['classification'],
        'preflight_class_levels':validation['class_levels'],'evaluation':explicit.get('evaluation')}
