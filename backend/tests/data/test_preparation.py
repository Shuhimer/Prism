import json
import os
from pathlib import Path
import time
import pandas as pd
import polars as pl
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import preparation as prep, storage, execution, jobs
from app.query_models import TableQuery
from app.main import app


@pytest.fixture
def source(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    return storage.save('원본',pd.DataFrame({'매출':[10.,20.,30.],'비용':[2.,0.,5.],'지역':[' SEOUL ','BUSAN','SEOUL'],'결측':[None,2.,3.]}))


def recipe(source,steps,**kwargs):
    return prep.Recipe(name='전처리 결과',expected_version=source['id'],steps=steps,**kwargs)


def test_ordered_gui_materializes_new_dataset_and_keeps_original(source):
    request=recipe(source,[{'kind':'calculate','output':'이익','expression':'col("매출") - col("비용")'},
        {'kind':'calculate','output':'비율','expression':'col("매출") / col("비용")'},
        {'kind':'trim','column':'지역'},{'kind':'replace','column':'지역','find':'SEOUL','replacement':'서울'},
        {'kind':'fill_null','column':'결측','value':0}, {'kind':'rename','column':'이익','output':'순이익'}])
    preview=prep.run(source['id'],request.model_dump(),True)
    assert preview['rows'][0]['순이익']==8 and preview['rows'][1]['비율'] is None
    result=prep.run(source['id'],request.model_dump())
    assert result['id']!=source['id'] and result['rows']==3
    rows=execution.query(result['id'],TableQuery())['rows']
    assert rows[0]['지역']=='서울' and rows[0]['결측']==0
    assert '순이익' not in storage.get(source['id'])['preview'][0]
    lineage=storage.get(result['id'])['preparation']
    assert lineage['source_version']==source['id'] and lineage['recipe']['steps'][0]['kind']=='calculate'


@pytest.mark.parametrize('expression',['__import__("os").system("true")','col("매출").__class__','open("/etc/passwd")','[x for x in range(4)]','2 ** 10000000'])
def test_formula_never_executes_python(source,expression):
    with pytest.raises(HTTPException):prep.run(source['id'],recipe(source,[{'kind':'calculate','output':'x','expression':expression}]).model_dump(),True)


def test_schema_collisions_bad_types_and_order_are_checked(source):
    with pytest.raises(HTTPException):prep.run(source['id'],recipe(source,[{'kind':'calculate','output':'매출','expression':'1'}]).model_dump())
    with pytest.raises(HTTPException):prep.run(source['id'],recipe(source,[{'kind':'replace','column':'매출','find':'1'}]).model_dump())
    request=recipe(source,[{'kind':'calculate','output':'매출','expression':'col("매출") * 2','overwrite':True},
                          {'kind':'filter','expression':'col("매출") >= 40'}, {'kind':'drop','column':'비용'}])
    rows=prep.run(source['id'],request.model_dump(),True)['rows']
    assert len(rows)==2 and rows[0]['매출']==40 and '비용' not in rows[0]
    with pytest.raises(HTTPException):prep.run(source['id'],{**request.model_dump(),'expected_version':'outdated'})


def test_preview_does_not_claim_full_data_success_or_create_dataset(tmp_path,source):
    wide=storage.save('late error',pd.DataFrame({'number':['1']*1001+['invalid']}))
    request=recipe(wide,[{'kind':'cast','column':'number','dtype':'integer'}])
    count=len(storage.list_datasets())
    preview=prep.run(wide['id'],request.model_dump(),True)
    assert preview['sampled'] and len(preview['rows'])==100
    assert len(storage.list_datasets())==count
    with pytest.raises(HTTPException):prep.run(wide['id'],request.model_dump())
    assert len(storage.list_datasets())==count


def poll(client,job):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        response=client.get('/api/jobs/'+job['id']);assert response.status_code==200,response.text
        value=response.json()
        if value['status'] in {'succeeded','failed'}:return value
        time.sleep(.02)
    raise AssertionError('job timeout')


def test_http_preview_create_and_disabled_python_are_explicit(source,monkeypatch):
    monkeypatch.setenv('PRISM_PYTHON_PREP_BACKEND','disabled')
    request=recipe(source,[{'kind':'upper','column':'지역'}]).model_dump()
    with TestClient(app) as client:
        assert not client.get('/api/preparation/capabilities').json()['python']
        response=client.post(f'/api/datasets/{source["id"]}/prepare?preview=true',json=request)
        assert response.status_code==202,response.text
        job=poll(client,response.json());assert job['status']=='succeeded',job
        assert job['result']['value']['source_version']==source['id']
        response=client.post(f'/api/datasets/{source["id"]}/prepare',json=request)
        job=poll(client,response.json());assert job['status']=='succeeded',job
        assert client.get('/api/datasets/'+job['result']['dataset_id']).json()['rows']==3
        response=client.post(f'/api/datasets/{source["id"]}/prepare',json={**request,'mode':'python','code':'result = df'})
        assert response.status_code==503


@pytest.fixture
def docker_source(source,monkeypatch):
    if os.environ.get('PRISM_RUN_PYTHON_CONTAINER_TESTS')!='1':pytest.skip('Build prism-python-preparation:dev and enable explicit container tests')
    monkeypatch.setenv('PRISM_PYTHON_PREP_BACKEND','docker')
    monkeypatch.setenv('PRISM_PYTHON_PREP_IMAGE','prism-python-preparation:dev')
    monkeypatch.setenv('PRISM_TEST_SERVER_SECRET','never-forward-this')
    return source


def test_real_python_container_polars_and_pandas(docker_source):
    for code in ['result = df.with_columns((pl.col("매출") - pl.col("비용")).alias("이익"))',
                 'data = pd.read_parquet("/input/source.parquet")\nresult = data.assign(이익=data["매출"] - data["비용"])']:
        result=prep.run(docker_source['id'],recipe(docker_source,[],mode='python',code=code).model_dump())
        assert execution.query(result['id'],TableQuery())['rows'][0]['이익']==8


def test_python_container_has_no_server_secret_write_access_or_network(docker_source):
    code='''import os, socket
assert os.getuid() != 0
assert 'PRISM_TEST_SERVER_SECRET' not in os.environ
assert not os.path.exists('/var/run/docker.sock')
try:
    open('/input/source.parquet', 'wb')
    raise AssertionError('source was writable')
except OSError:
    pass
sock = socket.socket(); sock.settimeout(0.2)
try:
    sock.connect(('1.1.1.1',443))
    raise AssertionError('network accessible')
except OSError:
    pass
result = df
'''
    preview=prep.run(docker_source['id'],recipe(docker_source,[],mode='python',code=code).model_dump(),True)
    assert len(preview['rows'])==3


def test_python_timeout_and_failure_do_not_publish(docker_source):
    count=len(storage.list_datasets())
    for code in ['while True: pass','raise ValueError("bad code")','result = 42']:
        with pytest.raises(HTTPException):prep.run(docker_source['id'],recipe(docker_source,[],mode='python',code=code,timeout_seconds=1).model_dump())
    assert len(storage.list_datasets())==count


def test_wide_preview_can_select_new_columns_without_a_schema_cap(source):
    wide=storage.save('wide',pd.DataFrame({f'c{i}':[i,i+1] for i in range(350)}))
    request=recipe(wide,[{'kind':'calculate','output':'new','expression':'col("c349") * 2'}])
    preview=prep.run(wide['id'],request.model_dump(),True)
    assert len(preview['schema'])==351 and preview['columns'][0]=='new'
    selected=prep.run(wide['id'],{**request.model_dump(),'preview_columns':['c349','new']},True)
    assert selected['columns']==['c349','new'] and selected['rows'][0]['new']==698


def test_string_dates_and_boolean_casts_are_explicit(source):
    data=storage.save('typed',pd.DataFrame({'day':['2026-01-01','2026-02-02'],'flag':['true','0']}))
    result=prep.run(data['id'],recipe(data,[{'kind':'cast','column':'day','dtype':'date'},{'kind':'cast','column':'flag','dtype':'boolean'}]).model_dump(),True)
    assert result['rows'][0]['day']=='2026-01-01'
    assert [r['flag'] for r in result['rows']]==[True,False]


def test_kubernetes_job_contract_omits_service_credentials(tmp_path,monkeypatch):
    import requests
    from app import python_preparation as runner
    monkeypatch.setenv('PRISM_PYTHON_PREP_BACKEND','kubernetes')
    monkeypatch.setenv('PRISM_PYTHON_PREP_IMAGE','trusted/image@sha256:test')
    monkeypatch.setenv('PRISM_PYTHON_PREP_ROOT',str(tmp_path))
    monkeypatch.setenv('PRISM_PYTHON_PREP_PVC','dedicated-preparation')
    monkeypatch.setenv('KUBERNETES_SERVICE_HOST','kubernetes.example')
    original=Path.read_text
    monkeypatch.setattr(Path,'read_text',lambda self,*a,**kw:'synthetic-token' if str(self).endswith('serviceaccount/token') else original(self,*a,**kw))
    captured={}
    class Response:
        def __init__(self,status,body):self.status_code=status;self.body=body
        def json(self):return self.body
    class Session:
        def __init__(self):self.headers={}
        def post(self,url,json,timeout):captured['job']=json;return Response(201,{})
        def get(self,url,timeout):return Response(200,{'status':{'succeeded':1}})
        def delete(self,url,json,timeout):captured['deleted']=True;return Response(200,{})
        def close(self):pass
    monkeypatch.setattr(requests,'Session',Session)
    (tmp_path/'run-random/input').mkdir(parents=True)
    (tmp_path/'run-random/input/spec.json').write_text('{"max_output_bytes":1048576}')
    assert runner.kubernetes_job(tmp_path/'run-random',60)
    job=captured['job'];pod=job['spec']['template']['spec'];container=pod['containers'][0]
    assert job['spec']['activeDeadlineSeconds']==90 and job['spec']['backoffLimit']==0
    assert pod['automountServiceAccountToken'] is False and pod['securityContext']['runAsNonRoot']
    assert not container.get('envFrom') and not container.get('env')
    assert container['securityContext']['readOnlyRootFilesystem']
    assert container['volumeMounts'][0]['readOnly'] and container['volumeMounts'][0]['subPath']=='run-random/input'
    assert 'memory' in container['resources']['limits'] and captured['deleted']
    assert all(m['name']!='data' or m.get('readOnly') for m in container['volumeMounts'])
    exporter=pod['containers'][1]
    assert exporter['args']==['--export','1048576','70']
    assert exporter['volumeMounts'][0]['readOnly']
    assert exporter['volumeMounts'][1]['subPath']=='run-random/output'
    volumes={v['name']:v for v in pod['volumes']}
    assert volumes['scratch']['emptyDir']=={'medium':'Memory','sizeLimit':'2097152'}
    assert volumes['tmp']['emptyDir']['medium']=='Memory'
    assert pod['shareProcessNamespace'] is False


def test_workflow_gui_order_and_failure_atomicity(source):
    nodes=[{'name':'계산','steps':[{'kind':'calculate','output':'x','expression':'col("매출") * 2'}]},
           {'name':'필터','steps':[{'kind':'filter','expression':'col("x") > 30'}]}]
    spec=recipe(source,[],mode='workflow',nodes=nodes)
    result=prep.run(source['id'],spec.model_dump())
    assert result['rows']==2
    assert storage.get(result['id'])['preparation']['recipe']['nodes'][1]['name']=='필터'
    count=len(storage.list_datasets())
    spec.nodes[1].steps[0].expression='col("missing") > 0'
    with pytest.raises(HTTPException):prep.run(source['id'],spec.model_dump())
    assert len(storage.list_datasets())==count
    with pytest.raises(HTTPException):prep.run(source['id'],recipe(source,[],mode='workflow').model_dump())


def test_workflow_mixed_python_and_gui_atomicity(docker_source):
    nodes=[{'name':'계산','steps':[{'kind':'calculate','output':'x','expression':'col("매출") * 2'}]},
           {'name':'Python','mode':'python','code':'result = df.with_columns((pl.col("x") + 1).alias("y"))'},
           {'name':'마무리','steps':[{'kind':'filter','expression':'col("y") > 30'},{'kind':'drop','column':'x'}]}]
    spec=recipe(docker_source,[],mode='workflow',nodes=nodes)
    count=len(storage.list_datasets())
    preview=prep.run(docker_source['id'],spec.model_dump(),True)
    assert [r['y'] for r in preview['rows']]==[41,61]
    assert len(storage.list_datasets())==count
    result=prep.run(docker_source['id'],spec.model_dump())
    assert result['rows']==2 and len(storage.list_datasets())==count+1
    assert 'x' not in [c['name'] for c in result['columns']]
    spec.nodes[2].steps[0].expression='col("missing") > 0'
    with pytest.raises(HTTPException):prep.run(docker_source['id'],spec.model_dump())
    assert len(storage.list_datasets())==count+1
    staging=storage.catalog_path().parent/'python-preparation'
    assert not list(staging.glob('run-*'))


def dag(source,graph,target,**kwargs):
    return prep.Recipe(name='DAG result',mode='dag',expected_version=source['id'],graph=graph,target=target,**kwargs)


def test_dag_fanout_outputs_and_topology_validation(source):
    graph=[{'id':'root','name':'공통','steps':[{'kind':'calculate','output':'x','expression':'col("매출") * 2'}]},
           {'id':'low','parent':'root','steps':[{'kind':'filter','expression':'col("x") <= 40'}]},
           {'id':'high','parent':'root','steps':[{'kind':'filter','expression':'col("x") > 40'}]}]
    low=prep.run(source['id'],dag(source,graph,'low').model_dump())
    high=prep.run(source['id'],dag(source,graph,'high').model_dump())
    assert low['id']!=high['id'] and low['rows']==2 and high['rows']==1
    assert storage.get(high['id'])['preparation']['recipe']['target']=='high'
    from pydantic import ValidationError
    for broken in [[*graph,graph[0]], [{**graph[0],'parent':'high'},*graph[1:]], [{**graph[0],'parent':'missing'},*graph[1:]]]:
        with pytest.raises(ValidationError):dag(source,broken,'high')
    with pytest.raises(ValidationError):dag(source,graph,'missing')


def test_dag_join_concat_and_multiple_source_lineage(source):
    right=storage.save('lookup',pd.DataFrame({'지역':[' SEOUL ','BUSAN','SEOUL'],'그룹':['A','B','A']}))
    graph=[{'id':'lookup','mode':'source','dataset_id':right['id'],'source_version':right['id']},
           {'id':'joined','mode':'join','right_parent':'lookup','left_keys':['지역'],'right_keys':['지역']},
           {'id':'clean','parent':'joined','steps':[{'kind':'drop','column':'지역_right'}]},
           {'id':'combined','mode':'concat','parent':'clean','right_parent':'clean'}]
    result=prep.run(source['id'],dag(source,graph,'combined').model_dump())
    assert result['rows']==6
    assert '그룹' in [c['name'] for c in result['columns']]
    info=storage.get(result['id'])
    assert set(info['preparation']['source_versions'])=={source['id'],right['id']}
    assert {d['version_id'] for d in info['pinned_dependencies']}=={source['id'],right['id']}
    graph[0]['source_version']='stale'
    with pytest.raises(HTTPException) as exc:prep.run(source['id'],dag(source,graph,'combined').model_dump())
    assert exc.value.status_code==409


def test_concat_aligns_names_and_union_nulls(source):
    other=storage.save('other',pd.DataFrame({'비용':[9.],'매출':[90.],'추가':['new']}))
    graph=[{'id':'other','mode':'source','dataset_id':other['id'],'source_version':other['id']},
           {'id':'all','mode':'concat','right_parent':'other','concat_how':'union'}]
    preview=prep.run(source['id'],dag(source,graph,'all').model_dump(),True)
    assert len(preview['rows'])==4 and preview['rows'][-1]['매출']==90 and preview['rows'][-1]['지역'] is None
    graph[1]['concat_how']='matching'
    before=len(storage.list_datasets())
    with pytest.raises(HTTPException):prep.run(source['id'],dag(source,graph,'all').model_dump())
    assert len(storage.list_datasets())==before


def test_dag_right_edge_cycle_and_join_cardinality_rejected(source):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):dag(source,[{'id':'a','mode':'join','right_parent':'b'},{'id':'b','parent':'a'}],'b')
    right=storage.save('duplicates',pd.DataFrame({'지역':['BUSAN','BUSAN']}))
    graph=[{'id':'other','mode':'source','dataset_id':right['id'],'source_version':right['id']},
           {'id':'join','mode':'join','right_parent':'other','left_keys':['지역'],'right_keys':['지역']}]
    with pytest.raises(HTTPException):prep.run(source['id'],dag(source,graph,'join').model_dump())
    graph[1]['join_validation']='m:m'
    result=prep.run(source['id'],dag(source,graph,'join').model_dump())
    assert result['rows']==4


def test_dag_http_jobs_authorize_all_sources(source):
    other=storage.save('other',pd.DataFrame({'매출':[50.],'비용':[10.],'지역':['서울'],'결측':[0.]}))
    graph=[{'id':'other','mode':'source','dataset_id':other['id'],'source_version':other['id']},
           {'id':'concat','mode':'concat','right_parent':'other'}]
    request=dag(source,graph,'concat').model_dump()
    assert 'dataset_id' not in request['graph'][1]
    refs=jobs.dataset_references('prepare',(source['id'],request))
    assert refs['sources']==[{'dataset_id':other['id']}]
    with TestClient(app) as client:
        response=client.post(f'/api/datasets/{source["id"]}/prepare',json=request)
        assert response.status_code==202,response.text
        identifier=response.json()['id']
        for _ in range(200):
            response=client.get('/api/jobs/'+identifier)
            assert response.status_code==200,response.text
            job=response.json()
            if job['status'] not in {'queued','running'}:break
            time.sleep(.02)
        assert job['status']=='succeeded',job
        assert storage.get(job['result']['dataset_id'])['rows']==4


@pytest.mark.parametrize('engine',['polars','duckdb'])
@pytest.mark.parametrize('values,dtype,fmt,expected',[
    (['20261015135204',None],'datetime','',['2026-10-15T13:52:04',None]),
    ([20261015135204,None],'datetime','',['2026-10-15T13:52:04',None]),
    (['20261015135204',None],'date','',['2026-10-15',None]),
    (['2026-01-31','2026-02-01',None],'date','',['2026-01-31','2026-02-01',None]),
    ([' 20260131 ','20260201',None],'date','%Y%m%d',['2026-01-31','2026-02-01',None]),
    (['31/01/2026','01/02/2026',None],'date','%d/%m/%Y',['2026-01-31','2026-02-01',None]),
    (['2026-01-31 13:45:06',None],'datetime','%Y-%m-%d %H:%M:%S',['2026-01-31T13:45:06',None]),
    ([20260131,20260201,None],'date','%Y%m%d',['2026-01-31','2026-02-01',None]),
])
def test_temporal_cast_survives_preview_materialization_and_table_query(source,monkeypatch,engine,values,dtype,fmt,expected):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    series=pd.Series(values,dtype='Int64' if isinstance(values[0],int) else 'object')
    data=storage.save('typed-dates',pd.DataFrame({'day':series}))
    spec=recipe(data,[{'kind':'cast','column':'day','dtype':dtype,'date_format':fmt}]).model_dump()
    preview=prep.run(data['id'],spec,True)
    assert [row['day'] for row in preview['rows']]==expected
    result=prep.run(data['id'],spec)
    assert result['columns'][0]['dtype']==('DATE' if dtype=='date' else 'TIMESTAMP')
    assert [row['day'] for row in execution.query(result['id'],TableQuery())['rows']]==expected


def test_invalid_temporal_cast_fails_without_silent_nulls(source):
    data=storage.save('invalid-date',pd.DataFrame({'day':['20260131','20260230']}))
    spec=recipe(data,[{'kind':'cast','column':'day','dtype':'date','date_format':'%Y%m%d'}]).model_dump()
    for preview in [True,False]:
        with pytest.raises(HTTPException) as error:prep.run(data['id'],spec,preview)
        assert error.value.status_code==422
    assert execution.query(data['id'],TableQuery())['rows']==[{'day':'20260131'},{'day':'20260230'}]


def test_infer_all_is_one_step_for_wide_text_tables():
    frame=pl.DataFrame({f'c{i}':['',None,'12'] for i in range(305)}).lazy()
    result=prep.gui_plan(frame,[prep.Step(kind='infer_all')]).collect()
    assert len(result.columns)==305
    assert all(dtype==pl.Int64 for dtype in result.schema.values())
    assert result['c304'].to_list()==[None,None,12]


def test_python_many_output_files_are_bounded_without_host_writes(docker_source,monkeypatch):
    monkeypatch.setenv('PRISM_PYTHON_PREP_MAX_BYTES',str(1024*1024))
    code='''from pathlib import Path
import errno, os
paths=[]
try:
    for i in range(64):
        path=Path('/output')/str(i)
        paths.append(path)
        path.write_bytes(b'x'*(256*1024))
    raise AssertionError('Output filesystem had no aggregate quota')
except OSError as exc:
    assert exc.errno==errno.ENOSPC
    assert sum(p.stat().st_size for p in paths if p.exists()) <= 2*1024*1024
finally:
    for path in paths: path.unlink(missing_ok=True)
assert 'export' not in os.listdir('/')
result=df
'''
    result=prep.run(docker_source['id'],recipe(docker_source,[],mode='python',code=code).model_dump(),True)
    assert len(result['rows'])==3


def test_python_symlink_result_never_reaches_host(docker_source):
    code='''import os
from pathlib import Path
Path('/output/result.parquet').symlink_to('/input/source.parquet')
Path('/output/status.json').write_text('{"ok":true}')
Path('/output/.done').write_text('1')
import time
time.sleep(3)
result=df
'''
    count=len(storage.list_datasets())
    with pytest.raises(HTTPException):
        prep.run(docker_source['id'],recipe(docker_source,[],mode='python',code=code).model_dump())
    assert len(storage.list_datasets())==count


@pytest.mark.parametrize('status',['[]','null','true','"invalid"'])
def test_python_malformed_failure_status_remains_validation_error(source,monkeypatch,status):
    from app import python_preparation as runner
    monkeypatch.setenv('PRISM_PYTHON_PREP_BACKEND','docker')
    monkeypatch.setenv('PRISM_PYTHON_PREP_IMAGE','test-only')
    def failed(folder,seconds):
        (folder/'output/status.json').write_text(status)
        return False
    monkeypatch.setattr(runner,'docker_run',failed)
    with pytest.raises(HTTPException) as error:
        prep.run(source['id'],recipe(source,[],mode='python',code='result=df').model_dump())
    assert error.value.status_code==422


def test_quality_uses_cached_input_and_registration_output_statistics(source,monkeypatch):
    calls=[]
    original=execution.profile
    def measured(identifier):
        calls.append(identifier)
        return original(identifier)
    monkeypatch.setattr(execution,'profile',measured)
    request=recipe(source,[{'kind':'fill_null','column':'결측','value':0},
                           {'kind':'calculate','output':'new','expression':'col("매출") * 2'},
                           {'kind':'drop','column':'비용'}])
    result=prep.run(source['id'],request.model_dump())
    assert calls==[result['id']]  # existing output profiling only; never re-scan the input
    quality=result['quality']
    assert quality==storage.get(result['id'])['quality']
    assert quality['scope']=='full_output' and quality['method']=='cached_version_statistics'
    assert quality['output']['version_id']==result['id']
    assert quality['node_level_validation'] is False and quality['rules_evaluated'] is False
    comparison=quality['comparisons'][0]
    assert comparison['version_id']==source['id'] and comparison['row_delta']==0
    assert comparison['added_columns']==['new'] and comparison['removed_columns']==['비용']
    assert next(c for c in comparison['columns'] if c['name']=='결측')['missing_delta']==-1


def test_quality_old_missing_input_cache_does_not_trigger_another_scan(source,monkeypatch):
    from app.features.datasets.quality import enrich
    definition={'preparation':{'source_version':source['id']},'pinned_dependencies':[
        {'dataset_id':source['id'],'version_id':source['id']}]}
    with storage.connect() as conn:conn.execute('UPDATE datasets SET profile_json=NULL WHERE id=?',(source['id'],))
    monkeypatch.setattr(execution,'profile',lambda _:pytest.fail('quality must not scan uncached inputs'))
    result=enrich({'rows':1,'columns':[]},definition)
    assert result['quality']['inputs'][0]['status']=='unavailable'
    assert result['quality']['comparisons']==[]


def test_preview_quality_never_claims_full_validation(source):
    request=recipe(source,[{'kind':'trim','column':'지역'}])
    result=prep.run(source['id'],request.model_dump(),True)
    assert result['quality']['scope']=='preview_sample'
    assert result['quality']['full_data_validated'] is False


def test_quality_survives_cached_statistics_upgrade(source):
    from app.features.datasets.statistics import ensure
    result=prep.run(source['id'],recipe(source,[{'kind':'trim','column':'지역'}]).model_dump())
    with storage.connect() as conn:
        row=conn.execute('SELECT profile_json FROM datasets WHERE id=?',(result['id'],)).fetchone()
        profile=json.loads(row[0]);profile['statistics_version']=0
        conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(profile),result['id']))
    assert ensure(result['id'])['quality']==result['quality']


def test_preview_schema_uses_same_type_names_as_registered_dataset(source):
    preview=prep.run(source['id'],recipe(source,[{'kind':'cast','column':'매출','dtype':'integer'}]).model_dump(),True)
    before={column['name']:column['dtype'] for column in source['columns']}
    after={column['name']:column['dtype'] for column in preview['schema']}
    assert after['매출']=='BIGINT'
    assert {key:value for key,value in after.items() if key!='매출'}=={key:value for key,value in before.items() if key!='매출'}


@pytest.mark.parametrize('how,expected',[('left',4),('inner',2),('right',4),('full',6),('semi',2),('anti',2)])
def test_all_dag_join_modes_keep_null_keys_unmatched(source,how,expected):
    left=storage.save('left join modes',pd.DataFrame({'key':[1.,1.,2.,None],'value':[10,11,20,30]}))
    right=storage.save('right join modes',pd.DataFrame({'key':[1.,3.,None],'value':[100,300,400]}))
    graph=[{'id':'right','mode':'source','dataset_id':right['id'],'source_version':right['id']},
           {'id':'merge','mode':'join','right_parent':'right','left_keys':['key'],'right_keys':['key'],'join_how':how,'join_validation':'m:1'}]
    result=prep.run(left['id'],dag(left,graph,'merge').model_dump())
    assert result['rows']==expected
    if how not in {'semi','anti'}:assert 'value_right' in [column['name'] for column in result['columns']]
    assert storage.get(left['id'])['rows']==4 and storage.get(right['id'])['rows']==3


@pytest.mark.parametrize('how,expected',[('right',3),('semi',1),('anti',1)])
def test_non_native_join_modes_still_reject_duplicate_keys(source,how,expected):
    left=storage.save('left',pd.DataFrame({'key':[1,4],'value':[10,40]}))
    right=storage.save('duplicate right',pd.DataFrame({'key':[1,1,2],'value':[100,101,200]}))
    graph=[{'id':'right','mode':'source','dataset_id':right['id'],'source_version':right['id']},
           {'id':'merge','mode':'join','right_parent':'right','left_keys':['key'],'right_keys':['key'],'join_how':how,'join_validation':'m:1'}]
    with pytest.raises(HTTPException) as error:prep.run(left['id'],dag(left,graph,'merge').model_dump())
    assert error.value.status_code==422 and 'cardinality' in error.value.detail
    graph[1]['join_validation']='m:m'
    assert prep.run(left['id'],dag(left,graph,'merge').model_dump())['rows']==expected

def test_clean_only_selected_measure_and_keep_other_missing_columns():
    frame=pl.DataFrame({'x':[1.,2.,3.,4.,99.,None,float('nan')],'unused':[None]*7})
    steps=[prep.Step(kind=k,column='x') for k in ('outliers_to_null','drop_missing')]
    assert prep.gui_plan(frame.lazy(),steps).collect()['x'].to_list()==[1.,2.,3.,4.]
    labels=pl.DataFrame({'label':['  ','A',None,' B ']})
    assert prep.gui_plan(labels.lazy(),[prep.Step(kind='drop_missing',column='label')]).collect()['label'].to_list()==['A',' B ']


def test_median_imputation_and_stable_null_last_sort():
    frame=pl.DataFrame({'x':[None,2.,float('inf'),4.,float('nan')], 'group':['b','a',None,'a','b'], 'id':range(5)})
    def apply(kind,column):
        return prep.gui_plan(frame.lazy(),[prep.Step(kind=kind,column=column)]).collect()
    assert apply('fill_median','x')['x'].to_list()==[3,2,3,4,3]
    assert apply('sort_asc','group')['id'].to_list()==[1,3,0,4,2]
    assert apply('sort_desc','group')['id'].to_list()==[0,4,1,3,2]
    with pytest.raises(HTTPException):apply('fill_median','group')
    empty=pl.DataFrame({'x':[None,float('nan')]})
    assert prep.gui_plan(empty.lazy(),[prep.Step(kind='fill_median',column='x')]).collect()['x'].to_list()==[None,None]


@pytest.mark.parametrize('kind',['fill_median','fill_mean'])
def test_integer_imputation_guards_float64_precision_risk_and_skips_complete_columns(kind):
    exact_limit=2**53
    safe=pl.DataFrame({'x':[1,3,None]})
    filled=prep.gui_plan(safe.lazy(),[prep.Step(kind=kind,column='x')]).collect()
    assert filled['x'].dtype==pl.Float64 and filled['x'].to_list()==[1.,3.,2.]

    complete=pl.DataFrame({'x':[exact_limit+1,exact_limit+3]})
    unchanged=prep.gui_plan(complete.lazy(),[prep.Step(kind=kind,column='x')]).collect()
    assert unchanged['x'].dtype==pl.Int64
    assert unchanged['x'].to_list()==[exact_limit+1,exact_limit+3]

    partial=pl.DataFrame({'x':[exact_limit+1,None]})
    with pytest.raises(HTTPException,match='Float64'):
        prep.gui_plan(partial.lazy(),[prep.Step(kind=kind,column='x')])


@pytest.mark.parametrize('method,limit',[('iqr',1.5),('zscore',2),('mad',3.5),('percentile',10)])
@pytest.mark.parametrize('action',['missing','remove','clip','median'])
def test_outlier_methods_and_treatments(method,limit,action):
    series=[1.,2.,3.,4.,5.,6.,7.,8.,100.,None]
    frame=pl.DataFrame({'x':series,'id':range(len(series))}).lazy()
    step=prep.Step(kind='treat_outliers',column='x',outlier_method=method,outlier_limit=limit,outlier_action=action)
    rows=prep.gui_plan(frame,[step]).collect()
    assert rows.filter(pl.col('id')==9)['x'].to_list()==[None]
    flagged=rows.filter(pl.col('id')==8)['x'].to_list()
    if action=='remove':assert flagged==[]
    elif action=='missing':assert flagged==[None]
    elif action=='median':assert flagged==[5.]
    else:assert 5<flagged[0]<100
    assert rows.filter(pl.col('id')==4)['x'].to_list()==[5.]


def test_cleaning_missing_mean_and_whitespace_constant():
    frame=pl.DataFrame({'x':[2.,4.,None,float('nan')],'label':['','  ','A',None]})
    plan=prep.gui_plan(frame.lazy(),[prep.Step(kind='fill_mean',column='x'),prep.Step(kind='fill_missing',column='label',value='unknown')])
    assert plan.collect().to_dict(as_series=False)=={'x':[2.,4.,3.,3.],'label':['unknown','unknown','A','unknown']}


def test_fill_null_requires_a_non_null_replacement():
    frame=pl.DataFrame({'x':[None,1]}).lazy()
    with pytest.raises(HTTPException,match='채울 값을 입력하세요'):
        prep.gui_plan(frame,[prep.Step(kind='fill_null',column='x',value=None)])


def test_preview_before_is_actual_parent_after_upstream_transform(source):
    spec=prep.Recipe(name='compare',mode='workflow',expected_version=source['id'],nodes=[
        prep.Node(steps=[prep.Step(kind='calculate',expression='col("매출") * 2',output='derived')]),
        prep.Node(steps=[prep.Step(kind='filter',expression='col("derived") > 30')])])
    result=prep.run(source['id'],spec.model_dump(),True)
    assert [row['derived'] for row in result['before']['rows']]==[20.,40.,60.]
    assert [row['derived'] for row in result['rows']]==[40.,60.]


def test_preview_left_and_right_inputs_and_output_count(source):
    root=source['id']
    spec=prep.Recipe(name='combined',expected_version=root,mode='dag',target='combine',graph=[
        {'id':'subset','steps':[{'kind':'filter','expression':'col("매출") > 10'}]},
        {'id':'combine','mode':'concat','parent':'source','right_parent':'subset'}])
    result=prep.run(root,spec.model_dump(),True)
    assert result['before']['row_count']==3
    assert result['right_before']['row_count']==2
    assert result['after_count']==5


def test_clipping_integer_tail_preserves_fractional_percentile():
    frame=pl.DataFrame({'n':[0,1,2,3,4]})
    step=prep.Step(kind='treat_outliers',column='n',outlier_method='percentile',outlier_limit=10,outlier_action='clip')
    assert prep.gui_plan(frame.lazy(),[step]).collect()['n'].to_list()==pytest.approx([.4,1,2,3,3.6])


def test_preview_highlights_follow_rows_through_filter_and_sort(source):
    steps=[prep.Step(kind='sort_desc',column='매출'),
           prep.Step(kind='filter',expression='col("매출") > 10'),
           prep.Step(kind='calculate',output='매출',overwrite=True,expression='col("매출") + (col("매출") > 20)'),
           prep.Step(kind='calculate',output='new',expression='col("매출")')]
    spec=prep.Recipe(name='highlights',expected_version=source['id'],mode='gui',steps=steps)
    result=prep.run(source['id'],spec.model_dump(),True)
    assert result['rows'][0]['매출']==31 and result['rows'][1]['매출']==20
    assert list(map(set,result['changed_cells']))==[{'매출','new'},{'new'}]
    assert result['sort_applied'] and result['before']['row_count']==3 and result['after_count']==2


def test_preview_highlights_integer_outlier_and_explicit_cast(source):
    data=storage.save('Integer amounts',pd.DataFrame({'amount':pd.array([1,2,3,4,99,None],dtype='Int64')}))
    outlier={'kind':'treat_outliers','column':'amount','outlier_method':'mad','outlier_action':'median'}
    result=prep.run(data['id'],recipe(data,[outlier]).model_dump(),True)
    assert [row['amount'] for row in result['rows']]==[1.,2.,3.,4.,3.,None]
    assert result['changed_cells']==[[],[],[],[],['amount'],[]]

    cast={'kind':'cast','column':'amount','dtype':'float'}
    result=prep.run(data['id'],recipe(data,[cast]).model_dump(),True)
    assert result['changed_cells']==[['amount']]*6


def test_preview_highlights_implicit_float_promotion_that_rounds_integer(source):
    amount=2**53+1
    data=storage.save('Exact integer',pd.DataFrame({'amount':[amount]}))
    step={'kind':'calculate','output':'amount','overwrite':True,'expression':'col("amount") + 0.0'}
    result=prep.run(data['id'],recipe(data,[step]).model_dump(),True)
    assert result['rows']==[{'amount':2**53}]
    assert result['changed_cells']==[['amount']]
