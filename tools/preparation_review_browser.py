"""Disposable preparation review: real DAG, multi-source, rollback and isolated Python.

Use --python for the configured local Docker runner. --extended also checks ports.
"""
import io,json,os,subprocess,sys
from playwright.sync_api import sync_playwright,expect
import agent_questions_browser as harness
from browser_navigation import navigation_item
from browser_inputs import open_node_properties, select_value
USE_PYTHON=False
EXTENDED=False
PYTHON_FLAVOR="lazy"


def run(url,provider,out,rows):
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
  p=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];requests=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('request',lambda r:requests.append(r.post_data_json) if r.method=='POST' and '/prepare?' in r.url else None)
  labels=json.loads((harness.ROOT/'frontend/src/locales/ko.json').read_text());L=lambda key:labels.get(key,key)
  me=p.request.get(url+'/api/me').json();me['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  assert p.request.patch(url+'/api/me',data={k:me[k] for k in ['display_name','preferences','revision']}).ok
  def upload(name,content):
   response=p.request.post(url+'/api/datasets',multipart={'file':{'name':name,'mimeType':'text/csv','buffer':content.encode()}},timeout=120000);assert response.ok,response.text();return response.json()
  source=upload('Preparation orders.csv','amount,cost,region,day\n'+''.join(f'{100+i},30,{["Seoul","Busan"][i%2]},20261015135204\n' for i in range(2400)))
  lookup=upload('Preparation lookup.csv','region,tier\nSeoul,Capital\nBusan,South\n')
  def shot(name):
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
   p.screenshot(path=str(out/name))
  dialog=p.get_by_role('dialog',name=L('Node settings'),exact=True)
  palette=p.locator('.preparation-palette')
  def add(name,drag=False):
   button=palette.get_by_role('button',name=name,exact=True)
   if drag:button.drag_to(p.locator('.dag-canvas'),target_position={'x':350,'y':160})
   else:button.click()
   expect(dialog).to_be_visible()
  def output(name):open_node_properties(dialog);dialog.get_by_label('출력 데이터셋 이름 (비우면 중간 노드)',exact=True).fill(name)
  def apply():
   dialog.get_by_role('button',name=L('Apply node settings'),exact=True).click();expect(dialog).to_have_count(0);p.get_by_role('button',name='자동 정렬',exact=True).click();p.wait_for_timeout(200)
  def cancel():dialog.get_by_role('button',name='취소',exact=True).click();expect(dialog).to_have_count(0)
  def active():return p.locator('.react-flow__node.selected').first.get_attribute('data-id')
  def select(identifier):p.locator(f'.react-flow__node[data-id="{identifier}"] .dag-card-heading strong').click()
  def editor(identifier):select(identifier);p.get_by_role('button',name=L('Node settings'),exact=True).click()
  def preview():
   p.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click();expect(p.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_be_visible(timeout=60000)
  def download():
   with p.expect_download() as event:p.get_by_role('button',name='전처리 설정 다운로드',exact=True).click()
   return json.loads(open(event.value.path()).read())
  try:
   p.goto(url+'/?view=work');navigation_item(p,'데이터 전처리').click();select_value(p.get_by_label('전처리 원본 데이터셋',exact=True),source['id'])
   expect(p.locator('.dag-card.source')).to_have_count(1);expect(p.locator('.workspace-context strong')).to_have_text(source['name']);shot('01-empty-workflow.png')
   # Invalid merge/source/code forms are stopped before any job is submitted.
   for label in ['Join','데이터셋 소스','Python 전처리']:
    add(label);expect(dialog.get_by_role('button',name=L('Apply node settings'),exact=True)).to_be_disabled();shot('02-'+{'Join':'join','데이터셋 소스':'source','Python 전처리':'python'}[label]+'-validation.png');cancel()
   add('계산 컬럼',drag=True);expect(dialog.get_by_role('button',name=L('Apply node settings'),exact=True)).to_be_disabled();cancel();expect(p.locator('.dag-card.gui')).to_have_count(0)
   add('계산 컬럼',drag=True);dialog.get_by_label('결과 컬럼 이름 ',exact=True).fill('profit');dialog.get_by_role('textbox',name='계산 수식 · 직접 편집 가능',exact=True).fill('col("amount") - col("cost")');output('Prepared profit');shot('03-calculation-settings.png');apply();calc=active()
   preview();expect(p.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_contain_text('profit');expect(p.locator('.dag-results')).to_have_count(0);shot('04-preview.png')
   p.get_by_role('button',name='선택 출력 생성',exact=True).click();expect(p.locator('.dag-created')).to_have_count(1,timeout=60000)
   editor(calc);open_node_properties(dialog);dialog.get_by_label('선택한 노드 이름',exact=True).fill('Discarded edit');cancel()
   expect(p.locator('.dag-created')).to_have_count(1);expect(p.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_be_visible();assert 'Discarded edit' not in download()['graph'][0]['name']
   add('행 필터');cancel();expect(p.locator('.dag-created')).to_have_count(1);expect(p.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_be_visible()
   # Failed intermediate previews must not create a fake failed output or retry action.
   add('계산 컬럼');dialog.get_by_label('결과 컬럼 이름 ',exact=True).fill('temporary');dialog.get_by_role('textbox',name='계산 수식 · 직접 편집 가능',exact=True).fill('col("not_present")');apply()
   p.get_by_role('button',name='선택 노드까지 미리보기',exact=True).click();expect(p.get_by_role('region',name=L('Preview of selected node')).get_by_role('alert')).to_be_visible(timeout=60000)
   expect(p.get_by_role('button',name='실패한 출력만 재시도',exact=True)).to_have_count(0);expect(p.locator('.dag-results')).to_have_count(0);p.get_by_role('region',name=L('Preview of selected node')).get_by_role('alert').scroll_into_view_if_needed();shot('04b-preview-error.png')
   p.get_by_role('button',name='선택 노드 삭제',exact=True).click()
   # A different selected node never displays the previous node's preview.
   select('source');expect(p.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_have_count(0)
   add('데이터셋 소스');select_value(dialog.get_by_label('추가 소스 데이터셋',exact=True),lookup['id']);expect(dialog.get_by_label('선택한 노드 이름',exact=True)).to_have_value(lookup['name']);apply();extra=active()
   add('Join');select_value(dialog.get_by_label('입력 노드',exact=True),calc);select_value(dialog.get_by_label('오른쪽 입력 노드',exact=True),extra)
   dialog.get_by_role('group',name='왼쪽 Join 키',exact=True).get_by_label('region',exact=True).check();expect(dialog.get_by_role('button',name=L('Apply node settings'),exact=True)).to_be_disabled()
   dialog.get_by_role('group',name='오른쪽 Join 키',exact=True).get_by_label('region',exact=True).check();expect(dialog.get_by_role('list',name=L('Join key pairs'),exact=True)).to_contain_text('region');output('Prepared join');shot('05-join-pairs.png');apply();joined=active();preview()
   expect(p.locator('.prepare-preview')).to_contain_text('tier')
   add('행 필터');dialog.get_by_role('textbox',name='필터 조건 · 직접 편집 가능',exact=True).fill('col("profit") >= 1000');output('Prepared high');apply();high=active()
   add('Concat');expect(dialog.get_by_role('button',name=L('Apply node settings'),exact=True)).to_be_disabled();select_value(dialog.get_by_label('오른쪽 입력 노드',exact=True),high);output('Prepared concat');shot('06-concat-settings.png');apply();concat=active()
   python_id=None
   if USE_PYTHON:
    add('Python 전처리');python_code='import pandas as pd\ndata = pd.read_parquet("/input/source.parquet")\nresult = data.assign(adjusted=data["profit"]+1)' if PYTHON_FLAVOR=='pandas' else 'result = df.with_columns((pl.col("profit") + 1).alias("adjusted"))'+('.collect()' if PYTHON_FLAVOR=='eager' else '');dialog.get_by_role('textbox',name='전처리 Python 코드',exact=True).fill(python_code)
    timeout=dialog.get_by_label('Python 실행 제한 시간 (초)',exact=True);timeout.fill('0');expect(dialog.get_by_role('button',name=L('Apply node settings'),exact=True)).to_be_disabled();timeout.fill('60');output('Prepared Python');shot('07-python-settings.png');apply();python_id=active();preview();expect(p.locator('.prepare-preview')).to_contain_text('adjusted')
    add('행 필터');select_value(dialog.get_by_label('왼쪽 컬럼',exact=True),'adjusted');dialog.get_by_label('비교 값',exact=True).fill('1001');dialog.get_by_role('button',name='수식 적용',exact=True).click();shot('07b-python-column-in-gui.png');cancel();expect(p.get_by_role('grid',name='전처리 표본 미리보기',exact=True)).to_be_visible()
   # One submission is deliberately rejected; successful independent outputs survive.
   select('source');add('계산 컬럼');dialog.get_by_label('결과 컬럼 이름 ',exact=True).fill('retry_flag');dialog.get_by_role('textbox',name='계산 수식 · 직접 편집 가능',exact=True).fill('1');output('Prepared retry');apply();retry_id=active()
   rejected=[]
   def reject(route):
    if route.request.post_data_json.get('target')==retry_id and not rejected:rejected.append(True);route.fulfill(status=500,json={'detail':'Expected review fixture rejection'})
    else:route.continue_()
   p.route('**/api/datasets/*/prepare?*',reject)
   p.get_by_role('button',name='모든 출력 데이터셋 생성',exact=True).click();expected=5 if USE_PYTHON else 4
   expect(p.locator('.dag-created')).to_have_count(expected,timeout=120000);expect(p.get_by_role('button',name='실패한 출력만 재시도',exact=True)).to_be_enabled(timeout=120000);p.locator('.dag-results').scroll_into_view_if_needed();shot('08-independent-results.png')
   p.unroute('**/api/datasets/*/prepare?*',reject);before=len(requests);p.get_by_role('button',name='실패한 출력만 재시도',exact=True).click();expect(p.locator('.dag-created')).to_have_count(expected+1,timeout=60000)
   assert [request['target'] for request in requests[before:]]==[retry_id]
   config=download();(out/'workflow.json').write_text(json.dumps(config,indent=2)+'\n');assert len(config['graph'])==(7 if USE_PYTHON else 6)
   all_data=p.request.get(url+'/api/datasets').json();latest={item['name']:item for item in all_data if item['name'].startswith('Prepared ')}
   assert latest['Prepared profit']['rows']==2400 and latest['Prepared join']['rows']==2400 and latest['Prepared high']['rows']==1470 and latest['Prepared concat']['rows']==2940
   if USE_PYTHON:assert latest['Prepared Python']['rows']==2940
   info=p.request.get(url+'/api/datasets/'+latest['Prepared join']['id']).json();assert {d['dataset_id'] for d in info['pinned_dependencies']}=={source['id'],lookup['id']}
   # Source choices and downloaded graph can reconstruct every branch.
   select_value(p.get_by_label('전처리 원본 데이터셋',exact=True),latest['Prepared concat']['id']);p.get_by_role('button',name=L('Edit preprocessing workflow'),exact=True).click()
   expect(p.get_by_label('전처리 원본 데이터셋',exact=True)).to_have_attribute('data-value',source['id']);assert len(download()['graph'])==len(config['graph'])
   select(joined);p.get_by_role('button',name='선택 노드 삭제',exact=True).click();after=download();assert all(n['id']!=joined for n in after['graph']);assert next(n for n in after['graph'] if n['id']==high)['parent']==calc
   select_value(p.get_by_label('전처리 원본 데이터셋',exact=True),latest['Prepared concat']['id']);p.get_by_role('button',name=L('Edit preprocessing workflow'),exact=True).click()
   p.get_by_role('button',name='자동 정렬',exact=True).click();p.wait_for_timeout(250);expect(p.locator('.workspace-context strong')).to_have_text(source['name'])
   for theme in ['light','dark']:
    for width in [1600,780,390]:
     p.set_viewport_size({'width':width,'height':1100});p.evaluate("theme=>{document.documentElement.dataset.theme=theme;window.scrollTo({top:0,behavior:'instant'})}",theme);p.wait_for_timeout(150);shot(f'09-workflow-{theme}-{width}.png')
   p.set_viewport_size({'width':1600,'height':1100});editor(joined)
   for width in [1600,780,390]:
    p.set_viewport_size({'width':width,'height':1100});shot(f'10-join-editor-{width}.png');box=dialog.bounding_box();assert box['x']>=0 and box['x']+box['width']<=width+1
   cancel();assert not errors,errors
   (out/'result.json').write_text(json.dumps({'rows':2400,'datasets':2,'graph_nodes':len(config['graph']),'outputs':expected+1,'python_docker':USE_PYTHON,'rollback_preserved_preview_and_outputs':True,'selection_clears_stale_preview':True,'join_pairs':True,'concat_rows':2940,'source_lineage':True,'retry_only_failed':True,'restored_graph':True,'delete_reconnects':True,'source_context_synchronized':True,'preview_separate_from_build_status':True,'page_errors':errors},indent=2)+'\n')
   print('PASS: drag/drop, typed preflight, rollback/results, multi-source Join/Concat, isolated Python, independent outputs/retry, restore/delete, responsive editors')
  except Exception:
   p.screenshot(path=str(out/'failure.png'),full_page=True);raise
  finally:browser.close()
 if EXTENDED:subprocess.run([sys.executable,str(harness.ROOT/'tools/preparation_connections_browser.py'),'--url',url],check=True)

if __name__=='__main__':
 if '--python' in sys.argv:
  USE_PYTHON=True;sys.argv.remove('--python');os.environ.update(PRISM_PYTHON_PREP_BACKEND='docker',PRISM_PYTHON_PREP_IMAGE='prism-python-preparation:dev')
 if '--extended' in sys.argv:EXTENDED=True;sys.argv.remove('--extended')
 harness.run_browser=run;harness.main()
