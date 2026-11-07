"""Real PostgreSQL UI lifecycle. Requires disposable loopback API and prism_qa DB.

--reader-file is a private JSON file containing dsn; --admin-env-file contains
POSTGRES_PASSWORD. Credentials are never written to reports or screenshots.
The fixture table public.orders must have been created in the disposable DB.
"""
import argparse,json,time
from pathlib import Path
from urllib.parse import urlsplit
import psycopg
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_inputs import select_value

def check_query_boundaries(request,base,alias,dsn):
    """Exercise actual driver cancellation plus admission/credential boundaries."""
    def finish(response):
        value=response.json()
        if response.status!=202:return value
        for _ in range(200):
            current=request.get(base+'/api/jobs/'+value['id']).json()
            if current['status'] in {'succeeded','failed','cancelled'}:return current
            time.sleep(.1)
        raise RuntimeError('Boundary check job did not finish')
    spec={'connection':alias,'name':'PostgreSQL boundary checks','sql':'SELECT order_id FROM public.orders','parameters':{},'timezone':'UTC','timeout_seconds':60}
    outcomes={}
    for key,query,code in [('unlisted_table','SELECT * FROM pg_catalog.pg_user',403),('mutation','DELETE FROM public.orders',422),('missing_parameter','SELECT order_id FROM public.orders WHERE order_date >= :dt',422)]:
        response=request.post(base+'/api/connectors/query/test',data={**spec,'sql':query})
        assert response.status==code,(key,response.status)
        assert dsn not in response.text()
        outcomes[key]=code
    dynamic={**spec,'sql':'SELECT order_id FROM public.orders WHERE order_date >= :dt','parameters':{'dt':{'source':'today','offset_days':-730,'format':'native'}}}
    result=finish(request.post(base+'/api/connectors/query/test',data=dynamic))
    assert result['status']=='succeeded'
    value=result['result'].get('value',result['result'])
    assert len(value['rows'])==100 and value['parameters']['dt']
    outcomes['execution_date_parameter']=value['parameters']['dt']
    started=time.monotonic()
    result=finish(request.post(base+'/api/connectors/query/test',data={**spec,'timeout_seconds':1,'sql':'SELECT COUNT(*) AS total FROM public.orders a CROSS JOIN public.orders b CROSS JOIN public.orders c'}))
    assert result['status']=='failed',result['status']
    assert dsn not in json.dumps(result) and 'Driver details are withheld' in str(result['error'])
    elapsed=time.monotonic()-started
    assert elapsed<10,elapsed
    outcomes['statement_timeout_seconds']=round(elapsed,3)
    # A failed probe must not disclose credentials or prevent a subsequent good query.
    bad_alias=alias+'_bad'
    bad_dsn=dsn.replace(urlsplit(dsn).password or '', 'intentionally_wrong_qa_password',1)
    response=request.post(base+'/api/admin/connections',data={'alias':bad_alias,'kind':'postgres','settings':{'tables':['public.orders']},'secrets':{'dsn':bad_dsn},'timeout_seconds':2})
    assert response.ok
    row=response.json()
    result=finish(request.post(base+'/api/admin/connections/'+bad_alias+'/test',data={'revision':row['revision']}))
    assert result['status']=='failed' and bad_dsn not in json.dumps(result)
    assert 'intentionally_wrong_qa_password' not in json.dumps(result)
    assert request.delete(base+'/api/admin/connections/'+bad_alias,data={'revision':row['revision']}).ok
    outcomes['wrong_credentials']='safe failure; temporary connection removed'
    result=finish(request.post(base+'/api/connectors/query/test',data=spec))
    assert result['status']=='succeeded'
    outcomes['recovery_after_timeout']=True
    return outcomes

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    parser.add_argument('--reader-file',type=Path,required=True)
    parser.add_argument('--admin-env-file',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    base=args.url.rstrip('/')
    if not base.startswith(('http://127.0.0.1:','http://localhost:')):parser.error('Disposable loopback API required')
    dsn=json.loads(args.reader_file.read_text())['dsn']
    address=urlsplit(dsn)
    if address.hostname not in {'127.0.0.1','localhost'} or address.path!='/prism_qa':parser.error('Disposable loopback prism_qa database required')
    env=dict(line.split('=',1) for line in args.admin_env_file.read_text().splitlines())
    args.output.mkdir(parents=True,exist_ok=True)
    checks=[];errors=[]
    with psycopg.connect(host=address.hostname,port=address.port,dbname='prism_qa',user='postgres',password=env['POSTGRES_PASSWORD'],autocommit=True) as admin:
        initial=admin.execute('SELECT count(*) FROM public.orders').fetchone()[0]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
            p=browser.new_page(viewport={'width':1440,'height':1000},locale='ko-KR')
            p.on('pageerror',lambda error:errors.append(str(error)))
            def click(target):target.aria_snapshot();target.click()
            def shot(name):
                viewport=p.locator('.dataset-viewport:visible')
                if viewport.count():
                    expect(viewport.first).to_have_attribute('aria-busy','false',timeout=30000)
                    expect(viewport.first.locator('[data-cell-row="0"][data-cell-column="0"]')).to_have_text('1',timeout=30000)
                p.screenshot(path=str(args.output/(name+'.png')),animations='disabled')
            def get(path):
                response=p.request.get(base+path);assert response.ok,response.status
                return response.json()
            def post(path,body):
                response=p.request.post(base+path,data=body);assert response.ok,response.status
                return response.json()
            def wait(job):
                for _ in range(600):
                    current=get('/api/jobs/'+job['id'])
                    if current['status'] in {'succeeded','failed'}:
                        assert current['status']=='succeeded',str(current.get('error','Job failed')).replace(dsn,'[redacted]')
                        return current
                    time.sleep(.1)
                raise RuntimeError('QA job did not finish')
            profile=get('/api/me');profile['preferences'].update(language='ko',theme='light',navigation_position='top',auto_recommend=False)
            assert p.request.patch(base+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
            p.goto(base+'/?view=work')
            navigation_item(p,'데이터 관리').click()
            click(p.get_by_role('button',name='설정 열기',exact=True))
            dialog=p.get_by_role('dialog',name='설정',exact=True)
            click(dialog.get_by_role('button',name='데이터 연결',exact=True))
            click(dialog.get_by_role('button',name='연결 추가',exact=True))
            alias='qa_postgres_'+str(time.time_ns())[-10:]
            dialog.get_by_role('textbox',name='연결 이름',exact=True).fill(alias)
            select_value(dialog.get_by_role('combobox',name='연결 유형',exact=True),'postgres')
            expect(dialog.get_by_label('제한 시간 (초)',exact=True)).to_have_value('60')
            dialog.get_by_label('허용 테이블 / 리소스',exact=False).fill('public.orders')
            secret=dialog.get_by_label('연결 URI',exact=False)
            expect(secret).to_have_attribute('type','password')
            secret.fill(dsn)
            click(dialog.get_by_role('button',name='저장',exact=True))
            expect(dialog.get_by_text('연결을 저장했습니다. 데이터 관리에서 사용할 수 있습니다.',exact=True)).to_be_visible(timeout=30000)
            expect(secret).to_have_value('')
            public=get('/api/admin/connections')
            assert dsn not in json.dumps(public)
            click(dialog.get_by_role('button',name='연결 테스트',exact=True))
            expect(dialog.get_by_role('status').filter(has_text='연결 테스트 통과')).to_be_visible(timeout=30000)
            checks.append('UI registration, default 60s, secret not returned, real connection probe')
            dialog.get_by_role('status').filter(has_text='연결 테스트 통과').scroll_into_view_if_needed()
            shot('01-postgres-connection')
            click(dialog.get_by_role('button',name='설정 닫기',exact=True))
            click(p.get_by_role('button',name='가져오기 / 연결',exact=True))
            select_value(p.get_by_role('combobox',name='등록된 연결',exact=True),alias)
            name='PostgreSQL 실제 연결 검증 '+alias[-10:]
            p.get_by_label('결과 데이터셋 이름',exact=True).fill(name)
            query='SELECT * FROM public.orders WHERE order_date >= :dt ORDER BY order_id'
            p.get_by_role('textbox',name='SQL',exact=True).fill(query)
            select_value(p.get_by_role('combobox',name='값 기준',exact=True),'literal')
            select_value(p.get_by_role('combobox',name='값 자료형',exact=True),'date')
            p.get_by_role('textbox',name='값',exact=True).fill('2026-01-01')
            expect(p.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_disabled()
            with p.expect_response(lambda r:r.url.endswith('/connectors/query/test')) as response:
                click(p.get_by_role('button',name='SQL 테스트',exact=True))
            preview=response.value.json();assert response.value.ok
            if response.value.status==202:
                preview=wait(preview)['result']
                preview=preview.get('value',preview)
            assert len(preview['rows'])==100
            expect(p.get_by_role('button',name='등록 내용 확인',exact=True)).to_be_enabled(timeout=30000)
            p.get_by_role('checkbox',name='갱신 가능한 SQL 데이터셋으로 등록',exact=True).check()
            shot('02-postgres-sql-preview')
            with p.expect_response(lambda r:r.url.endswith('/managed-sources') and r.request.method=='POST') as created:
                click(p.get_by_role('button',name='등록 내용 확인',exact=True))
                click(p.get_by_role('dialog',name='등록 내용 확인',exact=True).get_by_role('button',name='확정하여 등록',exact=True))
            source=created.value.json();assert created.value.ok
            expect(p.locator('.dataset-list button').filter(has_text=name)).to_be_visible(timeout=60000)
            source=get('/api/managed-sources/'+source['id'])
            dataset_id=source['id']
            assert dataset_id,source.keys()
            dataset=get('/api/datasets/'+dataset_id)
            assert dataset['rows']==initial,dataset['rows']
            types={column['name']:column['dtype'] for column in dataset['columns']}
            checks.append('Actual bound date parameter, preview 100 rows, online dataset full extraction')
            labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text())
            click(p.get_by_role('button',name=labels['Inspect created dataset'],exact=True))
            expect(p.locator('.management-drawer-backdrop')).to_have_count(0)
            navigation_item(p,'데이터 탐색').click()
            click(p.locator('.dataset-list button').filter(has_text=name))
            expect(p.locator('.dataset-viewport').get_by_role('grid')).to_have_attribute('aria-rowcount',str(initial+1),timeout=30000)
            shot('03-postgres-explorer')
            # The source changes in the actual DB, then the service refreshes its stored version.
            admin.execute("INSERT INTO public.orders VALUES (12001, '2026-02-01 12:00:00+00', '2026-02-01', 'QA_NEW', 9876.5, true, NULL, 'refresh verification')")
            job=wait(post('/api/managed-sources/'+source['id']+'/refresh',{}))
            refreshed=get('/api/managed-sources/'+source['id'])
            next_id=refreshed['id']
            actual=get('/api/datasets/'+next_id)
            assert actual['rows']==initial+1,actual['rows']
            assert refreshed['current_version_id']!=source['current_version_id']
            checks.append('Source INSERT then actual refresh increases row count and creates a successful version')
            p.reload();navigation_item(p,'데이터 탐색').click()
            click(p.locator('.dataset-list button').filter(has_text=name))
            expect(p.locator('.dataset-viewport').get_by_role('grid')).to_have_attribute('aria-rowcount',str(initial+2),timeout=30000)
            shot('04-postgres-refreshed')
            boundaries=check_query_boundaries(p.request,base,alias,dsn)
            assert admin.execute('SELECT count(*) FROM public.orders').fetchone()[0]==initial+1
            assert not errors,errors
            (args.output/'result.json').write_text(json.dumps({'postgres_version':admin.execute('SHOW server_version').fetchone()[0],'initial_rows':initial,'refreshed_rows':actual['rows'],'column_types':types,'checks':checks,'boundaries':boundaries,'page_errors':errors},ensure_ascii=False,indent=2)+'\n')
            browser.close()
    print('PASS: actual PostgreSQL UI registration, SELECT parameter, import, source change and refresh')

if __name__=='__main__':main()
