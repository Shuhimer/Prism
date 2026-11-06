"""Joint geometry is useful screening, never calibrated prediction confidence."""
import json
import numpy as np
import pandas as pd
import pytest
from app.features.analytics.input_support import summarize, from_moments, diagnose
from app.features.analytics.simulation import simulate, ScenarioRequest
from app import analysis, sql_analysis, storage


def correlated(n=600, noise=.01):
    rng=np.random.default_rng(14)
    x=rng.normal(size=n)
    return np.column_stack([x,2*x+rng.normal(scale=noise,size=n)])


def test_correlated_joint_input_can_fail_inside_individual_ranges():
    x=correlated()
    summary=summarize(x)
    assert summary['status']=='ready' and summary['rank']==2
    scenario=[1.,-2.]
    assert np.all(scenario>=x.min(axis=0)) and np.all(scenario<=x.max(axis=0))
    assert diagnose(summary,scenario)['status']=='outside'
    assert diagnose(summary,[.1,.2])['status']=='within_summary'


def test_rank_deficiency_never_certifies_support_but_detects_subspace_departure():
    summary=summarize(correlated(noise=0))
    assert summary['rank']==1
    inside=diagnose(summary,[.1,.2])
    assert inside['status']=='unknown' and inside['reason']=='rank_deficient'
    outside=diagnose(summary,[1.,-2.])
    assert outside['status']=='outside' and outside['reason']=='outside_training_subspace'


def test_constant_predictor_and_high_dimension_and_small_populations():
    x=np.column_stack([np.linspace(-1,1,100),np.full(100,4.)])
    summary=summarize(x)
    assert diagnose(summary,[0.,4.])['status']=='unknown'
    assert diagnose(summary,[0.,4.1])['reason']=='constant_feature_changed'
    for rows,p,reason in [(20,2,'insufficient_training_rows'),(100,21,'high_dimension')]:
        value=summarize(np.ones((rows,p)))
        assert value['status']=='unknown' and value['reason']==reason
        assert diagnose(value,[1.]*p)['status']=='unknown'
    assert diagnose(None,[1,2])['reason']=='not_recorded'


def test_affine_unit_changes_preserve_joint_distance():
    x=correlated(noise=.2)
    a=summarize(x)
    b=summarize(x*np.array([1e9,1e-9])+np.array([100.,-2e-9]))
    first=diagnose(a,[1.,-2.])
    second=diagnose(b,[1e9+100.,-4e-9])
    assert first['status']==second['status']=='outside'
    assert first['distance']==pytest.approx(second['distance'],rel=1e-8)


def test_summaries_are_bounded_moments_without_training_rows():
    rng=np.random.default_rng(11)
    value=summarize(rng.normal(size=(10000,20)))
    assert value['training_rows']==10000 and value['feature_count']==20
    assert len(json.dumps(value,allow_nan=False))<16000
    assert set(value)=={'version','method','status','training_rows','feature_count','rank','mean','scale','constant','vectors','eigenvalues','active','radius','null_tolerance'}
    assert np.shape(value['vectors'])==(20,20)


def test_invalid_moments_and_overflow_do_not_claim_support():
    assert from_moments(100,[0,0],[[1,2],[2,1]])['status']=='unknown'
    assert summarize(np.full((100,2),np.nan))['status']=='unknown'
    summary=summarize(correlated())
    result=diagnose(summary,[1e308,-1e308])
    assert result['status']=='unknown' and result['reason']=='numerical_overflow'


def model_result():
    x=correlated()
    frame=pd.DataFrame({'a':x[:,0],'b':x[:,1],'target':x.sum(axis=1)})
    config=analysis.AnalysisConfig(method='ridge',features=['a','b'],target='target',observation_unit='independent')
    return analysis.run(frame,config)


def test_main_curve_grid_and_saved_export_keep_support(monkeypatch):
    from app import analysis_runs
    from app.features.analytics.scenarios import saved_result
    source={**model_result(),'dataset_id':'dataset'}
    state=source['simulation']
    spec=ScenarioRequest(values={'a':1.,'b':-2.},vary='a',lower=-1,upper=1,points=3,
        surface={'x':'a','y':'b','x_lower':-1,'x_upper':1,'y_lower':-2,'y_upper':2,'points':3})
    result=simulate(state,spec)
    assert result['outside_training_range']==[]
    assert result['scenario']['joint_support']['status']=='outside'
    assert all('joint_support' in row for row in result['curve'])
    assert result['surface']['joint_support_counts']['outside']>0
    assert any(c['support_status']=='within_summary' for c in result['surface']['cells'])
    monkeypatch.setattr(analysis_runs,'get',lambda _: {'result':source})
    saved=saved_result('dataset',analysis.AnalysisConfig(method='ridge',scenario_run_id='run',scenario=spec))
    assert saved['tables'][1]['rows'][1]['support_status']=='outside'
    assert 'support_distance' in saved['tables'][-1]['columns']
    assert saved['plot']['surface']==result['surface']
    assert all('support_status' in row for row in saved['tables'][2]['rows'])
    assert 'confidence' not in result['scenario']['joint_support']


def test_sql_summary_uses_training_moments_and_keeps_streaming_execution(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    x=correlated()
    saved=storage.save('Joint',pd.DataFrame({'a':x[:,0],'b':x[:,1],'target':x.sum(axis=1)}))
    result=sql_analysis.run(saved['id'],analysis.AnalysisConfig(method='regression',features=['a','b'],target='target'))
    state=result['simulation']
    assert state['input_support']['training_rows']==result['evaluation']['train_rows']
    assert state['input_support']['mean']==state['baseline']
    assert diagnose(state['input_support'],[1.,-2.])['status']=='outside'
    assert result['engine']=='duckdb'
