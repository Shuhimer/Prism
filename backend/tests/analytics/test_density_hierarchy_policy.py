from types import SimpleNamespace
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics import adaptive
from app.features.analytics.density_hierarchy_policy import options,budget,validate,effective_min_samples
from app.features.analytics.density_hierarchy_preflight import check


def request(seed=42,**changes):
    h=SimpleNamespace(hdbscan_min_cluster_size=5,hdbscan_min_samples=0,hdbscan_selection_method='eom',
        hdbscan_allow_single_cluster=False,hdbscan_selection_epsilon=0.,seed=seed)
    values={'method':'hdbscan','features':['x'],'hyperparameters':h,'sample_size':100,'target':'stale','group':'stale','order_column':'stale'}
    values.update(changes)
    return AnalysisConfig.model_construct(**values)


def test_options_effective_minimum_quadratic_bounds_and_workflow_gate():
    spec=request();validate(spec,['x'])
    settings=options(spec)
    assert settings['min_samples']==effective_min_samples(spec)==5
    assert settings['algorithm']=='brute' and settings['copy'] and settings['n_jobs']==1
    assert settings['metric']=='euclidean' and 'random_state' not in settings
    resource=budget(spec,list(map(str,range(20))))
    assert resource['row_budget']==2000 and resource['estimated_work_units']<=100000000
    assert resource['estimated_distance_memory_bytes']<=resource['distance_memory_limit_bytes']
    for changes in [{'execution_mode':'latest'},{'persist_model':True},{'scenario_run_id':'old'}]:
        with pytest.raises(HTTPException):validate(request(**changes),['x'])


def test_no_fit_preflight_does_not_clip_minimum_samples_and_allnoise_threshold_is_valid(monkeypatch):
    from app.features.analytics import density_hierarchy as module
    monkeypatch.setattr(module.HDBSCAN,'fit',lambda *a,**k:pytest.fail('preflight must not fit density hierarchy'))
    con=duckdb.connect();source='SELECT i::DOUBLE x FROM range(3) r(i)'
    profile={'rows':3,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'}]}
    failed=check(con,source,request(),profile)
    assert not failed['valid'] and 'effective minimum samples is 5' in failed['errors'][0]
    spec=request();spec.hyperparameters.hdbscan_min_samples=2
    valid=check(con,source,spec,profile)
    assert valid['valid'] and valid['cohort_validation']['effective_min_samples']==2
    assert 'scaled' not in valid['cohort_validation'] and 'values' not in valid['cohort_validation']


def test_actual_method_seed_and_exact_budget_preserve_original_fixed42_models():
    frame=pd.DataFrame({'x':np.arange(5000,dtype=float)})
    con=duckdb.connect();con.register('input',frame)
    profile={'rows':5000,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'}]}
    sql_values=[];frame_values=[]
    for seed in [7,7,19]:
        selected,receipt=adaptive.prepare_sql(con,'SELECT * FROM input',request(seed),profile)
        sql_values.append(con.execute(f'SELECT x FROM ({selected}) ORDER BY x').fetchall())
        bounded,other=adaptive.prepare_frame(frame,request(seed))
        frame_values.append(sorted(bounded.x))
        assert receipt.receipt()['seed']==other.receipt()['seed']==seed
    assert sql_values[0]==sql_values[1] and sql_values[0]!=sql_values[2]
    assert frame_values[0]==frame_values[1] and frame_values[0]!=frame_values[2]
    with pytest.raises(HTTPException):adaptive.prepare_sql(con,'SELECT * FROM input',request(execution_mode='exact'),profile)
    original=AnalysisConfig(method='kmeans',features=['x'],execution_mode='sample',sample_size=100,hyperparameters={'seed':19})
    _,receipt=adaptive.prepare_frame(frame,original)
    assert receipt.receipt()['seed']==42


def test_current_runtime_leaf_positive_epsilon_is_rejected_without_changing_requested_settings():
    spec=request();spec.hyperparameters.hdbscan_selection_method='leaf';spec.hyperparameters.hdbscan_selection_epsilon=.1
    with pytest.raises(HTTPException) as error:validate(spec,['x'])
    assert error.value.status_code==422 and 'installed sklearn' in error.value.detail
    assert options(spec)['cluster_selection_method']=='leaf' and options(spec)['cluster_selection_epsilon']==.1
    spec.hyperparameters.hdbscan_selection_epsilon=0.;validate(spec,['x'])
    spec.hyperparameters.hdbscan_selection_method='eom';spec.hyperparameters.hdbscan_selection_epsilon=.1;validate(spec,['x'])
