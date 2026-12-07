"""Full-scope repeatable analytics audit, one fresh domain/round at a time.

Uses a private Vite output and disposable local workspace, no external provider.
"""
import argparse,csv,io,json,math,os,re,socket,subprocess,sys,tempfile,time
from contextlib import contextmanager
from pathlib import Path
import httpx
import numpy as np
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value, select_result_table
ROOT=Path(__file__).resolve().parents[1]
K=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda value:K.get(value,value)
DOMAINS={12:('descriptive',['descriptive','ecdf','qq','normality']),13:('testing',['onesample_t','ttest','paired_t','anova','mannwhitney','wilcoxon','kruskal','levene','friedman','hotelling']),14:('relationships',['correlation','kendall','association_rules']),15:('prediction',['regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','regression_compare','logistic_classification','random_forest_classification','gradient_boosting_classification']),16:('temporal',['autoregression','cusum','pettitt','ruptures'])}
CAT_LABELS={'descriptive':'Descriptive statistics & distributions','testing':'Statistical tests','relationships':'Correlation & associations','prediction':'Regression & classification','temporal':'Time series & change detection'}
LABELS=dict(re.findall(r"method:\s*['\"]([^'\"]+)['\"],\s*(?:get label\(\)\{return t\(['\"]([^'\"]+)['\"]\);\}|label:\s*['\"]([^'\"]+)['\"])",(ROOT/'frontend/src/catalog.ts').read_text())) if False else {}
for match in re.finditer(r"method:\s*['\"]([^'\"]+)['\"],\s*(?:get label\(\)\{return t\(['\"]([^'\"]+)['\"]\);\}|label:\s*['\"]([^'\"]+)['\"])",(ROOT/'frontend/src/catalog.ts').read_text()):LABELS[match[1]]=L(match[2] or match[3])

@contextmanager
def server(out,dist):
 with tempfile.TemporaryDirectory(prefix='audit36-statistics-') as scratch:
  listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen();url=f'http://127.0.0.1:{listener.getsockname()[1]}'
  env={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':scratch,'PRISM_STATIC_DIR':str(dist),'POLARS_MAX_THREADS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}
  with (out/'api.log').open('w') as log:
   p=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--fd',str(listener.fileno())],env=env,pass_fds=(listener.fileno(),),stdout=log,stderr=subprocess.STDOUT);listener.close()
   try:
    for _ in range(200):
     try:
      if httpx.get(url+'/api/ready',trust_env=False).status_code==200:break
     except httpx.HTTPError:pass
     time.sleep(.1)
    else:raise RuntimeError('API startup failed')
    yield url
   finally:p.terminate();p.wait(timeout=15)

def upload(api,round_number,domain):
 rng=np.random.default_rng(731+round_number);n=180+round_number*20;x=rng.normal(size=n);z=rng.normal(size=n);w=rng.normal(size=n)
 stream=io.StringIO();writer=csv.writer(stream);writer.writerow(['x','z','w','y','group','class','order','binary_a','binary_b','note','constant'])
 for i in range(n):
  writer.writerow(['' if round_number%3==2 and domain!=16 and i%17==0 else x[i],'' if round_number%3==2 and domain!=16 and i%23==0 else z[i],w[i],2*x[i]+z[i]+rng.normal(scale=.3),'A' if i%2 else 'B','positive' if x[i]>0 else 'negative',i,int(x[i]>0),int(x[i]>.1),'text '+str(i%4),7])
 r=api.post('/api/datasets',files={'file':(f'Audit round {round_number}.csv',stream.getvalue().encode())});r.raise_for_status();return r.json()

def spec(method):
 body={'method':method,'features':['x','z'],'observation_unit':'independent','hyperparameters':{'n_estimators':10,'max_iter':30,'lags':3,'horizon':3}}
 if method in DOMAINS[15][1]:body['target']='class' if 'classification' in method else 'y'
 if method in ['ttest','anova','mannwhitney','kruskal','levene']:body['group']='group'
 if method=='friedman':body['features']=['x','z','w']
 if method=='association_rules':body['features']=['binary_a','binary_b']
 if method in DOMAINS[16][1]:body.update(features=['x'],order_column='order')
 return body

def response_value(api,response):
 response.raise_for_status();value=response.json()
 if response.status_code!=202:return value
 for _ in range(600):
  job=api.get('/api/jobs/'+value['id']).json()
  if job['status']=='succeeded':return job['result'].get('analysis',job['result'].get('value',job['result']))
  if job['status'] in ['failed','cancelled']:raise AssertionError(job)
  time.sleep(.05)
 raise AssertionError('job timeout')

def kendall_probe(api,page,out):
 raw='x,z\n'+''.join(f'{i},7\n' for i in range(30));r=api.post('/api/datasets',files={'file':('Kendall constant dimension.csv',raw.encode())});r.raise_for_status();identifier=r.json()['id'];body={'method':'kendall','features':['x','z']}
 validation=api.post(f'/api/datasets/{identifier}/analysis/validate',json=body).json();finding='Kendall accepts one constant dimension and reports null coefficients as a successful result.' if validation['valid'] else None
 page.set_viewport_size({'width':1600,'height':1100});page.goto(str(api.base_url)+'?view=work',wait_until='networkidle');page.locator('.dataset-list button').filter(has_text='Kendall constant dimension.csv').click();navigation_item(page,L(CAT_LABELS['relationships'])).click()
 picker=page.locator('.method-picker:visible');picker.locator('.picker-search input').fill(LABELS['kendall']);picker.locator('[data-method-id="kendall"]').click();selector=page.locator('.feature-selector');clear=selector.get_by_role('button',name=L('Clear all'),exact=True)
 if clear.is_enabled():clear.click()
 for name in ['x','z']:selector.locator('input[type=search]').fill(name);selector.get_by_role('checkbox',name=name,exact=True).check()
 execute=page.get_by_role('button',name='분석 실행',exact=True)
 if finding:expect(execute).to_be_enabled(timeout=30000);execute.click();expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000);page.locator('.analysis-results').scroll_into_view_if_needed()
 else:expect(execute).to_be_disabled();expect(page.locator('.analysis-preflight')).to_contain_text('Kendall',timeout=30000);page.locator('.analysis-preflight').scroll_into_view_if_needed()
 page.screenshot(path=str(out/'03-kendall-constant.png'));return {'valid':validation['valid'],'finding':finding}

def forecast_probe(api,page,out):
 import pandas as pd
 dates=pd.date_range('2026-01-01',periods=60,freq='h',tz='Asia/Seoul');frame=pd.DataFrame({'order':dates,'x':np.sin(np.arange(60)/3)})
 buffer=io.BytesIO();frame.to_parquet(buffer,index=False);r=api.post('/api/datasets',files={'file':('Timezone forecast.parquet',buffer.getvalue())});r.raise_for_status();identifier=r.json()['id'];body={'method':'autoregression','features':['x'],'order_column':'order','hyperparameters':{'lags':3,'horizon':2}}
 validation=api.post(f'/api/datasets/{identifier}/analysis/validate',json=body).json();assert validation['valid'],validation
 response=api.post(f'/api/datasets/{identifier}/analysis',json=body);finding=None
 if response.status_code>=400:finding='Timezone-aware autoregression raises TypeError instead of producing a forecast.'
 else:
  result=response_value(api,response);assert result['plot']['x_axis_type']=='time';forecast=result['tables'][-1]['rows'];assert pd.Timestamp(forecast[0]['order'])==dates[-1]+pd.Timedelta(hours=1)
 page.set_viewport_size({'width':1600,'height':1100});page.goto(str(api.base_url)+'?view=work',wait_until='networkidle');page.locator('.dataset-list button').filter(has_text='Timezone forecast.parquet').click();navigation_item(page,L(CAT_LABELS['temporal'])).click();picker=page.locator('.method-picker:visible');picker.locator('.picker-search input').fill(LABELS['autoregression']);picker.locator('[data-method-id="autoregression"]').click();selector=page.locator('.feature-selector');clear=selector.get_by_role('button',name=L('Clear all'),exact=True)
 if clear.is_enabled():clear.click()
 selector.locator('input[type=search]').fill('x');selector.get_by_role('checkbox',name='x',exact=True).check();select_value(page.get_by_role('combobox',name='1. '+L('Order column'),exact=True),'order');execute=page.get_by_role('button',name='분석 실행',exact=True);expect(execute).to_be_enabled(timeout=30000);execute.click()
 if finding:page.wait_for_timeout(1500)
 else:expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=60000);page.locator('.analysis-results').scroll_into_view_if_needed()
 page.screenshot(path=str(out/'03-timezone-forecast.png'));return {'finding':finding,'validation_passed':validation['valid'],'http_status':response.status_code}

def edge_probe(api,page,domain,out,number):
 if domain==16:return forecast_probe(api,page,out)
 if domain==14:return kendall_probe(api,page,out)
 if domain!=13:return None
 raw='x,z\n'+''.join(f'{i},{i-1}\n' for i in range(30))
 r=api.post('/api/datasets',files={'file':('Wilcoxon paired shift.csv',raw.encode())});r.raise_for_status();identifier=r.json()['id']
 body={'method':'wilcoxon','features':['x','z']};validation=api.post(f'/api/datasets/{identifier}/analysis/validate',json=body).json()
 finding=None if validation['valid'] else 'Wilcoxon wrongly requires varying paired differences, rejecting a finite nonzero constant shift.'
 if validation['valid']:
  from scipy import stats
  result=response_value(api,api.post(f'/api/datasets/{identifier}/analysis',json=body));expected=stats.wilcoxon(np.arange(30),np.arange(30)-1,correction=True,method='approx').pvalue
  assert abs(next(m['value'] for m in result['metrics'] if m['label']=='p-value')-expected)<1e-12
 page.set_viewport_size({'width':1600,'height':1100});page.goto(str(api.base_url)+'?view=work',wait_until='networkidle');page.locator('.dataset-list button').filter(has_text='Wilcoxon paired shift.csv').click();navigation_item(page,L(CAT_LABELS['testing'])).click()
 picker=page.locator('.method-picker:visible');picker.locator('.picker-search input').fill(LABELS['wilcoxon']);picker.locator('[data-method-id="wilcoxon"]').click();selector=page.locator('.feature-selector');clear=selector.get_by_role('button',name=L('Clear all'),exact=True)
 if clear.is_enabled():clear.click()
 for name in ['x','z']:selector.locator('input[type=search]').fill(name);selector.get_by_role('checkbox',name=name,exact=True).check()
 execute=page.get_by_role('button',name='분석 실행',exact=True)
 if finding:expect(execute).to_be_disabled();expect(page.locator('.analysis-preflight')).to_contain_text(L('Paired differences must vary across observations.'),timeout=30000)
 else:expect(execute).to_be_enabled(timeout=30000);execute.click();expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=30000)
 page.locator('.analysis-preflight' if finding else '.analysis-results').scroll_into_view_if_needed();page.screenshot(path=str(out/'03-paired-shift.png'))
 return {'valid':validation['valid'],'finding':finding}

def round_run(domain,number,out,dist):
 category,methods=DOMAINS[domain];evidence={'domain':domain,'round':number,'methods':{},'fixture_seed':731+number,'new_findings':[]}
 with server(out,dist) as url,httpx.Client(base_url=url,trust_env=False,timeout=120) as api:
  p=api.get('/api/me').json();p['preferences'].update(language='ko',auto_recommend=False,navigation_position='top');api.patch('/api/me',json={k:p[k] for k in ['display_name','preferences','revision']}).raise_for_status()
  dataset=upload(api,number,domain);identifier=dataset['id']
  for method in methods:
   body=spec(method);valid=api.post(f'/api/datasets/{identifier}/analysis/validate',json=body);valid.raise_for_status();assert valid.json()['valid'],(method,valid.json())
   value=response_value(api,api.post(f'/api/datasets/{identifier}/analysis',json=body));assert value['method']==method;assert value.get('metrics') or value.get('tables') or value.get('plot'),(method,value)
   invalid={**body,'features':['missing_column']};r=api.post(f'/api/datasets/{identifier}/analysis/validate',json=invalid);assert r.status_code==200 and not r.json()['valid'],(method,r.text)
   assert api.post(f'/api/datasets/{identifier}/analysis/validate',json={**body,'hyperparameters':{'n_estimators':0}}).json()['valid'] is False
   evidence['methods'][method]={'valid':True,'executed':True,'invalid_columns_explained':True,'invalid_parameter_explained':True,'used_rows':value.get('used_rows'),'per_column':len(value.get('column_results',[]))}
  if domain==12 and number%3==2:
   body='value\n'+''.join(str(math.sin(i)+i/10000)+'\n' for i in range(10001))
   large=api.post('/api/datasets',files={'file':('Large normality.csv',body.encode())}).json()['id'];request={'method':'normality','features':['value'],'execution_mode':'auto'}
   checked=api.post(f'/api/datasets/{large}/analysis/validate',json=request).json();assert checked['valid'] and checked['automatic_selection']['selected_rows']==10000,checked
   result=response_value(api,api.post(f'/api/datasets/{large}/analysis',json=request));assert result['used_rows']==10000 and result['sampled']
   assert not api.post(f'/api/datasets/{large}/analysis/validate',json={**request,'execution_mode':'exact'}).json()['valid'];evidence['additional']='10001-row normality adapts to10000; exact rejected before execution'
  if domain==15:
   bad_role={**spec('ridge'),'target':'x'};assert not api.post(f'/api/datasets/{identifier}/analysis/validate',json=bad_role).json()['valid']
   dependent={**spec('ridge'),'observation_unit':'time'};assert not api.post(f'/api/datasets/{identifier}/analysis/validate',json=dependent).json()['valid']
   if number%3==2:
    tuned={**spec('ridge'),'tuning':{'enabled':True,'folds':2,'trials':2}};result=response_value(api,api.post(f'/api/datasets/{identifier}/analysis',json=tuned));assert result['search']['trials']==2 and result['evaluation']['evaluation_kind']=='holdout';evidence['additional']='training-only2fold2candidate search; target overlap/dependent-observation guard'
  if domain==14:
   result=response_value(api,api.post(f'/api/datasets/{identifier}/analysis',json=spec('correlation')))
   counts=next(table for table in result['tables'] if table['title']=='Pairwise observation counts');counts={row['column']:row for row in counts['rows']}
   expected=sum(i%17!=0 and i%23!=0 for i in range(dataset['rows'])) if number%3==2 else dataset['rows']
   assert counts['x']['z']==expected,counts;evidence['pairwise_valid_rows']=expected
   assert not api.post(f'/api/datasets/{identifier}/analysis/validate',json={**spec('association_rules'),'features':['x','binary_a']}).json()['valid']
   if number%3==2:
    from scipy import stats
    ranked=response_value(api,api.post(f'/api/datasets/{identifier}/analysis',json={**spec('correlation'),'correlation':'spearman'}));coefficients={row['column']:row for row in ranked['tables'][0]['rows']};rng=np.random.default_rng(731+number);n=dataset['rows'];a=rng.normal(size=n);b=rng.normal(size=n);mask=np.array([i%17!=0 and i%23!=0 for i in range(n)]);expected=stats.spearmanr(a[mask],b[mask]).statistic;assert abs(coefficients['x']['z']-expected)<1e-10;evidence['spearman_reference']=True
  if domain==13 and number%3==0:
   raw='x,g\n'+''.join(f'{i},{1 if i<20 else 2}\n' for i in range(40))+''.join(f'{i},3\n' for i in range(3))
   sparse=api.post('/api/datasets',files={'file':('Sparse numeric groups.csv',raw.encode())}).json()['id'];request={'method':'kruskal','features':['x'],'group':'g'}
   checked=api.post(f'/api/datasets/{sparse}/analysis/validate',json=request).json();assert checked['valid'] and checked['valid_rows']==40,checked
   result=response_value(api,api.post(f'/api/datasets/{sparse}/analysis',json=request));assert result['used_rows']==40 and len(result['group_selection']['excluded_groups'])==1
   assert not api.post(f'/api/datasets/{sparse}/analysis/validate',json={**request,'method':'ttest'}).json()['valid'];evidence['additional']='Numeric grouping: sparse Kruskal group excluded, Welch keeps exactly-two-group requirement'
  if domain==13 and number%3==1 and number>1:
   for method in ['paired_t','wilcoxon']:
    invalid={**spec(method),'features':['x','z','w']};assert not api.post(f'/api/datasets/{identifier}/analysis/validate',json=invalid).json()['valid']
   evidence['additional']='Paired methods reject3columns; constant-shift Wilcoxon checked againstSciPy'
  if domain==12 and number%3==0:
   raw=(','.join(f'feature_{i}' for i in range(320))+'\n'+''.join(','.join(str(j+i) for i in range(320))+'\n' for j in range(5))).encode()
   wide=api.post('/api/datasets',files={'file':('Wide descriptive.csv',raw)}).json()['id'];result=response_value(api,api.post(f'/api/datasets/{wide}/analysis',json={'method':'descriptive','features':[f'feature_{i}' for i in range(320)]}))
   assert len(result['tables'][0]['rows'])==320;evidence['additional']='320 descriptive columns all returned'
  if domain==16:
   for method in methods:
    body=spec(method);assert not api.post(f'/api/datasets/{identifier}/analysis/validate',json={**body,'execution_mode':'sample'}).json()['valid']
   if number%3==0:
    raw='order,sequence,x\n'+''.join(f'{i//4},{i%4},{math.sin(i/5)}\n' for i in range(80));source=api.post('/api/datasets',files={'file':('Composite sequence.csv',raw.encode())}).json()['id']
    for method in methods:
     body={**spec(method),'order_column':'','order_columns':['order','sequence']};validation=api.post(f'/api/datasets/{source}/analysis/validate',json=body).json();assert validation['valid'],(method,validation);r=response_value(api,api.post(f'/api/datasets/{source}/analysis',json=body));assert r['used_rows']==80
    evidence['additional']='Composite order resolves repeated time keys for all4methods; random sampling rejected'
   if number%3==1 and number>1:
    body={**spec('autoregression'),'execution_mode':'latest','sample_size':100};r=response_value(api,api.post(f'/api/datasets/{identifier}/analysis',json=body));assert r['used_rows']==100
    body={**spec('ruptures'),'change_points':{'min_size':10000}};assert not api.post(f'/api/datasets/{identifier}/analysis/validate',json=body).json()['valid'];evidence['additional']='Latest100orderedrows applied; impossible rupture settings rejected before execution'
  other=api.post('/api/workspaces' ,json={'name':'Isolated audit'}).json()['id'];assert api.get(f'/api/datasets/{identifier}?__workspace={other}').status_code==404;assert api.post(f'/api/datasets/{identifier}/analysis/validate?__workspace={other}',json=spec(methods[0])).status_code==404
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url+'/?view=work',wait_until='networkidle');page.locator('.dataset-list button').filter(has_text=f'Audit round {number}.csv').click();navigation_item(page,L(CAT_LABELS[category])).click()
   chosen={12:'normality',13:'kruskal',14:'correlation',15:['ridge','logistic_classification','random_forest_regression'][(number-1)%3],16:['cusum','autoregression','ruptures'][(number-1)%3]}[domain]
   picker=page.locator('.method-picker:visible');picker.locator('.picker-search input').fill(LABELS[chosen]);picker.locator('.picker-grid button').filter(has_text=LABELS[chosen]).first.click()
   features=spec(chosen)['features'];select=page.locator('.feature-selector');clear=select.get_by_role('button',name=L('Clear all'),exact=True)
   if clear.is_enabled():clear.click()
   for name in features:
    select.locator('input[type=search]').fill(name);select.get_by_role('checkbox',name=name,exact=True).check()
   select.locator('input[type=search]').fill('')
   if domain==14 and number%3==2:select_value(page.get_by_role('combobox',name='상관계수',exact=True),'spearman')
   if domain==13:select_value(page.get_by_role('combobox',name='집단 구분 열',exact=True),'group')
   if domain==15:
    label=L('Category to predict') if 'classification' in chosen else '목표 변수 (Y)'
    combos=page.locator('.config-panel').get_by_role('combobox');target=page.get_by_role('combobox',name=label,exact=True)
    if not target.count():target=combos.filter(has=page.locator('option[value="class"]')).first
    select_value(target,'class' if 'classification' in chosen else 'y')
   if domain==16:select_value(page.get_by_role('combobox',name='1. '+L('Order column'),exact=True),'order')
   execute=page.get_by_role('button',name='분석 실행',exact=True);expect(execute).to_be_enabled(timeout=45000)
   if number%3==0:page.set_viewport_size({'width':390,'height':844})
   page.evaluate('scrollTo(0,0)');page.screenshot(path=str(out/'01-inputs.png'))
   # Real submission; duplicate user activation must issue one analysis request.
   sent=[];page.on('request',lambda r:sent.append(r.url) if r.method=='POST' and '/analysis?background=true' in r.url else None)
   execute.evaluate('(node)=>{node.click();node.click();}');expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=60000);assert len(sent)==1,sent
   # A changed option invalidates old result and a transient preflight failure must recover.
   select.locator('input[type=search]').fill('x');select.get_by_role('checkbox',name='x',exact=True).uncheck();expect(execute).to_be_disabled();expect(page.locator('.analysis-results .badge')).to_have_count(0)
   rejected=[]
   def fail_once(route):
    if not rejected:rejected.append(True);route.fulfill(status=503,json={'detail':'Audit: validation temporarily unavailable'})
    else:route.continue_()
   page.route('**/api/datasets/*/analysis/validate',fail_once);select.get_by_role('checkbox',name='x',exact=True).check();retry=page.locator('.analysis-preflight').get_by_role('button',name=L('다시 조회'),exact=True);expect(retry).to_be_visible(timeout=30000);expect(execute).to_be_disabled();retry.click();expect(execute).to_be_enabled(timeout=30000);page.unroute('**/api/datasets/*/analysis/validate')
   execute.click();expect(page.locator('.analysis-results .badge')).to_have_text('완료',timeout=60000)
   if number%2==0:page.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))")
   page.locator('.analysis-results').scroll_into_view_if_needed()
   if domain==14:
    result_table=page.locator('.analysis-result-table')
    if result_table.locator('.result-table-choices,.result-table-search').count():
     select_result_table(result_table,1);result_table.get_by_role('grid').scroll_into_view_if_needed()
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');page.screenshot(path=str(out/'02-results.png'));assert not errors,errors
   main_viewport=page.viewport_size;edge=edge_probe(api,page,domain,out,number)
   if edge:
    evidence['statistical_edge']=edge
    if edge['finding']:evidence['new_findings'].append(edge['finding'])
   evidence.update(ui_method=chosen,workspace_boundary='404',transient_retry=True,duplicate_submissions=1,page_errors=errors,viewport=main_viewport);b.close()
 (out/'result.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n');print(json.dumps(evidence,ensure_ascii=False),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--domain',type=int,choices=DOMAINS,required=True);p.add_argument('--round',type=int,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--dist',type=Path,default=Path('/tmp/audit36-statistics-dist'));args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True);round_run(args.domain,args.round,args.output,args.dist)
