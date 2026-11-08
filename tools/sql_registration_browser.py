"""Real H2 JDBC query preview, table browser and explicit registration acceptance.

Requires the administrator-supplied H2 JAR; creates only a disposable local catalog.
"""
import argparse,json,os,shutil,socket,subprocess,sys,time,signal
from pathlib import Path
from tempfile import TemporaryDirectory
import httpx,jpype
from playwright.sync_api import sync_playwright,expect
from browser_inputs import select_value
from browser_help import verify_help
from browser_navigation import navigation_item
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jar',type=Path,default=ROOT/'.tools/h2-2.3.232.jar')
parser.add_argument('--static-dir',type=Path,default=Path(os.environ.get('PRISM_STATIC_DIR',str(ROOT/'frontend/dist'))))
parser.add_argument('--output',type=Path,default=ROOT/'.tools/acceptance/sql-registration')
args=parser.parse_args();jar=args.jar.resolve();args.output.mkdir(parents=True,exist_ok=True)
if not jar.is_file():parser.error('Supply --jar pointing to the H2 JDBC driver')
ko=json.loads((ROOT/'frontend/src/locales/ko.json').read_text());L=lambda text:ko.get(text,text)
expect.set_options(timeout=30000)
with TemporaryDirectory(prefix='prism-sql-registration-') as temporary:
 root=Path(temporary);url='jdbc:h2:file:'+str(root/'source')
 jpype.startJVM(classpath=[str(jar)],convertStrings=True);jpype.JClass('org.h2.Driver')
 connection=jpype.JClass('java.sql.DriverManager').getConnection(url,'sa','local-qa-only')
 statement=connection.createStatement();statement.execute('CREATE TABLE ORDERS(ID BIGINT, AMOUNT DOUBLE, EVENT_DATE DATE)')
 for i in range(1,121):statement.execute(f"INSERT INTO ORDERS VALUES ({i},{i*1.5},CURRENT_DATE)")
 for name in ['RETURNS',*[f'TABLE_{i:02}' for i in range(10)]]:statement.execute(f'CREATE TABLE {name}(ID BIGINT)')
 statement.execute('CREATE TABLE "Order Details"(ID BIGINT)');statement.execute('INSERT INTO "Order Details" VALUES (1)')
 statement.close();connection.close()
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 base=f'http://127.0.0.1:{port}';log=(args.output/'api.log').open('w');os.chmod(log.name,0o600)
 environment={**os.environ,'DATA_VIZ_MODE':'local','DATA_VIZ_DATA_DIR':str(root/'service'),'PRISM_JDBC_DRIVER_DIR':str(jar.parent),'PRISM_STATIC_DIR':str(args.static_dir.resolve()),'PYTHONPATH':str(ROOT/'backend'),'POLARS_MAX_THREADS':'2','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
 process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],env=environment,cwd=ROOT/'backend',stdout=log,stderr=subprocess.STDOUT)
 try:
  with httpx.Client(base_url=base,trust_env=False,timeout=30) as api:
   for _ in range(120):
    try:
     if api.get('/api/ready').status_code==200:break
    except httpx.HTTPError:pass
    time.sleep(.25)
   else:raise AssertionError('Disposable API did not start')
   profile=api.get('/api/me').json();profile['preferences'].update(language='ko',theme='system')
   api.patch('/api/me',json={k:profile[k] for k in ('display_name','preferences','revision')}).raise_for_status()
   tables=['PUBLIC.ORDERS','PUBLIC.RETURNS','PUBLIC.Order Details',*[f'PUBLIC.TABLE_{i:02}' for i in range(10)]]
   response=api.post('/api/admin/connections',json={'alias':'qa_jdbc','kind':'jdbc','settings':{'jar':jar.name,'driver_class':'org.h2.Driver','tables':tables},'secrets':{'jdbc_url':url,'username':'sa','password':'local-qa-only'}});response.raise_for_status()
   with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(locale='ko-KR',color_scheme='light',viewport={'width':1600,'height':1100},has_touch=True)
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(base+'/?view=work',wait_until='networkidle');page.locator('.hierarchical-navigation').wait_for(state='visible',timeout=30000);navigation_item(page,'데이터 관리').click()
    page.get_by_role('button',name='가져오기 / 연결',exact=True).click()
    select_value(page.get_by_role('combobox',name='등록된 연결',exact=True),'qa_jdbc')
    expect(page.get_by_role('spinbutton',name=L('자동 갱신 간격 (분)'),exact=True)).to_have_value('60')
    refresh=page.get_by_role('spinbutton',name=L('자동 갱신 간격 (분)'),exact=True)
    for invalid in ['0','1.5','43201']:
     refresh.fill(invalid);expect(page.get_by_role('button',name=L('Test SQL'),exact=True)).to_be_disabled()
    refresh.fill('60')
    table_browser=page.get_by_role('region',name=L('Available tables'),exact=True)
    expect(table_browser).to_be_visible();expect(table_browser.locator('li')).to_have_count(5)
    search=table_browser.get_by_role('searchbox',name=L('Search tables'),exact=True);search.fill('RETURNS')
    expect(table_browser.locator('li')).to_have_count(1)
    table_browser.get_by_role('button',name=L('Insert table {0}').replace('{0}','PUBLIC.RETURNS'),exact=True).click()
    sql=page.get_by_role('textbox',name='SQL',exact=True);expect(sql).to_have_value('SELECT * FROM "PUBLIC"."RETURNS"')
    search.fill('');table_browser.get_by_role('button',name=L('다음'),exact=True).click();expect(table_browser.locator('li')).to_have_count(5)
    table_browser.get_by_role('button',name=L('다음'),exact=True).click();expect(table_browser.locator('li')).to_have_count(3)
    search.fill('Order Details');table_browser.get_by_role('button',name=L('Insert table {0}').replace('{0}','PUBLIC.Order Details'),exact=True).click()
    expect(sql).to_have_value('SELECT * FROM "PUBLIC"."Order Details"')
    page.get_by_role('button',name=L('Test SQL'),exact=True).click();expect(page.get_by_role('button',name=L('Review registration'),exact=True)).to_be_enabled()
    search.fill('ORDERS');table_browser.get_by_role('button',name=L('Insert table {0}').replace('{0}','PUBLIC.ORDERS'),exact=True).click()
    # Editing a real query preserves its predicates when a table identifier is inserted.
    sql.fill('SELECT * FROM  WHERE ID >= 1');sql.evaluate('(node)=>node.setSelectionRange(14,14)')
    table_browser.get_by_role('button',name=L('Insert table {0}').replace('{0}','PUBLIC.ORDERS'),exact=True).click();expect(sql).to_have_value('SELECT * FROM "PUBLIC"."ORDERS" WHERE ID >= 1')
    sql.fill('SELECT * FROM PUBLIC.ORDERS WHERE ID >= :minimum')
    select_value(page.get_by_role('combobox',name=L('Value type'),exact=True),'integer')
    value=page.get_by_role('textbox',name=L('Value'),exact=True);value.fill('1')
    # Typed literals fail locally, before invoking the SQL endpoint.
    value.fill('1.5');expect(page.get_by_role('button',name=L('Test SQL'),exact=True)).to_be_disabled()
    expect(page.get_by_role('status').filter(has_text=':minimum')).to_contain_text('whole number')
    value.fill('1')
    review=page.get_by_role('button',name=L('Review registration'),exact=True)
    expect(review).to_be_disabled();assert api.get('/api/datasets').json()==[]
    def test_sql():
     page.get_by_role('button',name=L('Test SQL'),exact=True).click();expect(review).to_be_enabled()
    test_sql();assert api.get('/api/datasets').json()==[] and api.get('/api/managed-sources').json()==[]
    value.fill('2');expect(review).to_be_disabled();test_sql()
    sql.fill('SELECT * FROM PUBLIC.ORDERS WHERE ID >= :minimum ORDER BY ID');expect(review).to_be_disabled();value.fill('1');test_sql()
    page.get_by_role('textbox',name=L('결과 데이터셋 이름'),exact=True).fill('JDBC confirmed query')
    expect(review).to_be_enabled()
    page.locator('.management-drawer-body').evaluate('(node)=>node.scrollTop=0')
    page.screenshot(path=str(args.output/'query-preview.png'),full_page=True)
    review.click()
    confirmation=page.get_by_role('dialog',name=L('Review registration'),exact=True)
    expect(confirmation).to_contain_text('JDBC confirmed query');expect(confirmation).to_contain_text('qa_jdbc')
    expect(confirmation).to_contain_text(L('Test preview: {0} rows · {1} columns').replace('{0}','100').replace('{1}','3'))
    assert api.get('/api/datasets').json()==[] and api.get('/api/managed-sources').json()==[]
    page.keyboard.press('Escape');expect(confirmation).to_have_count(0);expect(review).to_be_focused()
    review.click();page.screenshot(path=str(args.output/'registration-light.png'),full_page=True)
    page.emulate_media(color_scheme='dark');expect(page.locator('html')).to_have_attribute('data-theme','dark')
    page.screenshot(path=str(args.output/'registration-dark.png'),full_page=True)
    page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    expect(confirmation.get_by_role('button',name=L('Confirm and register'),exact=True)).to_be_visible()
    page.screenshot(path=str(args.output/'registration-mobile.png'),full_page=True)
    page.set_viewport_size({'width':1600,'height':1100})
    # Fail the first build request after the durable registration was created.
    failed_refresh=[];refresh_calls=[]
    def fail_first_refresh(route):
     refresh_calls.append(route.request.url)
     if not failed_refresh:
      failed_refresh.append(True);route.fulfill(status=503,json={'detail':'Review fixture: first build unavailable'})
     elif len(refresh_calls)==2:
      # Reproduce the scheduler's 409 race, retaining one real build/version.
      identifier=route.request.url.split('/')[-2];source=api.get('/api/managed-sources/'+identifier).json()
      if not source['active_job'] and not source['current_version_id']:
       scheduled=api.post('/api/managed-sources/'+identifier+'/refresh',json={})
       if scheduled.status_code not in (202,409):scheduled.raise_for_status()
      route.fulfill(status=409,json={'detail':'Review fixture: scheduler already owns this build'})
     else:route.continue_()
    # Stabilize the injected first-request failure even if the real scheduler won.
    # Only the preflight state is hidden; the scheduler/build remains real.
    def first_registration_state(route):
     if route.request.method=='GET' and len(refresh_calls)<2:
      result=route.fetch();body=result.json();body.update(active_job=None,current_version_id=None);route.fulfill(response=result,json=body)
     else:route.continue_()
    page.route('**/api/managed-sources/*',first_registration_state)
    page.route('**/api/managed-sources/*/refresh',fail_first_refresh)
    confirmation.get_by_role('button',name=L('Confirm and register'),exact=True).click()
    expect(confirmation.get_by_role('alert')).to_contain_text('first build unavailable');expect(confirmation.get_by_role('button',name=L('Confirm and register'),exact=True)).to_be_enabled()
    assert len(api.get('/api/managed-sources').json())==1
    page.screenshot(path=str(args.output/'registration-retry.png'),full_page=True)
    # If build succeeds but loading the dataset fails, retry must not build again.
    source_id=api.get('/api/managed-sources').json()[0]['id'];failed_read=[]
    def fail_first_read(route):
     if not failed_read:
      failed_read.append(True);route.fulfill(status=503,json={'detail':'Review fixture: dataset readback unavailable'})
     else:route.continue_()
    page.route(base+'/api/datasets/'+source_id,fail_first_read)
    confirmation.get_by_role('button',name=L('Confirm and register'),exact=True).click()
    expect(confirmation.get_by_role('alert')).to_contain_text('readback unavailable')
    assert len(api.get('/api/datasets').json())==1
    confirmation.get_by_role('button',name=L('Confirm and register'),exact=True).click()


    expect(page.locator('.modeler-preview')).to_contain_text('120행',timeout=45000)
    sources=api.get('/api/managed-sources').json();assert len(sources)==1 and sources[0]['refresh_interval_seconds']==3600
    assert len(refresh_calls)==2,refresh_calls
    assert len(api.get('/api/managed-sources/'+source_id).json()['versions'])==1
    page.unroute('**/api/managed-sources/*/refresh',fail_first_refresh)
    assert api.get('/api/datasets/'+sources[0]['id']).json()['rows']==120
    # Snapshot mode also requires a fresh test and a separate final confirmation.
    page.get_by_role('checkbox',name=L('갱신 가능한 SQL 데이터셋으로 등록'),exact=True).uncheck()
    expect(review).to_be_disabled();page.get_by_role('textbox',name=L('결과 데이터셋 이름'),exact=True).fill('JDBC snapshot')
    test_sql();review.click();expect(confirmation).to_contain_text(L('Snapshot dataset'))
    confirmation.get_by_role('button',name=L('Confirm and register'),exact=True).click()
    expect(page.locator('.modeler-preview')).to_contain_text('120행',timeout=45000)
    assert len(api.get('/api/managed-sources').json())==1
    assert any(row['name']=='JDBC snapshot' and row['rows']==120 for row in api.get('/api/datasets').json())
    # Relative recipes bind a real DATE and remain recipes after registration.
    page.get_by_role('checkbox',name=L('갱신 가능한 SQL 데이터셋으로 등록'),exact=True).check()
    sql.fill('SELECT * FROM PUBLIC.ORDERS WHERE EVENT_DATE >= :start')
    select_value(page.get_by_role('combobox',name=L('Value source'),exact=True),'relative')
    relative=page.get_by_role('textbox',name=L('Relative date / time'),exact=True)
    relative.fill('toady -10d');expect(page.get_by_role('button',name=L('Test SQL'),exact=True)).to_be_disabled()
    relative.fill('today - 10d');page.get_by_role('spinbutton',name=L('자동 갱신 간격 (분)'),exact=True).fill('');test_sql()
    page.screenshot(path=str(args.output/'relative-parameter.png'),full_page=True)
    verify_help(page,L('Relative date / time'),'today',args.output,'relative')
    expect(page.locator('.management-drawer')).to_be_visible()
    review.click();expect(confirmation).to_contain_text('today - 10d');confirmation.get_by_role('button',name=L('Confirm and register'),exact=True).click()
    expect(page.locator('.modeler-preview')).to_contain_text('120행',timeout=45000)
    relative_source=next(row for row in api.get('/api/managed-sources').json() if api.get('/api/managed-sources/'+row['id']).json().get('parameters',{}).get('start',{}).get('source')=='relative')
    assert api.get('/api/managed-sources/'+relative_source['id']).json()['parameters']['start']['value']=='today - 10d'
    assert relative_source['refresh_interval_seconds'] is None
    # The same JDBC source supports a declared integer cursor and bounded storage.
    sql.fill('SELECT * FROM PUBLIC.ORDERS');test_sql()
    page.get_by_text(L('Incremental refresh (pilot)'),exact=True).click()
    page.get_by_role('checkbox',name=L('Extract appended rows with an integer cursor'),exact=True).check()
    select_value(page.get_by_role('combobox',name=L('Unique append-only key'),exact=True),'ID')
    select_value(page.get_by_role('combobox',name=L('Integer watermark'),exact=True),'ID')
    page.get_by_role('spinbutton',name=L('Maximum retained rows'),exact=True).fill('10')
    page.get_by_role('spinbutton',name=L('Retention period (days)'),exact=True).fill('7')
    select_value(page.get_by_role('combobox',name=L('Retention time column'),exact=True),'EVENT_DATE')
    page.get_by_role('checkbox',name=L('I confirm existing rows are immutable and keys are unique.'),exact=True).check()
    expect(review).to_be_enabled()
    preview_heading=page.locator('.modeler-preview>h2');expect(preview_heading).to_be_visible()
    bounds=preview_heading.bounding_box();assert bounds and 88<=bounds['y']<500,bounds
    page.screenshot(path=str(args.output/'incremental-retention.png'),full_page=True)
    verify_help(page,L('Data retention'),'워터마크',args.output,'retention')
    expect(page.get_by_role('checkbox',name=L('I confirm existing rows are immutable and keys are unique.'),exact=True)).to_be_checked()
    expect(page.locator('.management-drawer')).to_be_visible()
    review.click();expect(confirmation).to_contain_text(L('Maximum retained rows'))
    confirmation.get_by_role('button',name=L('Confirm and register'),exact=True).click()
    expect(page.locator('.modeler-preview')).to_contain_text('10행',timeout=45000)
    bounded=next(row for row in api.get('/api/managed-sources').json() if row.get('incremental'))
    assert bounded['incremental']['retention']=={'max_rows':10,'max_age_days':7,'time_column':'EVENT_DATE'}
    connection=jpype.JClass('java.sql.DriverManager').getConnection(url,'sa','local-qa-only')
    statement=connection.createStatement()
    for index in range(121,126):statement.execute(f'INSERT INTO ORDERS VALUES ({index},{index*1.5},CURRENT_DATE)')
    statement.close();connection.close()
    response=api.post('/api/managed-sources/'+bounded['id']+'/refresh',json={});response.raise_for_status();job=response.json();deadline=time.monotonic()+45
    while job['status'] not in {'succeeded','failed','cancelled'}:
     assert time.monotonic()<deadline;time.sleep(.1);job=api.get('/api/jobs/'+job['id']).json()
    assert job['status']=='succeeded',job.get('error')
    data=api.post('/api/datasets/'+bounded['id']+'/query',json={'columns':['ID'],'limit':20}).json()
    assert sorted(row['ID'] for row in data['rows'])==list(range(116,126))
    detail=api.get('/api/managed-sources/'+bounded['id']).json()
    assert detail['incremental_state']['cursor']=={'watermark':'125','key':'125'}
    assert detail['history'][0]['incremental_refresh']['removed_rows']==5
    page.get_by_role('checkbox',name=L('Extract appended rows with an integer cursor'),exact=True).uncheck()
    sql.fill('SELECT * FROM PUBLIC.ORDERS WHERE ID < 0');page.get_by_role('button',name=L('Test SQL'),exact=True).click()
    expect(page.locator('.sql-dataset').get_by_role('alert')).to_be_visible();expect(review).to_be_disabled()
    assert not errors,errors
    (args.output/'result.json').write_text(json.dumps({'jdbc':'H2 2.3.232 actual file database','source_rows':120,'default_sql_refresh_seconds':3600,'explicit_manual_refresh':True,'preview_rows':100,'allowed_tables':13,'table_search_and_insert':True,'sql_and_parameter_retest':True,'no_creation_before_confirmation':True,'managed_and_snapshot':True,'empty_preview_blocked':True,'relative_recipe_and_date_binding':True,'incremental_retention':{'max_rows':10,'max_age_days':7,'cursor':125,'removed_rows':5},'themes':['light','dark'],'mobile_width':390,'browser_errors':errors},indent=2)+'\n')
    browser.close()
 finally:
  process.terminate()
  try:process.wait(timeout=15)
  except subprocess.TimeoutExpired:
   process.kill();process.wait(timeout=5);raise AssertionError('JDBC API did not terminate gracefully; inspect api.log')
  finally:log.close()
  # Current uvicorn re-raises SIGTERM after completing its graceful lifespan.
  assert process.returncode in (0,-signal.SIGTERM),f'JDBC API exited with {process.returncode}; inspect api.log'
  shutdown_log=(args.output/'api.log').read_text()
  assert 'Application shutdown complete.' in shutdown_log and 'Fatal Python error:' not in shutdown_log,'JDBC API did not shut down cleanly; inspect api.log'
print('PASS: actual JDBC preview, searchable tables, changed-query retest, explicit confirmation, managed/snapshot registration, empty result, themes and mobile.')
