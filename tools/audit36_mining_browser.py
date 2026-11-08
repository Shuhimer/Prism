"""Independent whole-domain review case for mining, survival, simulation and reuse.

Each invocation starts a new real local API/catalog and varied synthetic fixture.
The caller records review hypotheses/findings separately; invocations are evidence,
not automatic claims that the audit round or its clean counter has completed.
"""
import argparse,json,math,sys,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
from browser_navigation import navigation_item
from browser_inputs import select_value
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--domain',type=int,choices=range(17,22),required=True);parser.add_argument('--case',type=int,required=True);parser.add_argument('--probe',action='store_true');options,rest=parser.parse_known_args();sys.argv=[sys.argv[0],*rest]
LABELS=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda value:LABELS.get(value,value)

def run(url,provider,out,_rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);p=browser.new_page(viewport={'width':1500,'height':1050},locale='ko-KR');simulation_requests=[];p.on('request',lambda request:simulation_requests.append(request.url) if '/simulate' in request.url and request.method=='POST' else None);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  profile=p.request.get(url+'/api/me').json();profile['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top');assert p.request.patch(url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
  n=120+options.case*7
  rows=[]
  for i in range(n):
   x=math.sin(i*.71)+i*.01;z=math.cos(i*.47)+i*.003;w=math.sin(i*.13)+math.cos(i*.33);duration=.25+(i%37)*.8;event=int(i%3!=0)
   if options.case%3==2 and i%29==0:x=''
   if options.case%3==0 and i in [n-1,n-2]:z=30+i
   rows.append(f'{x},{z},{w},{2*(x or 0)+z*.5},{duration},{event},{i%2},Text {i%3}')
  raw=('x,z,w,y,duration,event,code,category\n'+'\n'.join(rows)).encode();uploaded=p.request.post(url+'/api/datasets',multipart={'file':{'name':f'Audit {options.domain} case {options.case}.csv','mimeType':'text/csv','buffer':raw}});assert uploaded.ok,uploaded.text();dataset=uploaded.json();identifier=dataset['id']
  def result(response):
   assert response.ok,(response.status,response.text())
   value=response.json()
   if response.status!=202:return value
   for _ in range(600):
    value=p.request.get(url+'/api/jobs/'+value['id']).json()
    if value['status'] in ['succeeded','failed','cancelled']:break
    p.wait_for_timeout(50)
   assert value['status']=='succeeded',value
   return value['result'].get('analysis') or value['result'].get('value') or value['result']
  def analysis(spec):
   response=p.request.post(url+'/api/datasets/'+identifier+'/analysis'+('?background=true' if options.domain in [20,21] else ''),data=spec);value=result(response)
   if response.status==202:value['_audit_run_id']=response.json()['id']
   return value
  methods={17:['kmeans','dbscan','pca'],18:['isolation_forest','lof'],19:['kaplan_meier','cox_ph'],20:['regression'],21:['pca' if options.case==6 else 'regression' if options.case==7 else 'kmeans']}[options.domain]
  values={};specs={}
  for method in methods:
   spec={'method':method,'features':['x','z','w'],'execution_mode':'sample' if options.case==2 else 'auto','sample_size':80,'hyperparameters':{'n_estimators':20,'max_iter':300,'pca_components':3 if options.case==2 else 2}}
   if method in ['kaplan_meier','cox_ph']:spec.update(target='duration',event_column='event')
   if method=='kaplan_meier':spec['features']=[]
   if method=='regression':spec.update(features=['x','z'],target='y')
   if options.domain==21:spec.update(persist_model=True)
   checked=p.request.post(url+'/api/datasets/'+identifier+'/analysis/validate',data=spec).json();assert checked['valid'],checked
   value=analysis(spec);assert value['used_rows']>0,value;assert value.get('metrics') or value.get('tables');values[method]=value;specs[method]=spec
   bad={**spec,**({'target':'category'} if method=='kaplan_meier' else {'features':['category']})};checked=p.request.post(url+'/api/datasets/'+identifier+'/analysis/validate',data=bad).json();assert checked['valid'] is False and checked['errors'],checked
  if options.domain==20:
   fitted=values['regression'];rid=fitted['_audit_run_id'];baseline=dict(zip(fitted['simulation']['features'],fitted['simulation']['baseline']));a=result(p.request.post(url+'/api/analysis-runs/'+rid+'/simulate',data={'values':baseline}));assert math.isfinite(a['scenario']['prediction'])
   varied={**baseline,'x':baseline['x']+.5,'z':baseline['z']-.25};b=result(p.request.post(url+'/api/analysis-runs/'+rid+'/simulate',data={'values':varied,'vary':'x','lower':-1,'upper':1,'points':5}));assert len(b['curve'])==5 and math.isfinite(b['scenario']['prediction'])
   invalid=p.request.post(url+'/api/analysis-runs/'+rid+'/simulate',data={'values':{'unknown':1}});assert invalid.status==422
  if options.domain==21:
   trained=values[methods[0]];models=p.request.get(url+'/api/models').json();assert len(models)==1 and 'artifact' not in models[0];model_id=trained['model_id'];predicted=result(p.request.post(url+'/api/models/'+model_id+'/predict',data={'dataset_id':identifier}));output=predicted.get('dataset_id') or predicted.get('id');assert p.request.get(url+'/api/datasets/'+output).json()['rows']==n
   history=p.request.get(url+'/api/analysis-runs?dataset_id='+identifier).json();assert len(history)==1;assert history[0]['id']==trained['_audit_run_id']
  other=p.request.post(url+'/api/workspaces',data={'name':'Isolated review scope'}).json();assert p.request.get(url+'/api/datasets/'+identifier+'?__workspace='+other['id']).status==404
  if options.domain==21:
   assert p.request.get(url+'/api/models/'+model_id+'?__workspace='+other['id']).status==404
   assert p.request.get(url+'/api/analysis-runs/'+trained['_audit_run_id']+'?__workspace='+other['id']).status==404
   assert p.request.get(url+'/api/models?__workspace='+other['id']).json()==[]
   bad=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Missing trained predictors.csv','mimeType':'text/csv','buffer':b'category\nA\nB\nC\n'}}).json();bad_id=bad['id'];wrong=p.request.post(url+'/api/datasets',multipart={'file':{'name':'Nonnumeric predictor.csv','mimeType':'text/csv','buffer':b'x,z,w\nA,1,2\nB,2,3\nC,3,4\n'}}).json();wrong_id=wrong['id']
  p.goto(url+'/?view=work',wait_until='networkidle')
  if options.domain==21:
   p.locator('button.dataset-item').filter(has=p.get_by_text(dataset['name'],exact=True)).click();navigation_item(p,L('Clustering & dimension reduction')).click();p.locator('summary[aria-label="저장된 분석 실행"]').click();history_control=p.get_by_role('combobox',name='저장된 분석 실행',exact=True);expect(history_control.locator('option[value="'+trained['_audit_run_id']+'"]')).to_have_count(1,timeout=30000);history_control.select_option(trained['_audit_run_id']);expect(p.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000);p.locator('.analysis-results').scroll_into_view_if_needed();p.screenshot(path=str(out/'05-history.png'))
   navigation_item(p,'데이터 전처리').click();library=p.get_by_role('region',name='저장된 모델',exact=True);expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_enabled(timeout=30000);source_control=library.get_by_role('combobox',name='추론할 데이터셋',exact=True);select_value(source_control,bad_id);p.wait_for_timeout(600)
   if options.probe:
    (out/'model-probe.json').write_text(json.dumps({'inference_enabled_for_missing_predictors':library.get_by_role('button',name='새 데이터로 추론',exact=True).is_enabled()},indent=2));library.scroll_into_view_if_needed();p.screenshot(path=str(out/'06-model-before.png'))
   else:
    expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_disabled();expect(library.get_by_text(L('Missing predictors')+': '+', '.join(specs[methods[0]]['features']),exact=True)).to_be_visible();library.scroll_into_view_if_needed();p.screenshot(path=str(out/'06-model-invalid.png'))
    select_value(source_control,wrong_id);expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_disabled();expect(library.get_by_text(L('Nonnumeric predictors')+': x',exact=True)).to_be_visible()
   pattern='**/api/datasets/'+identifier+'/schema*'
   if options.case==3:
    p.route(pattern,lambda route:route.fulfill(status=503,json={'detail':'Schema temporarily unavailable'}));select_value(source_control,identifier);expect(library.get_by_role('alert')).to_contain_text('Schema temporarily unavailable');expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_disabled();p.unroute(pattern);library.get_by_role('button',name='다시 조회',exact=True).click()
   if options.case==6:
    empty_schema=p.request.get(url+'/api/datasets/'+identifier+'/schema').json();empty_schema['rows']=0;p.route(pattern,lambda route:route.fulfill(json=empty_schema));select_value(source_control,identifier);expect(library.get_by_text(L('데이터 행이 없습니다.'),exact=True)).to_be_visible();expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_disabled();p.screenshot(path=str(out/'07-empty-source.png'));p.unroute(pattern);library.get_by_role('button',name='모델 새로고침',exact=True).click()
   if options.case==4:
    schema_reply=p.request.get(url+'/api/datasets/'+identifier+'/schema');held_schema=[];p.route(pattern,lambda route:held_schema.append(route));select_value(source_control,identifier);p.wait_for_timeout(300);assert len(held_schema)==1;expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_disabled();select_value(source_control,bad_id);expect(library.get_by_text(L('Missing predictors')+': '+', '.join(specs[methods[0]]['features']),exact=True)).to_be_visible();held_schema[0].fulfill(response=schema_reply);p.wait_for_timeout(200);expect(library.get_by_text(L('Missing predictors')+': '+', '.join(specs[methods[0]]['features']),exact=True)).to_be_visible();expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_disabled();p.unroute(pattern)
   select_value(source_control,identifier);expect(library.get_by_role('button',name='새 데이터로 추론',exact=True)).to_be_enabled(timeout=30000);library.scroll_into_view_if_needed();p.screenshot(path=str(out/'01-before.png'))
   if options.case%2==0:
    model_requests=[];p.on('request',lambda request:model_requests.append(request.url) if '/api/models/' in request.url and '/predict' in request.url and request.method=='POST' else None);library.get_by_role('button',name='새 데이터로 추론',exact=True).evaluate('(node)=>{node.click();node.click()}')
   else:library.get_by_role('button',name='학습 데이터 전체 결과 열기',exact=True).click()
   expect(p.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
   if options.case>=5:assert 'prism_row_id' not in p.get_by_role('textbox',name='차트 제목',exact=True).input_value()
   if options.case%2==0:assert len(model_requests)==1,model_requests
  else:
   category={17:'Clustering & dimension reduction',18:'Anomaly detection',19:'Survival analysis',20:'Regression & classification'}[options.domain];navigation_item(p,L(category)).click()
   method=methods[(options.case-1)%len(methods)];label={'kmeans':'K-Means 군집','dbscan':'DBSCAN 군집','pca':'주성분 분석 (PCA)','isolation_forest':'Isolation Forest','lof':'Local Outlier Factor','kaplan_meier':'Kaplan–Meier','cox_ph':'Cox proportional hazards','regression':'선형 회귀'}[method]
   # Method cards expose a stable method key as title/label only through the catalog.
   cards=p.locator('.method-picker:visible .picker-grid button');texts=cards.all_text_contents()
   choices=[(i,text) for i,text in enumerate(texts) if (method=='kmeans' and ('K-Means' in text or 'K-means' in text)) or (method=='dbscan' and 'DBSCAN' in text) or (method=='pca' and ('PCA' in text or '주성분' in text)) or (method=='isolation_forest' and 'Isolation' in text) or (method=='lof' and ('LOF' in text or 'Local Outlier' in text or '이상치 요인' in text)) or (method=='kaplan_meier' and 'Kaplan' in text) or (method=='cox_ph' and 'Cox' in text) or (method=='regression' and '선형 회귀' in text)]
   assert len(choices)==1,(method,texts);cards.nth(choices[0][0]).click()
   for key,name in [('target',L('Duration column') if method in ['kaplan_meier','cox_ph'] else '목표 변수 (Y)'),('event_column',L('Event column (1 event, 0 censored)'))]:
    control=p.get_by_role('combobox',name=name,exact=True)
    if control.count():select_value(control,specs[method].get(key,''))
   selector=p.locator('.feature-selector').first
   if selector.count():
    clear=selector.get_by_role('button',name='전체 해제',exact=True)
    if clear.is_enabled():clear.click()
    for name in specs[method]['features']:selector.get_by_role('checkbox',name=name,exact=True).check()
   if options.domain==20 and options.case==5:
    select_value(p.get_by_role('combobox',name='처리 범위',exact=True),'sample');p.get_by_role('spinbutton',name=L('Sample rows'),exact=True).fill('80')
   execute=p.get_by_role('button',name='분석 실행',exact=True);expect(execute).to_be_enabled(timeout=30000);p.evaluate('scrollTo(0,0)');p.screenshot(path=str(out/'01-before.png'));held=[]
   p.route('**/api/datasets/*/analysis?background=true',lambda route:held.append(route))
   execute.evaluate('(node)=>{node.click();node.click()}');expect(p.get_by_role('button',name='분석 중…',exact=True)).to_be_disabled();assert len(held)==1
   request=held[0].request;forward=p.request.post(request.url,data=request.post_data_json);assert forward.ok,forward.text();held[0].fulfill(response=forward);p.unroute('**/api/datasets/*/analysis?background=true')
   expect(p.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000);expect(execute).to_be_enabled(timeout=30000)
   if options.domain==20:
    panel=p.locator('.scenario-panel');expect(p.locator('.scenario-status')).to_contain_text(L('Prediction is up to date.'),timeout=30000);panel.scroll_into_view_if_needed()
    panel.get_by_role('checkbox',name=L('Vary two predictors together'),exact=True).check();expect(panel.locator('.scenario-status')).to_contain_text(L('Prediction is up to date.'),timeout=30000)
    lower=panel.locator('.prepare-fields input[type=number]').first;previous=lower.input_value();sent_before_clear=len(simulation_requests);lower.fill('');p.wait_for_timeout(600)
    if options.probe:
     (out/'grid-probe.json').write_text(json.dumps({'cleared_value':lower.input_value(),'compare_enabled':panel.get_by_role('button',name=L('Compare predictions'),exact=True).is_enabled()},indent=2));lower.scroll_into_view_if_needed();p.screenshot(path=str(out/'05-grid-before.png'))
    else:
     assert len(simulation_requests)==sent_before_clear;expect(lower).to_have_value('');expect(lower).to_have_attribute('aria-invalid','true');expect(panel.get_by_role('button',name=L('Compare predictions'),exact=True)).to_be_disabled();lower.scroll_into_view_if_needed();p.screenshot(path=str(out/'05-grid-invalid.png'))
     upper=panel.locator('.prepare-fields input[type=number]').nth(1);lower.fill(str(float(upper.input_value())+1));expect(panel.get_by_role('button',name=L('Compare predictions'),exact=True)).to_be_disabled()
    lower.fill(previous);expect(panel.locator('.scenario-status')).to_contain_text(L('Prediction is up to date.'),timeout=30000)
    if not options.probe:
     points=panel.get_by_role('spinbutton',name=L('Grid points per axis (2–21)'),exact=True);points.fill('2.5');expect(panel.get_by_role('button',name=L('Compare predictions'),exact=True)).to_be_disabled();points.fill('21' if options.case%2 else '2');expect(panel.locator('.scenario-status')).to_contain_text(L('Prediction is up to date.'),timeout=30000);expect(panel.locator('.response-surface svg rect')).to_have_count(441 if options.case%2 else 4)
     panel.get_by_role('button',name=L('3D response surface'),exact=True).click();expect(panel.locator('.response-surface svg polygon')).to_have_count(400 if options.case%2 else 1)
     if options.case==3:
      panel.get_by_role('button',name=L('Save scenario to dashboard'),exact=True).click();saved=[]
      for _ in range(100):
       boards=p.request.get(url+'/api/dashboards').json();saved=[widget for board in boards for widget in board.get('widgets',[]) if widget.get('kind')=='analysis' and widget.get('runId')]
       if saved:break
       p.wait_for_timeout(100)
      assert len(saved)==1,saved;restored=p.request.get(url+'/api/analysis-runs/'+saved[0]['runId']).json()['result'];assert restored['plot']['surface']['display']=='surface' and len(restored['plot']['surface']['cells'])==441
    panel.scroll_into_view_if_needed()
   else:p.locator('.analysis-results').scroll_into_view_if_needed()
  p.screenshot(path=str(out/'02-result.png'))
  p.set_viewport_size({'width':390,'height':844});
  if options.domain==20:p.locator('.scenario-panel').scroll_into_view_if_needed()
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1');p.screenshot(path=str(out/'03-mobile.png'))
  p.set_viewport_size({'width':1500,'height':1050});
  if options.domain==20:p.locator('.scenario-panel').scroll_into_view_if_needed()
  p.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'));");p.wait_for_timeout(500);p.screenshot(path=str(out/'04-dark.png'))
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'domain':options.domain,'case':options.case,'rows':n,'methods':methods,'preflight_invalid_categorical':True,'page_errors':errors},indent=2)+'\n');browser.close();print(f'PASS domain {options.domain} case {options.case}: {n} rows, '+','.join(methods)+', preflight and actual UI')

if __name__=='__main__':
 with tempfile.TemporaryDirectory(prefix='audit36-mining-root-') as fake:
  root=Path(fake);(root/'backend').symlink_to(ROOT/'backend',target_is_directory=True);(root/'frontend').mkdir();(root/'frontend/dist').symlink_to('/tmp/audit36-mining-dist',target_is_directory=True);harness.ROOT=root;harness.run_browser=run;harness.main()
