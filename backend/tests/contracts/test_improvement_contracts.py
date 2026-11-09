import json
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import storage, execution, sql_analysis, preparation, dataset_context, ai_usage, accounts, agent, jobs
from app.analysis import AnalysisConfig
from app.charts import ChartConfig
from app.query_models import TableQuery
from app.main import app

@pytest.fixture
def source(tmp_path,monkeypatch):
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    rng=np.random.default_rng(13)
    return storage.save('facts',pd.DataFrame({'x':np.arange(80,dtype=float),'y':2*np.arange(80)+rng.normal(size=80),'g':['a']*40+['b']*40}))

def test_basis_tracks_actual_input_conditions_and_unknown_source_time(source):
    spec=ChartConfig(kind='bar',x='g',y='y')
    first=execution.chart(source['id'],spec)
    with storage.pin_scope({'unrelated':'other'}): second=execution.chart(source['id'],spec)
    assert first['basis']['input_token']==second['basis']['input_token']
    changed=execution.chart(source['id'],spec.model_copy(update={'aggregation':'mean'}))
    assert first['basis']['conditions_token']!=changed['basis']['conditions_token']
    assert first['basis']['source_as_of'] is None
    assert first['measurements']['compute_ms']>=0
    page=execution.query(source['id'],TableQuery())
    assert page['basis']['mode']=='current_query'
    from app.result_basis import public
    assert 'path' not in public({**first['basis'],'path':'secret'})
    assert public(None)=={'evidence_status':'unrecorded'}

def test_semantics_revision_and_version_validation(source):
    spec=dataset_context.Semantics(expected_version=source['id'],observation_unit='independent',units={'y':'USD'})
    result=dataset_context.put_semantics(source['id'],spec)
    assert result['revision']==1 and dataset_context.read(source['id'])['units']=={'y':'USD'}
    with pytest.raises(HTTPException) as conflict:dataset_context.put_semantics(source['id'],spec)
    assert conflict.value.status_code==409
    with pytest.raises(HTTPException):dataset_context.put_semantics(source['id'],spec.model_copy(update={'revision':1,'units':{'missing':'USD'}}))
    with pytest.raises(HTTPException):dataset_context.put_semantics(source['id'],spec.model_copy(update={'revision':1,'expected_version':'old'}))

def test_direct_parent_change_keeps_original_output(source,monkeypatch):
    spec=preparation.Recipe(name='derived',expected_version=source['id'],steps=[{'kind':'calculate','output':'double_x','expression':'col("x") * 2'}])
    result=preparation.run(source['id'],spec.model_dump())
    assert dataset_context.input_status(result['id'])['inputs'][0]['status']=='unchanged'
    assert storage.get(result['id'])['rows']==80

def test_welch_difference_matches_scipy(source):
    value=sql_analysis.run(source['id'],AnalysisConfig(method='ttest',features=['y'],group='g'))
    rows=value['tables'][0]['rows'];a,b=rows
    expected=stats.ttest_ind_from_stats(a['mean'],a['std'],a['count'],b['mean'],b['std'],b['count'],equal_var=False)
    effect=value['tables'][1]['rows'][0]
    assert effect['difference']==pytest.approx(a['mean']-b['mean'])
    assert effect['estimate']==effect['difference']
    assert effect['degrees_of_freedom']==effect['df']
    assert effect['confidence_level']==.95
    assert effect['first_group']==a['group'] and effect['second_group']==b['group']
    assert value['metrics'][1]['value']==pytest.approx(expected.pvalue)
    assert value['metrics'][1]['label']=='p-value'
    frame=pd.read_parquet(storage.catalog_path().parent/storage.definition(source['id'])['path'])
    reference=stats.ttest_ind(frame[frame.g=='a'].y,frame[frame.g=='b'].y,equal_var=False).confidence_interval()
    assert effect['ci_lower']==pytest.approx(reference.low)
    assert effect['ci_upper']==pytest.approx(reference.high)

def test_shared_holdout_has_no_scaling_leakage_and_matches_reference(source):
    request=AnalysisConfig(method='regression_compare',features=['x'],target='y',observation_unit='independent')
    result=sql_analysis.run(source['id'],request)
    evaluation=result['evaluation'];train=evaluation['train_positions'];test=evaluation['test_positions']
    assert not set(train)&set(test) and len(train)+len(test)==80
    assert evaluation['scaler_train_means']['OLS'][0]==pytest.approx(np.mean(train))
    assert evaluation['scaler_train_means']['OLS']==evaluation['scaler_train_means']['Ridge']
    frame=storage.frame(source['id']) if hasattr(storage,'frame') else pd.read_parquet(storage.catalog_path().parent/storage.definition(source['id'])['path'])
    baseline=np.full(len(test),frame.y.iloc[train].mean())
    from sklearn.metrics import mean_squared_error
    assert result['tables'][0]['rows'][2]['RMSE']==pytest.approx(np.sqrt(mean_squared_error(frame.y.iloc[test],baseline)))
    assert result['basis']['mode']=='fixed_analysis'
    for unit in ['unknown','time','grouped']:
        with pytest.raises(HTTPException):sql_analysis.run(source['id'],request.model_copy(update={'observation_unit':unit}))

def test_comparison_missing_and_nonfinite_rows_are_shared(source):
    value=storage.save('missing',pd.DataFrame({'x':[None,np.inf,*range(30)],'y':list(range(32))}))
    result=sql_analysis.run(value['id'],AnalysisConfig(method='regression_compare',features=['x'],target='y',observation_unit='independent'))
    assert result['dropped_rows']==2 and set(result['evaluation']['valid_positions'])==set(range(2,32))

def test_compare_old_records_does_not_invent_evidence():
    from app.analysis_compare import compare
    result=compare({'id':'a','result':{'method':'ttest','used_rows':10}}, {'id':'b','result':{'method':'ttest','used_rows':20}})
    assert not result['evidence_complete'] and result['differences'][0]['field']=='used_rows'

def test_atomic_ai_call_limit(source,monkeypatch):
    monkeypatch.setenv('PRISM_AI_HOURLY_CALL_LIMIT','3')
    # Initialize schema before concurrent writers, as startup normally does.
    with accounts.connection(): pass
    def call(_):
        try:ai_usage.reserve();return True
        except HTTPException as exc:assert exc.status_code==429;return False
    with ThreadPoolExecutor(max_workers=5) as pool: assert sum(pool.map(call,range(8)))==3

def test_saved_insight_read_never_calls_provider_and_checks_access(source,monkeypatch):
    value={'text':'Saved','scope':{'dataset_id':source['id']},'metadata':{},'basis':{'evidence_status':'recorded'}}
    monkeypatch.setattr(jobs,'get',lambda _: {'kind':'agent_insight','status':'succeeded','result':{'value':value}})
    monkeypatch.setattr(agent,'provider',lambda *a:pytest.fail('must not call provider'))
    monkeypatch.setattr(agent,'require_enabled',lambda *a,**k:pytest.fail('read requires no provider'))
    assert agent.saved_insight('saved')['text']=='Saved'
    original=storage.get
    def deny(_):raise HTTPException(403,'denied')
    monkeypatch.setattr(storage,'get',deny)
    with pytest.raises(HTTPException):agent.saved_insight('saved')

def test_public_insight_has_no_internal_references():
    from app.cluster.shared_boards import public_insight
    value=public_insight({'text':'ok','scope':{'dataset_id':'secret'},'model_id':'secret','metadata':{'dataset_id':'secret','physical_version_id':'secret','rows':3,'path':'secret'},'basis':{'input_token':'hash','secret':'secret'}})
    assert 'secret' not in json.dumps(value)
    assert value['metadata']['rows']==3


def test_retention_preserves_explanations_referenced_by_saved_board(source):
    from app import activity
    with accounts.connection(write=True) as conn:
        for identifier in ['kept','unreferenced']:
            conn.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',(identifier,'agent_insight','succeeded','2000-01-01','2000-01-01',json.dumps({'value':{'text':'saved'}}),None))
        conn.execute('INSERT INTO prism_local_dashboards VALUES (?,?,?,?,?,?,?)',('local','board','Saved',json.dumps([{'insightRunId':'kept'}]),1,'local','2000-01-01'))
        names={r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        activity.retain_jobs(conn,names,'2020-01-01',100,True)
        assert conn.execute("SELECT 1 FROM jobs WHERE id='kept'").fetchone()
        assert not conn.execute("SELECT 1 FROM jobs WHERE id='unreferenced'").fetchone()


def test_board_cannot_publish_an_expired_saved_explanation(source):
    from app import assets
    with pytest.raises(HTTPException) as exc:
        assets.save_local('b','board',[{'id':'w','kind':'agent','datasetId':source['id'],'insightRunId':'already-collected'}],None)
    assert exc.value.status_code==409
