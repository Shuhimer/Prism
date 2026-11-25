import json
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check
from app.features.analytics.feature_policy import INDEPENDENT,feature_policy
from app.features.analytics.column_batches import select_result

@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def test_descriptive_all_numeric_columns_without_truncation(monkeypatch):
    names=[f'x{i}' for i in range(1005)]
    frame=pd.DataFrame(np.arange(5*1005).reshape(5,1005),columns=names)
    request=AnalysisConfig(method='descriptive',features=names)
    assert len(run(frame,request)['tables'][0]['rows'])==1005
    profile={'rows':5,'columns':[{'name':name,'numeric':True,'dtype':'BIGINT'} for name in names]}
    monkeypatch.setattr(storage,'get',lambda _:profile)
    monkeypatch.setattr(sql_analysis.e,'source',lambda _: 'SELECT '+','.join(f'i+{index} AS "{name}"' for index,name in enumerate(names))+' FROM range(5) AS t(i)')
    result=sql_analysis._run('wide',request)
    assert [row['column'] for row in result['tables'][0]['rows']]==names
    assert result['tables'][0]['rows'][-1]['count']==5
    assert check('wide',request)['valid']
    with pytest.raises(ValueError):AnalysisConfig(method='pca',features=names)


@pytest.mark.parametrize('method',sorted(INDEPENDENT))
def test_independent_methods_attempt_every_feature_and_keep_valid_results(method):
    rng=np.random.default_rng(2);x=rng.normal(size=60);y=rng.normal(loc=2,size=60);y[:7]=np.nan
    frame=pd.DataFrame({'x':x,'y':y,'bad':[np.nan]*60,'group':['a']*30+['b']*30})
    spec=AnalysisConfig(method=method,features=['x','y','bad'],group='group')
    result=run(frame,spec)
    assert [entry['column'] for entry in result['column_results']]==['x','y','bad']
    expected=['succeeded','succeeded','succeeded'] if method=='welch_anova' else ['succeeded','succeeded','failed']
    assert [entry['status'] for entry in result['column_results']]==expected
    if method=='welch_anova':
        unavailable=result['column_results'][2]['result']['welch_test']
        assert unavailable['test_status']=='unavailable_group_size' and unavailable['test_rows'] is None
        assert unavailable['eligible_rows']==0 and len(unavailable['groups'])==2
        assert all(group['n']==0 for group in unavailable['groups'])
    assert result['used_rows'] is None and result['dropped_rows'] is None
    assert result['column_results'][0]['result']['used_rows']==60
    assert result['column_results'][1]['result']['used_rows']==53
    json.dumps(result,allow_nan=False)
    pvalues=[(next((m['value'] for m in entry['result']['metrics'] if m['label']=='p-value'),None),entry) for entry in result['column_results'][:2]]
    if all(p is not None for p,_ in pvalues):
        ordered=sorted(pvalues,key=lambda item:item[0]);previous=0
        for i,(raw,entry) in enumerate(ordered):
            previous=max(previous,min(1,raw*(3-i)))
            assert next(m['value'] for m in entry['result']['metrics'] if m['label']=='p-value (Holm)')==pytest.approx(previous)


def test_preflight_partial_failures_and_all_failure():
    data=storage.save('partial',pd.DataFrame({'x':np.arange(20),'constant':[1]*20,'other':[2]*20}))
    spec=AnalysisConfig(method='normality',features=['x','constant'])
    checked=check(data['id'],spec)
    assert checked['valid'] and not checked['column_checks'][1]['valid']
    result=sql_analysis.run(data['id'],spec)
    assert result['column_results'][1]['status']=='failed'
    assert select_result(result,0)['parameters']['features']==['x']
    for index in [1,-1,True,99]:
        with pytest.raises(HTTPException):select_result(result,index)
    failed=spec.model_copy(update={'features':['constant','other']})
    assert not check(data['id'],failed)['valid']
    with pytest.raises(HTTPException):sql_analysis.run(data['id'],failed)


def test_ordered_and_paired_never_silently_ignore_extra_inputs():
    frame=pd.DataFrame({'x':range(60),'y':range(60),'z':range(60),'time':range(60)})
    for method in ['paired_t','wilcoxon','kendall','autoregression','cusum','pettitt']:
        spec=AnalysisConfig(method=method,features=['x','y','z'],order_column='time')
        with pytest.raises(HTTPException):run(frame,spec)
        assert feature_policy(method)['maximum'] in {1,2}


@pytest.mark.parametrize('method', ['descriptive', 'normality', 'correlation'])
def test_explicit_empty_selection_rejected_and_omitted_selection_preserved(method):
    from app.features.datasets.api import analysis, validate_analysis

    rng=np.random.default_rng(62)
    frame=pd.DataFrame({'x':rng.normal(size=40),'y':rng.normal(size=40),'label':['A','B']*20})
    identifier=storage.save('legacy numeric defaults',frame)['id']
    payload={'method':method}
    omitted=AnalysisConfig(**payload)
    explicit=AnalysisConfig(**payload,features=[])

    assert validate_analysis(identifier,payload)['valid']
    assert not validate_analysis(identifier,{**payload,'features':[]})['valid']
    for execute in [lambda spec:run(frame,spec),lambda spec:analysis(identifier,spec)]:
        assert execute(omitted)['parameters']['features']==['x','y']
        with pytest.raises(HTTPException) as exc:
            execute(explicit)
        assert exc.value.status_code==422


def test_background_api_preserves_whether_features_were_omitted(monkeypatch):
    from app.features.datasets import api

    monkeypatch.setattr(api,'enabled',lambda:True)
    monkeypatch.setattr(api.service,'get',lambda identifier:{'id':identifier})
    monkeypatch.setattr(api,'enqueue',lambda kind,payload,key:payload)
    omitted=api.analysis('dataset',AnalysisConfig(method='correlation'))
    explicit=api.analysis('dataset',AnalysisConfig(method='correlation',features=[]))
    assert 'features' not in omitted['spec']
    assert explicit['spec']['features']==[]


def test_child_dashboard_result_selection_and_shared_projection(monkeypatch):
    from contextlib import contextmanager
    from app.features.dashboards import service
    from app.features.dashboards.schemas import BoardBody
    from app.cluster import shared_boards
    from app.charts import ChartConfig
    from app import analysis_runs
    data=storage.save('plots',pd.DataFrame({'x':np.arange(20),'y':np.arange(20)**2}))
    result=sql_analysis.run(data['id'],AnalysisConfig(method='qq',features=['x','y']))
    monkeypatch.setattr(analysis_runs,'get',lambda _: {'result':result})
    monkeypatch.setattr(service.assets,'save_local',lambda identifier,name,widgets,revision: widgets)
    widget={'id':'w','kind':'analysis','datasetId':data['id'],'runId':'run','columnIndex':1,'view':'plot','config':ChartConfig(title='Y Q-Q').model_dump()}
    assert service.put_dashboard('board',BoardBody(name='Board',widgets=[widget]))[0]['columnIndex']==1
    with pytest.raises(HTTPException):service.put_dashboard('board',BoardBody(name='Board',widgets=[{**widget,'columnIndex':9}]))
    @contextmanager
    def connection():yield object()
    monkeypatch.setattr(shared_boards,'cluster_only',lambda:None)
    monkeypatch.setattr(shared_boards.db,'connection',connection)
    monkeypatch.setattr(shared_boards,'access',lambda *a,**k:{'widgets':[widget],'owner_subject':'local','workspace':'local'})
    monkeypatch.setattr(shared_boards.repository,'get',lambda *a,**k:{'kind':'analysis','status':'succeeded','created_at':'now','result':{'analysis':result}})
    shared=shared_boards.analysis('grant','w')['result']
    assert shared['plot']==result['column_results'][1]['result']['plot']
    assert 'column_results' not in shared and 'parameters' not in shared


def test_descriptive_mixed_types_and_independent_type_failure():
    frame=pd.DataFrame({'x':np.arange(20),'category':['A','B']*10,'date':pd.date_range('2026-01-01',periods=20)})
    data=storage.save('all types',frame)
    spec=AnalysisConfig(method='descriptive',features=list(frame.columns))
    assert check(data['id'],spec)['valid']
    for result in [run(frame,spec),sql_analysis.run(data['id'],spec)]:
        rows={row['column']:row for row in result['tables'][0]['rows']}
        assert set(rows)==set(frame.columns)
        assert rows['category']['count']==20 and rows['category']['unique']==2
        assert rows['date']['count']==20
        assert rows['category']['min']=='A' and rows['category']['max']=='B'
        assert rows['date'].get('mean') is None and rows['category'].get('std') is None
        json.dumps(result,allow_nan=False)
    partial=AnalysisConfig(method='normality',features=['x','category'])
    assert check(data['id'],partial)['valid']
    assert sql_analysis.run(data['id'],partial)['column_results'][1]['status']=='failed'

@pytest.mark.parametrize('execution_mode',['exact','sample'])
def test_anova_row_counts_remain_available_for_each_column(execution_mode):
    frame=pd.DataFrame({'group':['a']*12+['b']*12,'x':np.arange(24,dtype=float),'y':np.arange(24,dtype=float) ** 2})
    frame.loc[[0,1,12,13],'y']=np.nan
    source=storage.save('anova-row-counts',frame)
    spec=AnalysisConfig(method='anova',features=['x','y'],group='group',execution_mode=execution_mode,sample_size=100)
    result=sql_analysis.run(source['id'],spec)
    assert result['used_rows'] is None  # No misleading total across independent tests.
    counts={entry['column']:(entry['result']['used_rows'],entry['result']['dropped_rows']) for entry in result['column_results']}
    assert counts=={'x':(24,0),'y':(20,4)}
    assert [(row['used_rows'],row['dropped_rows']) for row in result['tables'][0]['rows']]==[(24,0),(20,4)]
    single=sql_analysis.run(source['id'],spec.model_copy(update={'features':['y']}))
    assert (single['used_rows'],single['dropped_rows'])==(20,4)
