"""R05 existing PCA metric label across the same completed artifact."""
from playwright.sync_api import expect
from .fixtures import classification
from .helpers import open_analysis,execute_analysis,no_refit


LABEL='PC1 explained variance ratio'


def metric(scope):
    return scope.locator('.analysis-metrics > div').filter(has_text=LABEL)


def pca_label_checks(review,page,url,client):
    name='R05 unchanged PCA ratio observations.csv';dataset=review.upload(client,name,classification())
    open_analysis(page,url,name,'Clustering & dimension reduction','PCA',('predictor','second'))
    page.get_by_role('spinbutton',name='PCA component count',exact=True).fill('1')
    identifier,result=execute_analysis(page,client)
    raw=next(row for row in result['metrics'] if row['label']=='PC1 설명 분산')
    assert 0<raw['value']<=1
    card=metric(page);expect(card).to_have_count(1);display=card.locator('strong').inner_text()
    review.capture(page,'18-pca-workbench-explained-variance-ratio.png')
    widget={'id':'pca-ratio','kind':'analysis','datasetId':dataset,'runId':identifier,'view':'summary',
        'placed':True,'showTitle':True,'layout':{'x':0,'y':0,'w':600,'h':360,'z':1},
        'config':{'kind':'bar','title':'Recorded PCA explained variance ratio','x':'predictor','y':'second'}}
    client.put('/api/dashboards/reassessment-pca-label',json={'name':'PCA ratio from one completed run','widgets':[widget]}).raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=reassessment-pca-label')
        saved=page.locator('[data-widget-id="pca-ratio"]')
        expect(metric(saved).locator('strong')).to_have_text(display,timeout=30000)
        saved.get_by_role('button',name='Edit saved analysis view',exact=True).click()
        dialog=page.get_by_role('dialog',name='Edit saved analysis view',exact=True)
        expect(metric(dialog).locator('strong')).to_have_text(display)
        assert float(metric(dialog).locator('strong').get_attribute('title'))==raw['value']
        review.capture(page,'18b-pca-popup-same-recorded-ratio.png')
        dialog.get_by_role('button',name='Save selected analysis view',exact=True).click()
        expect(dialog).to_have_count(0)
        page.get_by_role('button',name='View report',exact=True).click()
        expect(page.locator('.report-heading')).to_be_visible(timeout=30000)
        expect(metric(saved).locator('strong')).to_have_text(display,timeout=30000)
        page.wait_for_load_state('networkidle')
        review.capture(page,'18c-pca-read-only-same-recorded-ratio.png')
    record=client.get('/api/analysis-runs/'+identifier);record.raise_for_status()
    assert next(row for row in record.json()['result']['metrics'] if row['label']==raw['label'])==raw
    review.report['pca_ratio_label']={'completed_run':identifier,'backend_metric':raw,'display_label':LABEL,'display_value':display,'no_refit':True,'public_scope':'Root/mining independent public projection evidence; this browser case covers private saved/read-only/edit artifacts.'}
    review.check('One completed PCA run keeps its original ratio value/backend metric label while workbench, saved summary, read-only report and edit popup display PC1 explained variance ratio without refitting')
