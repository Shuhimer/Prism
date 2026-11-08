"""Final density/noise and native QQ central source/permissions contracts."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis,execution
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check
from app.charts import ChartConfig
from app.query_models import CrossFilter,TableQuery

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'final-cycle.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')


def spec(**changes):
    values={'method':'hdbscan','features':['x'],'hyperparameters':{'hdbscan_min_cluster_size':5,'hdbscan_min_samples':2}}
    values.update(changes)
    return AnalysisConfig(**values)


def test_allnoise_is_valid_and_nofit_preflight_respects_effective_samples(monkeypatch):
    from app.features.analytics import density_hierarchy as module
    frame=pd.DataFrame({'x':[1.,2.,3.]});saved=storage.save('allnoise',frame)
    original=module.HDBSCAN.fit
    monkeypatch.setattr(module.HDBSCAN,'fit',lambda *a,**k:pytest.fail('preflight must not fit HDBSCAN'))
    checked=check(saved['id'],spec())
    assert checked['valid'] and checked['cohort_validation']['effective_min_samples']==2
    assert 'scaled' not in checked['cohort_validation'] and 'values' not in checked['cohort_validation']
    invalid=check(saved['id'],spec(hyperparameters={'hdbscan_min_cluster_size':5,'hdbscan_min_samples':0}))
    assert not invalid['valid'] and 'effective minimum samples is 5' in invalid['errors'][0]
    monkeypatch.setattr(module.HDBSCAN,'fit',original)
    for result in [sql_analysis.run(saved['id'],spec()),run(frame,spec())]:
        model=result['density_model']
        assert model['cluster_count']==0 and model['noise_count']==result['used_rows']==3
        assert model['status']=='all_noise' and model['excluded_invalid_rows']==0
        assert model['noise_fraction']==1 and len(result['plot']['data'])==3
        assert all(row['group']=='Noise' for row in result['plot']['data'])
        assert result['tables'][0]['rows']==[]


def test_density_original_source_counts_sampling_seed_and_unsupported_workflows(monkeypatch):
    from app.features.analytics import scenarios
    values=np.arange(5000,dtype=float);values[:11]=np.nan
    saved=storage.save('population',pd.DataFrame({'x':values}))
    request=spec(target='unused',group='unused',order_column='unused',execution_mode='sample',sample_size=100,
                 hyperparameters={'hdbscan_min_cluster_size':5,'hdbscan_min_samples':2,'seed':9})
    checked=check(saved['id'],request)
    assert checked['valid'] and checked['automatic_selection']['seed']==9
    value=sql_analysis.run(saved['id'],request);model=value['density_model']
    assert value['source_rows']==model['source_rows']==5000
    assert value['automatic_selection']['eligible_rows']==model['eligible_rows']==4989
    assert value['automatic_selection']['seed']==9 and model['excluded_invalid_rows']==11
    assert model['fitted_rows']==model['displayed_rows']==100
    assert model['noise_count']+model['profiled_members']+model['omitted_clustered_members']==100
    assert model['settings']['algorithm']=='brute' and model['settings']['copy']
    monkeypatch.setattr(scenarios,'saved_result',lambda *a,**k:pytest.fail('reject before snapshot shortcut'))
    for changes in [{'scenario_run_id':'old','scenario':{'values':{'x':1.}}},{'persist_model':True},{'tuning':{'enabled':True}},{'execution_mode':'latest'}]:
        with pytest.raises(HTTPException):sql_analysis.run(saved['id'],AnalysisConfig.model_validate({**request.model_dump(),**changes}))


def test_million_density_source_collects_only_bounded_projected_rows(monkeypatch):
    observed=[];original=sql_analysis.run_frame
    def bounded(frame,request):
        observed.append(len(frame));assert len(frame)<=2000 and frame.columns.tolist()==['x']
        return original(frame,request)
    monkeypatch.setattr(sql_analysis,'run_frame',bounded)
    source='SELECT sin(i*.01)::DOUBLE x,NULL::VARCHAR ignored FROM range(1000000) r(i)'
    profile={'rows':1000000,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'},{'name':'ignored','numeric':False,'dtype':'VARCHAR'}]}
    request=spec(target='unused',group='unused',hyperparameters={'hdbscan_min_cluster_size':5,'hdbscan_min_samples':2,'seed':17})
    result=sql_analysis._run('unused',request,source_override=source,profile_override=profile)
    assert observed==[2000] and result['source_rows']==1000000 and result['used_rows']==2000
    model=result['density_model']
    assert model['eligible_rows']==1000000 and model['excluded_invalid_rows']==0
    assert result['automatic_selection']['seed']==17
    assert len(result['plot']['data'])==2000 and len(result['tables'][0]['rows'])<=50 and len(result['tables'][1]['rows'])<=1000
    assert model['noise_count']+model['profiled_members']+model['omitted_clustered_members']==2000


def test_qq_no_source_x_and_native_integer_tie_predicates_replay_both_paths():
    from app.features.visualization.contracts import selection_roles,catalog
    config=ChartConfig(kind='qq',x='inactive',y='v',group='g',time_unit='day',point_mode='full',measures=['inactive'])
    assert config.x=='' and config.time_unit=='raw' and config.measures==[]
    assert selection_roles(config,{'v':'BIGINT','g':'VARCHAR'})==[('v','in'),('g','in')]
    entry=next(c for c in catalog()['charts'] if c['kind']=='qq')
    assert not entry['x_required'] and entry['point_modes']==[]
    saved=storage.save('native-qq',pd.DataFrame({'v':np.array([2**53,2**53+1,2**53+1],dtype=np.int64),'g':[None,'(missing)','(missing)']}))
    chart=execution.chart(saved['id'],config)
    index=next(i for i,row in enumerate(chart['data']) if row['tie_count']==2)
    conditions=[CrossFilter(**item) for item in chart['selections'][index]['conditions']]
    assert next(c.values for c in conditions if c.column=='v')==[str(2**53+1)]
    table=execution.query(saved['id'],TableQuery(columns=['v','g'],filters=conditions))
    target=execution.chart(saved['id'],ChartConfig(kind='bar',x='g',y='v',cross_filters=conditions))
    assert table['engine']=='polars' and table['total_rows']==target['source_rows']==2
    assert all(c.operator=='in' for c in conditions)


def test_current_runtime_leaf_positive_epsilon_explained_in_actual_preflight_and_blocks_execution(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.features.analytics import density_hierarchy as module
    rng=np.random.default_rng(0)
    data=np.r_[rng.normal([-3,0],.1,(100,2)),rng.normal([3,0],.1,(100,2)),[[0,5],[0,-5],[8,8],[-8,-8]]]
    saved=storage.save('runtime-boundary',pd.DataFrame(data,columns=['x','z']))
    request=AnalysisConfig(method='hdbscan',features=['x','z'],hyperparameters={'hdbscan_selection_method':'leaf','hdbscan_selection_epsilon':.1})
    monkeypatch.setattr(module.HDBSCAN,'fit',lambda *a,**k:pytest.fail('unsupported runtime combination must reject before fit'))
    with TestClient(app) as client:
        response=client.post(f"/api/datasets/{saved['id']}/analysis/validate",json=request.model_dump())
        assert response.status_code==200 and not response.json()['valid']
        assert 'leaf' in response.json()['errors'][0] and 'positive' in response.json()['errors'][0]
    with pytest.raises(HTTPException) as error:sql_analysis.run(saved['id'],request)
    assert error.value.status_code==422 and 'installed sklearn' in error.value.detail
    assert request.hyperparameters.hdbscan_selection_method=='leaf' and request.hyperparameters.hdbscan_selection_epsilon==.1
