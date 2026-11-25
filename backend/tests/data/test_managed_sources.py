from ..support.connectors import configure_connectors
from ..support.managed_sources import source, create, refresh
"""Managed SQL source contract against a real local SQLite source."""
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi import HTTPException
from app import managed_sources as m,storage,jobs,execution,relational,sql_analysis,connectors
from app.cluster.context import scope
from app.query_models import TableQuery,PivotSpec,JoinSpec
from app.charts import ChartConfig
from app.analysis import AnalysisConfig







def query(identifier): return execution.query(identifier,TableQuery())['rows']


def test_refresh_keeps_logical_id_old_snapshot_and_schema_guard(source):
    state=create();identifier=state['id']
    assert state['refresh_interval_seconds'] is None
    assert refresh(identifier)['status']=='succeeded'
    first=m.detail(identifier)['current_version_id']
    old=query(first)
    chart=ChartConfig(kind='bar',x='category',y='value')
    before=execution.chart(identifier,chart)
    with sqlite3.connect(source) as conn: conn.execute('UPDATE facts SET value=20 WHERE id=1')
    assert refresh(identifier)['status']=='succeeded'
    current=m.detail(identifier)
    assert current['id']==identifier and current['current_version_id']!=first
    assert query(first)==old
    assert query(identifier)!=old
    assert execution.chart(identifier,chart)['data']!=before['data']
    assert current['source_as_of'] is None and current['freshness']=='unknown'
    last=current['current_version_id']
    with sqlite3.connect(source) as conn: conn.execute('ALTER TABLE facts ADD COLUMN extra INTEGER')
    assert refresh(identifier)['status']=='failed'
    failed=m.detail(identifier)
    assert failed['current_version_id']==last and failed['last_success_at']==current['last_success_at']
    assert len(storage.list_datasets())==1
    assert storage.list_datasets()[0]['id']==identifier
    assert 'sqlite:' not in failed['last_error']


def test_pin_scope_derived_and_analysis_submission(source,monkeypatch):
    state=create();identifier=state['id'];assert refresh(identifier)['status']=='succeeded'
    first=m.detail(identifier)['current_version_id']
    filtered=TableQuery(limit=1, table_filters=[{'column':'value','operator':'gt','value':'2.5'}])
    with storage.pin_scope():
        old=query(identifier)
        assert execution.query(identifier,filtered)['total_rows']==1
        with sqlite3.connect(source) as conn: conn.execute('UPDATE facts SET value=42')
        assert refresh(identifier)['status']=='succeeded'
        assert query(identifier)==old
        assert execution.query(identifier,filtered)['total_rows']==1
        info=storage.get(identifier)
        assert info['version_id']==info['managed_source']['current_version_id']==first
    assert query(identifier)!=old
    assert execution.query(identifier,filtered)['total_rows']==2
    pivot=relational.create_pivot(identifier,PivotSpec(rows=['id'],column='category',value='value',aggregation='sum'))
    definition=storage.definition(pivot['id'])
    assert definition['source_id']==m.detail(identifier)['current_version_id']
    assert definition['pinned_dependencies'][0]['dataset_id']==identifier
    saved=query(pivot['id'])
    pins=storage.capture_pins({'identifier':identifier})
    with sqlite3.connect(source) as conn: conn.execute('UPDATE facts SET value=100')
    assert refresh(identifier)['status']=='succeeded'
    assert query(pivot['id'])==saved
    with storage.pin_scope(pins):
        result=sql_analysis.run(identifier,AnalysisConfig(method='descriptive',features=['value']))
    assert result['dataset_id']==identifier
    assert result['provenance']['physical_version_id']==pins[identifier]


def test_owner_scope_permission_and_canonical_admission(source):
    with scope('owner','team'):
        state=create();identifier=state['id']
        assert refresh(identifier)['status']=='succeeded'
        physical=m.detail(identifier)['current_version_id']
        alias=create('alias')
        with m.connection() as conn:
            current=m.read(conn,identifier)
            payload=m.reserve(conn,current,'held')
        with pytest.raises(HTTPException) as busy:m.submit_refresh(alias['id'])
        assert busy.value.status_code==409
        stale=dict(payload,generation=payload['generation']-1)
        with pytest.raises(HTTPException):m.run_refresh(stale)
        with m.connection() as conn:m.finalize(conn,payload,'held',error=m.ERROR)
    with scope('viewer','team'):
        assert query(identifier)
        with pytest.raises(HTTPException) as denied:m.schedule(identifier,m.Schedule())
        assert denied.value.status_code==403
        with pytest.raises(HTTPException):m.submit_refresh(identifier)
    with scope('owner','other'):
        with pytest.raises(HTTPException):query(identifier)
        with pytest.raises(HTTPException):query(physical)


def test_schedule_due_and_revalidate_source_permission(source,monkeypatch):
    state=create(interval=60);identifier=state['id']
    m.tick()
    deadline=time.monotonic()+20
    while m.detail(identifier)['active_job'] and time.monotonic()<deadline:time.sleep(.02)
    state=m.detail(identifier)
    assert state['status']=='succeeded' and state['next_due_at']>m.now()
    m.tick();assert len(m.detail(identifier)['history'])==1
    config=connectors.config();config['source']['tables']=[]
    configure_connectors(monkeypatch, config)
    with pytest.raises(HTTPException):m.submit_refresh(identifier)
    with pytest.raises(HTTPException):query(identifier)


def test_managed_numeric_rejects_precision_loss(source):
    from sqlalchemy import Numeric
    token=m.STRICT.set(True)
    try:
        with pytest.raises(HTTPException):connectors.relational_schema([{'name':'money','type':Numeric(30,10)}])
    finally:m.STRICT.reset(token)


def test_http_create_refresh_poll_stable_chart_and_initial_failure_recovery(source):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as client:
        created=client.post('/api/managed-sources',json={'connection':'source','table':'main.facts','name':'HTTP facts'})
        assert created.status_code==200
        identifier=created.json()['id']
        assert client.get('/api/managed-sources').json()[0]['id']==identifier
        # Initial source read fails; the setting remains visible for retry.
        with sqlite3.connect(source) as conn:conn.execute('ALTER TABLE facts RENAME TO unavailable')
        submitted=client.post(f'/api/managed-sources/{identifier}/refresh');assert submitted.status_code==202
        def wait(job_id):
            deadline=time.monotonic()+20
            while time.monotonic()<deadline:
                response=client.get('/api/jobs/'+job_id);assert response.status_code==200
                state=response.json()
                if state['status'] in {'succeeded','failed'}:return state
                time.sleep(.02)
            raise AssertionError('job poll timeout')
        assert wait(submitted.json()['id'])['status']=='failed'
        assert client.get('/api/managed-sources').json()[0]['status']=='failed'
        with sqlite3.connect(source) as conn:conn.execute('ALTER TABLE unavailable RENAME TO facts')
        assert wait(client.post(f'/api/managed-sources/{identifier}/refresh').json()['id'])['status']=='succeeded'
        chart={'kind':'bar','x':'category','y':'value'}
        before=client.post(f'/api/datasets/{identifier}/chart',json=chart)
        assert before.status_code==200
        first=client.get(f'/api/datasets/{identifier}').json()['version_id']
        with sqlite3.connect(source) as conn:conn.execute('UPDATE facts SET value=12')
        assert wait(client.post(f'/api/managed-sources/{identifier}/refresh').json()['id'])['status']=='succeeded'
        after=client.post(f'/api/datasets/{identifier}/chart',json=chart)
        assert after.json()['data']!=before.json()['data']
        assert after.json()['provenance']['dataset_id']==identifier
        assert client.get(f'/api/datasets/{identifier}').json()['version_id']!=first


def test_known_transport_timeout_keeps_admission_until_source_idle_confirmed(source,monkeypatch):
    state=create();identifier=state['id']
    original=connectors.import_relational
    def timed_out(_):
        try:raise TimeoutError('driver transport timed out')
        except TimeoutError as exc:raise HTTPException(422,'SQL 읽기 실패') from exc
    monkeypatch.setattr(connectors,'import_relational',timed_out)
    assert refresh(identifier)['status']=='failed'
    current=m.detail(identifier)
    assert current['active_job'] and current['source_execution_uncertain']
    with pytest.raises(HTTPException):m.submit_refresh(identifier)
    m.release_admission(identifier,m.Release(confirmed_source_idle=True))
    monkeypatch.setattr(connectors,'import_relational',original)
    assert refresh(identifier)['status']=='succeeded'


def test_candidate_hidden_before_adapter_returns(source,monkeypatch):
    state=create();identifier=state['id']
    original=connectors.import_relational
    observed=[]
    def inspect_candidate(spec):
        result=original(spec)
        observed.extend(storage.list_datasets())
        return result
    monkeypatch.setattr(connectors,'import_relational',inspect_candidate)
    assert refresh(identifier)['status']=='succeeded'
    assert observed==[]
    assert [item['id'] for item in storage.list_datasets()]==[identifier]


def test_managed_source_history_restore_and_recoverable_delete(source):
    from app import accounts,assets
    accounts.me()
    state=create();identifier=state['id']
    assert refresh(identifier)['status']=='succeeded'
    first=m.detail(identifier)['current_version_id']
    with sqlite3.connect(source) as conn:conn.execute('UPDATE facts SET value=99 WHERE id=1')
    assert refresh(identifier)['status']=='succeeded'
    history=assets.history('managed_source',identifier)
    assert len(history)==1
    assets.restore_version('managed_source',identifier,history[0]['id'],assets.Revision())
    assert m.detail(identifier)['current_version_id']==first
    assets.delete('managed_source',identifier,assets.Revision())
    assert storage.list_datasets()==[]
    with pytest.raises(HTTPException):storage.get(identifier)
    with pytest.raises(HTTPException):storage.get(first)
    assets.restore_deleted('managed_source',identifier)
    assert storage.get(identifier)['version_id']==first


def test_old_managed_versions_prune_after_grace_but_keep_current_and_history(source):
    from datetime import timedelta
    from app import accounts,assets,activity
    accounts.me();assets.update_policy(assets.Policy(history_count=1,trash_days=1,revision=1))
    state=create();identifier=state['id'];versions=[]
    for value in range(3):
        with sqlite3.connect(source) as conn:conn.execute('UPDATE facts SET value=? WHERE id=1',(10+value,))
        assert refresh(identifier)['status']=='succeeded'
        versions.append(m.detail(identifier)['current_version_id'])
    with accounts.connection(write=True) as conn:
        assets.execute(conn,'UPDATE datasets SET created_at=?',((activity.now()-timedelta(days=2)).isoformat(),))
    assets.collect()
    with storage.connect() as conn:
        remaining={r[0] for r in conn.execute('SELECT id FROM datasets')}
    assert versions[0] not in remaining and set(versions[1:])<=remaining
    assert storage.get(identifier)['version_id']==versions[-1]


def test_preparation_direct_parent_change_is_explicit_and_output_is_preserved(source):
    from app import preparation,dataset_context
    state=create();identifier=state['id']
    assert refresh(identifier)['status']=='succeeded'
    first=m.detail(identifier)['current_version_id']
    spec=preparation.Recipe(name='prepared',expected_version=first,steps=[{'kind':'calculate','output':'double_value','expression':'col("value") * 2'}])
    output=preparation.run(identifier,spec.model_dump())
    assert dataset_context.input_status(output['id'])['inputs'][0]['status']=='unchanged'
    with sqlite3.connect(source) as conn:conn.execute('UPDATE facts SET value=100')
    assert refresh(identifier)['status']=='succeeded'
    assert dataset_context.input_status(output['id'])['inputs'][0]['status']=='changed'
    assert query(output['id'])[0]['double_value']==4
    spec=spec.model_copy(update={'expected_version':m.detail(identifier)['current_version_id']})
    newer=preparation.run(identifier,spec.model_dump())
    assert newer['id']!=output['id'] and query(newer['id'])[0]['double_value']==200


def test_cascade_trashes_derived_tree_without_independent_version_markers(source):
    from app import assets,accounts
    accounts.me()
    state=create();identifier=state['id']
    assert refresh(identifier)['status']=='succeeded'
    current=m.detail(identifier)['current_version_id']
    child=relational.create_join(JoinSpec(name='child',left_id=identifier,right_id=identifier,keys=[{'left':'id','right':'id'}]))
    preview=assets.deletion_preview('managed_source',identifier,cascade=True)
    assert child['id'] in preview['targets'] and current in preview['targets']
    deleted=assets.delete('managed_source',identifier,assets.DeleteSpec(cascade_descendants=True,reference_token=preview['token']))
    assert set(deleted['deleted_ids'])=={identifier,child['id']}
    assets.restore_deleted('managed_source',identifier)
    assert len(query(identifier))==2
    with pytest.raises(HTTPException) as error:query(child['id'])
    assert error.value.status_code==410


def test_schema_diff_is_recorded_with_version_preservation_and_recovery(source):
    identifier=create()['id']
    assert refresh(identifier)['status']=='succeeded'
    first=m.detail(identifier)['current_version_id']
    with sqlite3.connect(source) as conn: conn.execute('ALTER TABLE facts ADD COLUMN extra INTEGER')
    assert refresh(identifier)['status']=='failed'
    state=m.detail(identifier)
    change=state['schema_change']
    assert change['base_version_id']==first and state['current_version_id']==first
    assert change['diff']['added']==[{'name':'extra','dtype':'Int32'}]
    assert change['diff']['removed']==[] and change['diff']['type_changed']==[]
    assert state['history'][0]['schema_change']==change
    assert m.summary(state)['schema_change']==change
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as client:
        response=client.get(f'/api/managed-sources/{identifier}/schema-change')
        assert response.status_code==200
        diagnostic=response.json()
    assert diagnostic['policy']=='strict' and diagnostic['current_version_id']==first
    assert diagnostic['impact']['permission_filtered'] is True
    with sqlite3.connect(source) as conn: conn.execute('ALTER TABLE facts DROP COLUMN extra')
    assert refresh(identifier)['status']=='succeeded'
    assert m.detail(identifier)['schema_change'] is None
    assert m.detail(identifier)['history'][1]['schema_change']==change


def test_schema_impact_tracks_pinned_derivation_without_rebuilding_it(source):
    from app import preparation
    identifier=create()['id'];assert refresh(identifier)['status']=='succeeded'
    first=m.detail(identifier)['current_version_id']
    spec=preparation.Recipe(name='derived',expected_version=first,
                           steps=[{'kind':'calculate','output':'double_value','expression':'col("value") * 2'}])
    derived=preparation.run(identifier,spec.model_dump())
    before=query(derived['id'])
    from app import assets
    assets.save_local('impact-board','Impact board',[{'id':'impact-widget','datasetId':derived['id'],'config':{}}],None)
    with sqlite3.connect(source) as conn: conn.execute('ALTER TABLE facts ADD COLUMN extra INTEGER')
    assert refresh(identifier)['status']=='failed'
    diagnostic=m.schema_change(identifier)
    assert diagnostic['impact']['datasets']==[{'id':derived['id'],'name':'derived','direct':True,
                                              'behavior':'pinned_version_preserved'}]
    assert diagnostic['impact']['dashboards']==[{'id':'impact-board','name':'Impact board','widget_ids':['impact-widget'],
                                                'widget_count':1,'behavior':'previous_published_version_preserved'}]
    assert query(derived['id'])==before
    with scope('owner','other'):
        with pytest.raises(HTTPException):m.schema_change(identifier)


def test_schema_diff_type_order_and_removal_are_distinct():
    from app.features.datasets.source_changes import schema_diff
    diff=schema_diff([('a','Int32'),('b','String'),('c','Int64')],[('c','Int64'),('a','Int64'),('d','String')])
    assert diff=={'added':[{'name':'d','dtype':'String'}], 'removed':[{'name':'b','dtype':'String'}],
                  'type_changed':[{'name':'a','before':'Int32','after':'Int64'}], 'order_changed':True}
