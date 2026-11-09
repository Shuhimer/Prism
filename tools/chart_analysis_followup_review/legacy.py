"""R05 layout regression: the unchanged default classifier artifact at400px."""
import copy
from playwright.sync_api import expect
from .fixtures import supervised
from .helpers import api_analysis,no_refit,physical_canvas,actual_grid


CONFUSION_STATE="""node=>{
 const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
 for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
  const chart=hook.memoizedState?.current;if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
   const model=chart.getModel(),x=model.getComponent('xAxis'),y=model.getComponent('yAxis');
   const series=model.getSeries().find(item=>item.subType==='heatmap');if(!series)return null;
   const d=series.getRawData(),cells=[];for(let i=0;i<d.count();i++){const item=d.getRawDataItem(i);cells.push((Array.isArray(item)?item:item.value).slice(0,3));}
   const box=item=>{const r=item.getBoundingRect().clone();const transform=item.getComputedTransform();if(transform)r.applyTransform(transform);return {x:r.x,y:r.y,width:r.width,height:r.height};};
   const texts=chart.getZr().storage.getDisplayList().filter(item=>typeof item.style?.text==='string').map(item=>({text:item.style.text,bounds:box(item)}));
   const scale=model.getComponent('visualMap'),view=scale&&chart.getViewOfComponentModel(scale);
   return {labels_x:x.get('data'),labels_y:y.get('data'),x_name:x.get('name'),y_name:y.get('name'),cells,
     canvas:{width:chart.getWidth(),height:chart.getHeight()},texts,
     scale_bounds:scale?.get('show')!==false&&view?.group?box(view.group):null};
  }
 }return null;
}"""


def legacy_checks(review,page,url,client):
    dataset=review.upload(client,'R05 unchanged default binary classifier.csv',supervised())
    run,result=api_analysis(client,dataset,{'method':'logistic_classification','features':['x','z'],'target':'class','observation_unit':'independent'})
    assert result['plot']['kind']=='heatmap' and not result.get('diagnostic_key')
    original={key:copy.deepcopy(result.get(key)) for key in ('plot','metrics','tables','evaluation','notes','diagnostics')}
    n=result['evaluation']['test_rows'];assert n==100
    assert sum(cell[2] for cell in result['plot']['data'])==n
    widget={'id':'legacy-default','kind':'analysis','datasetId':dataset,'runId':run,'view':'plot','placed':True,'showTitle':False,
        'layout':{'x':0,'y':0,'w':400,'h':300,'z':1},
        'config':{'kind':'heatmap','title':'Original recorded classifier confusion','x':'x','y':'z'}}
    assert 'diagnosticKey' not in widget
    stored=client.put('/api/dashboards/followup-r05-legacy-default',json={'name':'R05 legacy default classifier at400px','widgets':[widget]})
    stored.raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=followup-r05-legacy-default')
        page.get_by_role('button',name='View report',exact=True).click()
        container=page.locator('[data-widget-id="legacy-default"]')
        receipt=container.locator('[data-predictive-default-context]');expect(receipt).to_have_count(1,timeout=30000)
        expect(receipt).to_contain_text('Holdout evaluation');expect(receipt).to_contain_text(f'N={n}')
        expect(container.locator('[data-diagnostic-receipt]')).to_have_count(0)
        canvas=container.locator('canvas').first;expect(canvas).to_be_visible(timeout=30000)
        bounds=physical_canvas(page,container)
        grid=actual_grid(canvas);assert grid and grid['height']>=100,grid
        actual=canvas.evaluate(CONFUSION_STATE)
        assert actual and actual['labels_x']==result['plot']['labels']==actual['labels_y'],actual
        assert sorted(actual['cells'])==sorted(result['plot']['data']),actual
        name_texts=[item for item in actual['texts'] if item['text']==actual['x_name']]
        assert name_texts,('Actual predicted-class axis title is missing',actual)
        scale=actual.get('scale_bounds')
        for item in name_texts:
            box=item['bounds']
            assert box['x']>=-1 and box['x']+box['width']<=actual['canvas']['width']+1 and box['y']>=-1 and box['y']+box['height']<=actual['canvas']['height']+1,('Axis title exceeds the physical canvas',item,actual)
            if scale and scale['width']>0 and scale['height']>0:
                overlap_x=min(box['x']+box['width'],scale['x']+scale['width'])-max(box['x'],scale['x'])
                overlap_y=min(box['y']+box['height'],scale['y']+scale['height'])-max(box['y'],scale['y'])
                assert overlap_x<=1 or overlap_y<=1,('Color scale overlaps predicted-class orientation title',item,scale)
        review.report['legacy_default_geometry']={'widget':bounds,'grid':grid,'confusion':actual,'evaluation_rows':n}
        review.check('R05 layout regression: the legacy classifier with no diagnosticKey renders its original native class order and allfour confusion counts at physical400×300, with an actual plot grid of at least100px')
        context=receipt.locator('.compact-receipt-details');expect(context).to_have_count(1)
        outer=context.locator(':scope > summary');outer.focus();page.keyboard.press('Enter')
        expect(context).to_have_attribute('open','')
        evaluation=context.locator('.analysis-evaluation');expect(evaluation).to_have_count(1)
        summary=evaluation.locator(':scope > summary');summary.focus();page.keyboard.press('Enter')
        expect(evaluation).to_have_attribute('open','')
        expect(evaluation).to_contain_text(str(n));expect(evaluation).to_contain_text(str(result['evaluation']['train_rows']))
        expect(context).to_contain_text('Stratified holdout')
        expect(container.locator('.analysis-notes')).to_have_count(0)
        summary.focus();page.keyboard.press('Enter');outer.focus();page.keyboard.press('Enter')
        expect(context).not_to_have_attribute('open','')
        review.capture(page,'12-legacy-classifier-default-physical-400px.png')
        review.check('R05 layout regression: exactlyone visible default predictive receipt identifies recordedholdoutN; its keyboard-accessible context retains evaluation/basis/scope/notes without selecting a diagnostic or duplicating the old footer')
        page.reload()
        expect(page.locator('[data-widget-id="legacy-default"] [data-predictive-default-context]')).to_have_count(1,timeout=30000)
        expect(page.locator('[data-widget-id="legacy-default"] canvas').first).to_be_visible(timeout=30000)
    after=client.get('/api/jobs/'+run);after.raise_for_status();latest=after.json()['result']['analysis']
    assert {key:latest.get(key) for key in original}==original
    boards=client.get('/api/dashboards');boards.raise_for_status()
    saved=next(board for board in boards.json() if board['id']=='followup-r05-legacy-default')['widgets'][0]
    assert 'diagnosticKey' not in saved and saved['runId']==run and saved['view']=='plot'
    review.report['legacy_default_scope']={'run_id':run,'diagnostic_key_absent':True,'new_fit_requests_during_restore':0,
        'unchanged_result_fields':list(original),'layout_regression_only':True,'added_algorithm_count':0}
    review.check('R05 layout regression: save/reload retains the absent diagnosticKey and same original completedrun; plot/metrics/evaluation/notes and diagnosticbundle remain unchanged without refitting')
