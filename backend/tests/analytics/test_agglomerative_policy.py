from types import SimpleNamespace
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics.agglomerative_policy import options,budget,validate
from app.features.analytics import adaptive


def request(seed=42,**changes):
    h=SimpleNamespace(agglomerative_clusters=1,agglomerative_linkage='ward',agglomerative_metric='euclidean',seed=seed)
    values={'method':'agglomerative_clustering','features':['x'],'hyperparameters':h,'target':'stale','group':'stale','order_columns':['stale'],'sample_size':100}
    values.update(changes)
    return AnalysisConfig.model_construct(**values)


def test_budget_joint_proxy_and_supported_settings():
    spec=request();validate(spec,['x'])
    assert options(spec)=={'n_clusters':1,'linkage':'ward','metric':'euclidean','compute_full_tree':True,'compute_distances':True}
    bounds=budget(spec,[str(i) for i in range(20)])
    assert bounds['row_budget']==2000 and bounds['estimated_work_units']==80000000
    assert bounds['estimated_distance_memory_bytes']<=bounds['distance_memory_limit_bytes']==64*1024*1024
    for changes in [{'persist_model':True},{'scenario_run_id':'old'},{'execution_mode':'latest'}]:
        with pytest.raises(HTTPException):validate(request(**changes),['x'])
    bad=request();bad.hyperparameters.agglomerative_metric='cosine'
    with pytest.raises(HTTPException):validate(bad,['x'])
    with pytest.raises(HTTPException):validate(spec,list(map(str,range(21))))


def test_method_only_seed_is_repeatable_sql_and_frame_and_exact_is_strict():
    frame=pd.DataFrame({'x':np.arange(5000,dtype=float),'stale':[None]*5000})
    profile={'rows':len(frame),'columns':[{'name':'x','dtype':'DOUBLE','numeric':True},{'name':'stale','dtype':'VARCHAR','numeric':False}]}
    con=duckdb.connect();con.register('input',frame)
    sql_values=[];frame_values=[]
    for seed in [7,7,19]:
        spec=request(seed)
        query,selection=adaptive.prepare_sql(con,'SELECT * FROM input',spec,profile)
        sql_values.append(con.execute(f'SELECT x FROM ({query}) ORDER BY x').fetchall())
        selected,receipt=adaptive.prepare_frame(frame,spec)
        frame_values.append(sorted(selected.x))
        assert selection.receipt()['seed']==receipt.receipt()['seed']==seed
        assert selection.eligible==receipt.eligible==5000
        assert selection.selected==receipt.selected==100
    assert sql_values[0]==sql_values[1] and sql_values[0]!=sql_values[2]
    assert frame_values[0]==frame_values[1] and frame_values[0]!=frame_values[2]
    with pytest.raises(HTTPException):adaptive.prepare_sql(con,'SELECT * FROM input',request(execution_mode='exact'),profile)
    with pytest.raises(HTTPException):adaptive.prepare_frame(frame,request(execution_mode='exact'))


def test_original_model_sampling_retains_fixed42_despite_h_seed():
    frame=pd.DataFrame({'x':np.arange(5000,dtype=float),'z':np.sin(np.arange(5000))})
    results=[]
    for seed in [7,19]:
        spec=AnalysisConfig(method='kmeans',features=['x','z'],execution_mode='sample',sample_size=100,hyperparameters={'seed':seed})
        selected,selection=adaptive.prepare_frame(frame,spec)
        results.append(selected.index.tolist())
        assert selection.receipt()['seed']==42
    assert results[0]==results[1]
