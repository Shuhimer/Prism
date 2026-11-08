"""Full exploration audit with isolated API, actual UI and round-specific contracts."""
import argparse,io,json,os
from pathlib import Path
import httpx,polars as pl
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from audit36_statistics_browser import server,response_value
import exploration_review_browser as explorer

def run(number,out,dist):
 with server(out,dist) as url,httpx.Client(base_url=url,trust_env=False,timeout=120) as api:
  # Every round covers the entire exploration journey, including metadata, typed table,
  # lazy distributions, failure recovery, focus, both themes and source correction.
  explorer.run(url,None,out,0)
  dataset=api.post('/api/datasets',files={'file':('Boundary.csv',b'x,category\n1,a\n2,b\n3,a\n4,c\n5,a\n')}).json();identifier=dataset['id']
  for payload in [{'column':'unknown','mode':'first'},{'column':'x','row_limit':0},{'column':'x','mode':'invalid'}]:
   response=api.post(f'/api/datasets/{identifier}/distribution',json=payload);assert response.status_code in (404,422),(payload,response.status_code,response.text)
  workspace=api.post('/api/workspaces',json={'name':'Exploration boundary'}).json()['id']
  assert api.post(f'/api/datasets/{identifier}/distribution?__workspace={workspace}',json={'column':'x'}).status_code==404
  nested=io.BytesIO();pl.DataFrame({'bad':[[1,2],[3,4]]}).write_parquet(nested)
  rejected=api.post('/api/datasets',files={'file':('Nested.parquet',nested.getvalue())});assert rejected.status_code==422
  extra={}
  if number%3==2:
   buffer=io.BytesIO();pl.DataFrame({'x':range(100001),'category':[f'C{i%21}' for i in range(100001)]}).write_parquet(buffer)
   source=api.post('/api/datasets',files={'file':('Large.parquet',buffer.getvalue())}).json()['id']
   with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');page.goto(url+'/?view=work',wait_until='networkidle');page.locator('.dataset-list button').filter(has_text='Large.parquet').click();navigation_item(page,'데이터 탐색').click();page.get_by_role('tab',name='분포',exact=True).click();expect(page.locator('.explorer-results[aria-busy=false]')).to_be_visible(timeout=30000);expect(page.locator('.explorer-coverage')).to_contain_text('10,000 / 100,001',timeout=30000);assert page.get_by_role('combobox',name='조회 기준',exact=True).input_value()=='random';page.screenshot(path=str(out/'15-large-default-sample.png'));browser.close()
   for mode in ['random','first','last']:
    response=api.post(f'/api/datasets/{source}/distribution',json={'column':'x','mode':mode,'row_limit':10000});assert response.is_success,response.text;result=response_value(api,response);assert result['analyzed_rows']==10000 and sum(b['count'] for b in result['bins'])==10000;extra[mode]=result['analyzed_rows']
  elif number%3==0:
   response=api.post(f'/api/datasets/{identifier}/distribution',json={'column':'category','mode':'all'});assert response.is_success,response.text;r=response_value(api,response);assert r['denominator']==5 and r['categories'][0]['count']==3;extra['categorical_denominator']=5
   for mode in ['first','last']:
    r=response_value(api,api.post(f'/api/datasets/{identifier}/distribution',json={'column':'x','mode':mode,'row_limit':2}));assert r['analyzed_rows']==2;assert min(b['lower'] for b in r['bins'])==(1 if mode=='first' else 4);extra[mode]=r['analyzed_rows']
  else:
   first=api.get(f'/api/datasets/{identifier}').json();second=api.get(f'/api/datasets/{identifier}').json();assert first['columns']==second['columns'];extra['stable_metadata']=True
  if number==5:
   special=api.post('/api/datasets',files={'file':('Unicode categories.csv','category\n東京\n東京\n<img src=x onerror=alert(1)>\néé\néé\n'.encode())}).json()['id']
   result=response_value(api,api.post(f'/api/datasets/{special}/distribution',json={'column':'category','mode':'all'}));assert result['denominator']==5 and '<img src=x onerror=alert(1)>' in [r['value'] for r in result['categories']]
   with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');dialogs=[];page.on('dialog',lambda d:(dialogs.append(d.message),d.dismiss()));page.goto(url+'/?view=work',wait_until='networkidle');page.locator('.dataset-list button').filter(has_text='Unicode categories.csv').click();navigation_item(page,'데이터 탐색').click();page.get_by_role('tab',name='분포',exact=True).click();expect(page.locator('.explorer-results[aria-busy=false]')).to_be_visible(timeout=30000);expect(page.locator('.distribution-detail')).to_contain_text('<img src=x onerror=alert(1)>');assert not dialogs and page.locator('img[src=x]').count()==0;page.screenshot(path=str(out/'16-literal-category-labels.png'));browser.close()
   extra['literal_unicode_category_labels']=True
  report=json.loads((out/'result.json').read_text());report.update(domain=5,round=number,engine=os.environ.get("DATA_VIZ_EXECUTION_ENGINE","polars"),workspace_boundary=404,nested_upload=422,extra=extra);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--round',type=int,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--dist',type=Path,default=Path('/tmp/audit36-statistics-dist'));a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);run(a.round,a.output,a.dist)
