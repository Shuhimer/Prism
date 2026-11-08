"""Actual bounded hierarchy adapters, no-fit preflight and native Gantt contracts."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def spec(**changes):
    values={'method':'agglomerative_clustering','features':['x'],'hyperparameters':{'agglomerative_clusters':1}}
    values.update(changes)
    return AnalysisConfig(**values)


def test_no_fit_preflight_allows_two_constant_rows_and_explains_cosine(monkeypatch):
    from app.features.analytics import agglomerative as module
    saved=storage.save('constant',pd.DataFrame({'x':[7.,7.]}))
    original=module.AgglomerativeClustering.fit
    monkeypatch.setattr(module.AgglomerativeClustering,'fit',lambda *a,**k:pytest.fail('preflight must not fit a linkage'))
    before=check(saved['id'],spec())
    assert before['valid'] and before['valid_rows']==2 and before['warnings']
    assert before['cohort_validation']['constant_features']==['x']
    assert 'scaled' not in before['cohort_validation'] and 'centers' not in before['cohort_validation']
    bad=spec(hyperparameters={'agglomerative_clusters':1,'agglomerative_linkage':'average','agglomerative_metric':'cosine'})
    assert not check(saved['id'],bad)['valid']
    monkeypatch.setattr(module.AgglomerativeClustering,'fit',original)
    assert sql_analysis.run(saved['id'],spec())['used_rows']==2
    assert run(pd.DataFrame({'x':[7.,7.]}),spec())['used_rows']==2


def test_uniform_selection_receipts_and_unused_roles_are_truthful():
    values=np.arange(5000,dtype=float);values[:11]=np.nan
    frame=pd.DataFrame({'x':values})
    saved=storage.save('population',frame)
    request=spec(target='unused_target',group='unused_group',order_column='unused_order',execution_mode='sample',sample_size=100,
                 hyperparameters={'agglomerative_clusters':2,'seed':9})
    before=check(saved['id'],request)
    assert before['valid'] and before['valid_rows']==100 and before['automatic_selection']['seed']==9
    results=[sql_analysis.run(saved['id'],request),run(frame,request)]
    for result in results:
        receipt=result['automatic_selection'];model=result['agglomerative_model']
        assert result['source_rows']==5000 and result['used_rows']==100
        assert receipt['eligible_rows']==model['eligible_rows']==4989
        assert receipt['seed']==9 and receipt['excluded_invalid_rows']==model['excluded_invalid_rows']==11
        assert model['source_rows']==5000 and model['displayed_rows']==model['fitted_rows']==100
        assert model['merge_count']==99 and model['displayed_merges']==40 and model['omitted_merges']==59
        assert len(result['plot']['data'])==100
        assert all('left' not in row and 'right' not in row for row in result['tables'][2]['rows'])
    with pytest.raises(HTTPException):sql_analysis.run(saved['id'],request.model_copy(update={'execution_mode':'exact'}))


def test_unsupported_workflows_reject_before_saved_scenario_shortcut(monkeypatch):
    from app.features.analytics import scenarios
    saved=storage.save('workflow',pd.DataFrame({'x':[1.,2.,3.]}))
    monkeypatch.setattr(scenarios,'saved_result',lambda *a,**k:pytest.fail('reject before reading a scenario snapshot'))
    for changes in [{'scenario_run_id':'old','scenario':{'values':{'x':1.}}},{'persist_model':True},{'tuning':{'enabled':True}},{'execution_mode':'latest'}]:
        with pytest.raises(HTTPException):sql_analysis.run(saved['id'],spec(**changes))


def test_gantt_native_time_roles_are_membership_only_and_not_numeric_y():
    from app.charts import ChartConfig
    from app.features.visualization.contracts import validate,selection_roles,catalog
    config=ChartConfig(kind='gantt',x='start',y='end',group='task',resource='resource')
    columns={'start':'TIMESTAMP_NS','end':'TIMESTAMP_NS','task':'VARCHAR','resource':'VARCHAR'}
    validate(config,columns)
    assert selection_roles(config,columns)==[('start','in'),('end','in'),('task','in'),('resource','in')]
    entry=next(item for item in catalog()['charts'] if item['kind']=='gantt')
    assert not entry['time_bucket'] and entry['group_required']
    validate(config.model_copy(update={'y':'start'}),columns)  # supplied zero-duration milestone
    with pytest.raises(HTTPException):validate(config.model_copy(update={'time_unit':'day'}),columns)


def test_million_source_reaches_numeric_service_only_as_bounded_complete_cohort(monkeypatch):
    observed=[];original=sql_analysis.run_frame
    def bounded(frame,request):
        observed.append(len(frame));assert len(frame)<=2000
        assert frame.columns.tolist()==['x']
        return original(frame,request)
    monkeypatch.setattr(sql_analysis,'run_frame',bounded)
    source='SELECT sin(i*.1)::DOUBLE x,NULL::VARCHAR ignored FROM range(1000000) r(i)'
    profile={'rows':1000000,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'},{'name':'ignored','numeric':False,'dtype':'VARCHAR'}]}
    request=spec(target='missing_target',group='missing_group',hyperparameters={'agglomerative_clusters':2,'seed':17})
    result=sql_analysis._run('unused',request,source_override=source,profile_override=profile)
    assert observed==[2000] and result['source_rows']==1000000 and result['used_rows']==2000
    assert result['automatic_selection']['seed']==17
    assert result['agglomerative_model']['eligible_rows']==1000000
    assert len(result['plot']['data'])==2000 and len(result['tables'][2]['rows'])==40
