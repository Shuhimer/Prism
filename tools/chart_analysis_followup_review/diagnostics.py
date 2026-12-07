"""Same-run diagnostic choice and intentionally selected saved artifacts."""
import copy
import json
import math
import re
from playwright.sync_api import expect
from browser_inputs import select_value,select_diagnostic
from .fixtures import supervised
from .helpers import open_analysis,execute_analysis,no_refit,api_analysis,actual_grid,physical_canvas,wait_render_state

KEYS={'classification':('reliability','precision_recall','roc'),
      'regression':('residual_vs_fitted','residual_distribution','residual_qq')}
NAMES={'reliability':'Probability reliability','precision_recall':'Precision–recall','roc':'ROC curve',
       'residual_vs_fitted':'Residual versus fitted','residual_distribution':'Residual distribution','residual_qq':'Residual Q–Q'}


def state(review):
    if not hasattr(review,'followup_state'):review.followup_state={}
    return review.followup_state


def assert_components(result,kind):
    components=result.get('diagnostics',{})
    assert set(KEYS[kind])<=components.keys(),components.keys()
    for key in KEYS[kind]:
        component=components[key]
        assert component['status']=='available' and component['plot'],(key,component)
        assert not component['plot'].get('selections')
        assert not any('linkedSelection' in point for point in component['plot'].get('data',[]))
        if kind=='classification':assert component['receipt']['source_filtering'] is False
        else:assert component['receipt']['residual_definition']=='actual - prediction'
        assert component.get('evaluation')==next(iter(components.values())).get('evaluation')
        assert not any(field in component for field in ('predictions','probabilities','row_ids','model'))
    if kind=='classification':
        bins=components['reliability']['tables'][0]['rows']
        assert len(bins)==10
        assert sum(row['count'] for row in bins)==components['reliability']['receipt']['evaluation_rows']
        assert components['reliability']['receipt']['positive_class']=='positive'
        assert components['reliability']['receipt']['negative_class']=='negative'
        for key,metric in [('reliability','Brier score'),('precision_recall','Average precision'),('roc','ROC AUC')]:
            value=next(item['value'] for item in components[key]['metrics'] if item['label']==metric)
            assert 0<=value<=1,(key,value)
    else:
        receipts=[components[key]['receipt'] for key in KEYS[kind]]
        assert len({r.get('evaluation_rows',r.get('valid_rows')) for r in receipts})==1,receipts
        histogram=next(table for table in components['residual_distribution']['tables'] if table['title']=='Residual histogram')
        assert sum(row['count'] for row in histogram['rows'])==receipts[0]['valid_rows']
        original_points=(result.get('plot') or {}).get('data',[])
        if len(original_points)==receipts[0]['valid_rows'] and all(isinstance(row,dict) and 'x' in row and 'y' in row for row in original_points):
            residuals=[row['x']-row['y'] for row in original_points]
            expected={'Mean residual':math.fsum(residuals)/len(residuals),'MAE':math.fsum(abs(r) for r in residuals)/len(residuals),'RMSE':math.sqrt(math.fsum(r*r for r in residuals)/len(residuals))}
            for key in KEYS[kind]:
                for metric in components[key]['metrics']:
                    if metric['label'] in expected:assert math.isclose(metric['value'],expected[metric['label']],rel_tol=2e-8,abs_tol=1e-11),(key,metric,expected)


def diagnostic_checks(review,page,url,client,part):
    kinds=('classification','regression') if part=='full' else (part,)
    for kind in kinds:
        name=f'Follow-up {kind} untouched evaluation.csv'
        dataset=review.upload(client,name,supervised())
        method='Logistic classification' if kind=='classification' else 'Ridge regression'
        open_analysis(page,url,name,'Regression & classification',method,('x','z'))
        select_value(page.get_by_role('combobox',name='Category to predict' if kind=='classification' else 'The target variable (Y)',exact=True),'class' if kind=='classification' else 'response')
        unit=page.get_by_role('combobox',name='Observation unit',exact=True)
        select_value(unit,'independent')
        identifier,result=execute_analysis(page,client)
        assert_components(result,kind)
        original={key:copy.deepcopy(result.get(key)) for key in ('plot','metrics','tables','evaluation','diagnostics')}
        picker=page.get_by_role('group',name='Diagnostic view',exact=True)
        expect(picker.locator('[data-diagnostic-key=""]')).to_have_attribute('aria-pressed','true')
        if result.get('plot') and result['plot']['kind'] in ('heatmap','scatter'):
            default_canvas=page.locator('.analysis-results canvas').first;expect(default_canvas).to_be_visible(timeout=30000)
            wait_render_state(default_canvas,lambda item:any(row['type']==result['plot']['kind'] for row in item['series']))
        saved=[]
        with no_refit(page):
            for index,key in enumerate(KEYS[kind]):
                select_diagnostic(picker,key)
                receipt=page.locator(f'[data-diagnostic-receipt="{key}"]')
                expect(receipt).to_be_visible(timeout=30000)
                if kind=='classification' and index==0:
                    context=receipt.locator('.compact-receipt-details').first
                    toggle=context.locator(':scope > summary');toggle.focus();page.keyboard.press('Enter')
                    expect(context).to_have_attribute('open','')
                    expect(receipt).to_contain_text('positive')
                    toggle.focus();page.keyboard.press('Enter');expect(context).not_to_have_attribute('open','')
                canvas=page.locator('.analysis-results canvas').first
                expect(canvas).to_be_visible(timeout=30000)
                if kind=='classification':
                    rendered=wait_render_state(canvas,lambda item:item['x'].get('type')=='value' and item['y'].get('type')=='value' and item['x'].get('min')==0 and item['x'].get('max')==1 and len(item['series'])>=2 and (key!='precision_recall' or any(row.get('step')=='end' for row in item['series'])))
                else:
                    expected_type='scatter' if key in ('residual_vs_fitted','residual_qq') else 'bar'
                    rendered=wait_render_state(canvas,lambda item:any(row['type']==expected_type and row['points']>0 for row in item['series']))
                review.report.setdefault('actual_diagnostic_renderers',{})[key]=rendered
                # Persist each same-run component through the actual UI.
                page.locator('.analysis-result-actions select').select_option('plot')
                with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as stored:
                    page.get_by_role('button',name='Send to dashboard',exact=True).click()
                assert stored.value.ok,stored.value.text()
                widgets=stored.value.request.post_data_json['widgets']
                widget=next(w for w in reversed(widgets) if w.get('kind')=='analysis' and w.get('runId')==identifier and w.get('diagnosticKey')==key)
                saved.append(widget)
                if index==0:
                    table_index=min(1,len(result['diagnostics'][key].get('tables',[]))-1)
                    page.get_by_role('combobox',name=re.compile(r'^Analysis (?:of )?(?:result )?Table\.?$',re.I)).select_option(str(table_index))
                    page.locator('.analysis-result-actions select').select_option('table')
                    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as table_saved:
                        page.get_by_role('button',name='Send to dashboard',exact=True).click()
                    assert table_saved.value.ok,table_saved.value.text()
                    selected=next(w for w in reversed(table_saved.value.request.post_data_json['widgets']) if w.get('runId')==identifier and w.get('diagnosticKey')==key and w.get('view')=='table')
                    assert selected.get('tableIndex',0)==table_index
                if index in (0,2):review.capture(page,f'{"07" if kind=="classification" else "09"}-{key}-same-run-selection.png')
            select_diagnostic(picker,'')
        current=client.get('/api/jobs/'+identifier);current.raise_for_status()
        latest=current.json()['result']['analysis']
        assert {key:latest.get(key) for key in original}==original
        state(review)[kind]={'dataset':dataset,'run':identifier,'result':result,'widgets':saved}
        review.report.setdefault('same_run_diagnostics',{})[kind]={'run_id':identifier,'keys':list(KEYS[kind]),
            'evaluation':result.get('evaluation'),'new_fit_requests_during_switch_and_save':0}
        review.check(f'Three {kind} diagnostics switch and save from one completed evaluation/run without new fitting; canonical diagnosticKey survives every actual dashboard save and the legacy result is unchanged')
        if kind=='classification':
            lines=supervised().decode().splitlines()
            multiple='\n'.join([lines[0],*[row.rsplit(',',1)[0]+f',class{i%3}' for i,row in enumerate(lines[1:])]])+'\n'
            multi_name='Follow-up explicitly unsupported multiclass diagnostics.csv';review.upload(client,multi_name,multiple.encode())
            open_analysis(page,url,multi_name,'Regression & classification','Logistic classification',('x','z'))
            select_value(page.get_by_role('combobox',name='Category to predict',exact=True),'class')
            select_value(page.get_by_role('combobox',name='Observation unit',exact=True),'independent')
            _,multi=execute_analysis(page,client)
            assert all(multi['diagnostics'][key]['status']=='unavailable' and multi['diagnostics'][key]['plot'] is None for key in KEYS['classification'])
            chooser=page.get_by_role('group',name='Diagnostic view',exact=True)
            with no_refit(page):
                select_diagnostic(chooser,'reliability')
                expect(page.locator('.analysis-results [role="alert"]')).to_contain_text(re.compile(r'binary|two recorded classes',re.I))
                review.capture(page,'08-multiclass-diagnostic-explicitly-unavailable.png')
                select_diagnostic(chooser,'')
                expect(page.locator('.analysis-results canvas').first).to_be_visible(timeout=30000)
            review.check('An actual completed three-class fit keeps its original result while binary probability diagnostics explicitly explain unavailability; switching back recovers the stored default without refit or invented one-vs-rest averaging')
        if kind=='regression':native_checks(review,page,url,client)


def native_checks(review,page,url,client):
    legacy_dataset=review.upload(client,'Follow-up native OLS full evaluation before display.csv',supervised(24000))
    legacy_run,legacy=api_analysis(client,legacy_dataset,{'method':'regression','features':['x','z'],'target':'response','observation_unit':'independent'})
    assert_components(legacy,'regression')
    count=legacy['evaluation']['test_rows'] if legacy['evaluation']['evaluation_kind']=='holdout' else legacy['evaluation']['train_rows']
    assert all(component['receipt']['evaluation_rows']==count for component in legacy['diagnostics'].values())
    assert 'sufficient' in str(legacy.get('applied_parameters',{})).lower()
    assert count>len(legacy['plot']['data']),('Full evaluation must exceed the incidental legacy display',count,len(legacy['plot']['data']))
    review.report['native_ols_diagnostics']={'run_id':legacy_run,'evaluation':legacy['evaluation'],
        'evaluation_rows':count,'adapter':legacy.get('applied_parameters')}
    review.check('The actual native OLS sufficient-statistics adapter supplies all three residual views from its full recorded evaluation, distinct from the advanced-model adapter and any bounded legacy scatter display')

def ensure_runs(review,client):
    values=state(review)
    for kind in ('classification','regression'):
        if kind in values:continue
        dataset=review.upload(client,f'Follow-up compact {kind}.csv',supervised())
        config={'method':'logistic_classification' if kind=='classification' else 'regression',
            'features':['x','z'],'target':'class' if kind=='classification' else 'response','observation_unit':'independent',
            'hyperparameters':{'seed':42,'test_size':.25}}
        run,result=api_analysis(client,dataset,config);assert_components(result,kind)
        values[kind]={'dataset':dataset,'run':run,'result':result}
    return values


def compact_checks(review,page,url,client):
    values=ensure_runs(review,client)
    widgets=[]
    for kind in ('classification','regression'):
        for key in KEYS[kind]:
            i=len(widgets);source=values[kind]
            widgets.append({'id':key,'kind':'analysis','datasetId':source['dataset'],'runId':source['run'],
                'diagnosticKey':key,'view':'plot','placed':True,'showTitle':False,
                'layout':{'x':(i%3)*420,'y':(i//3)*320,'w':400,'h':300,'z':i+1},
                'config':{'kind':source['result']['diagnostics'][key]['plot']['kind'],'title':NAMES[key],'x':'x','y':'z'}})
    reply=client.put('/api/dashboards/followup-diagnostic-compact',json={'name':'Six same-run diagnostic artifacts','widgets':widgets})
    reply.raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=followup-diagnostic-compact')
        page.get_by_label('The whole widget.',exact=True).click()
        first_widget=page.locator('[data-widget-id="reliability"]')
        expect(first_widget.locator('canvas').first).to_be_visible(timeout=30000)
        for selected_key,artifact in [('roc','table'),('reliability','plot')]:
            first_widget.hover();first_widget.get_by_role('button',name='Edit saved analysis view',exact=True).click()
            dialog=page.get_by_role('dialog',name='Edit saved analysis view',exact=True)
            select_diagnostic(dialog.get_by_role('group',name='Diagnostic view',exact=True),selected_key)
            select_value(dialog.get_by_role('combobox',name='Saved analysis artifact',exact=True),artifact)
            with page.expect_response(lambda r:r.url.endswith('/api/dashboards/followup-diagnostic-compact') and r.request.method=='PUT') as edited:
                dialog.get_by_role('button',name='Save selected analysis view',exact=True).click()
            assert edited.value.ok,edited.value.text()
            updated=next(w for w in edited.value.request.post_data_json['widgets'] if w['id']=='reliability')
            assert updated['diagnosticKey']==selected_key and updated['view']==artifact and updated['runId']==values['classification']['run']
            expect(dialog).not_to_be_visible()
        review.check('The real saved-analysis popup changes diagnosticKey and plot/table artifact on the authorized completed run, then restores the original choice without fitting')
        page.get_by_role('button',name='View report',exact=True).click()
        expect(page.locator('[data-diagnostic-receipt]')).to_have_count(6,timeout=30000)
        first=page.locator('[data-widget-id="reliability"]');physical_canvas(page,first)
        grids={}
        for widget in widgets:
            container=page.locator(f'[data-widget-id="{widget["id"]}"]')
            expect(container.locator(f'[data-diagnostic-receipt="{widget["id"]}"]')).to_have_count(1)
            canvas=container.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000)
            rect=actual_grid(canvas);assert rect and rect['height']>=100,rect
            grids[widget['id']]=rect
            expect(container.get_by_role('button',name='Select chart range',exact=True)).to_have_count(0)
        review.capture(page,'11-six-diagnostic-artifacts-physical-400px.png')
        page.reload()
        expect(page.locator('[data-diagnostic-receipt]')).to_have_count(6,timeout=30000)
    restored=client.get('/api/dashboards');restored.raise_for_status()
    stored=next(board for board in restored.json() if board['id']=='followup-diagnostic-compact')
    assert {w.get('diagnosticKey') for w in stored['widgets']}=={key for keys in KEYS.values() for key in keys}
    invalid=copy.deepcopy(widgets[0]);invalid.update(diagnosticKey='residual_qq')
    denied=client.put('/api/dashboards/followup-unsupported-diagnostic',json={'name':'Unavailable diagnostic must not fallback','widgets':[invalid]})
    assert denied.status_code==422 and 'diagnostic' in denied.text.lower(),denied.text
    invalid.update(diagnosticKey='reliability',view='table',tableIndex=99)
    denied_table=client.put('/api/dashboards/followup-invalid-diagnostic-table',json={'name':'Wrong selected table must not fallback','widgets':[invalid]})
    assert denied_table.status_code==422 and 'table' in denied_table.text.lower(),denied_table.text
    review.report['physical_diagnostic_grids']=grids
    review.check('Unavailable cross-family diagnostic keys and invalid selected table indices are rejected on the actual completed run rather than falling back to its legacy or sibling artifact')
    review.check('All six selected diagnostic artifacts restore at physical400×300 with useful actual plot grids, one component receipt, persisted diagnosticKey and no refit or derived source-range filters')
