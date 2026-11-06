import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check

@pytest.fixture
def ordered(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    i=np.arange(80)
    return pd.DataFrame({'time':i//4,'sequence':i%4,'reading':np.sin(i/4)+i/30})

@pytest.mark.parametrize('method',['autoregression','cusum','pettitt'])
def test_composite_order_sorts_ties_in_direct_and_dataset_paths(ordered,method):
    spec=AnalysisConfig(method=method,features=['reading'],order_columns=['time','sequence'],hyperparameters={'lags':3,'horizon':2})
    direct=run(ordered.sample(frac=1,random_state=17),spec)
    assert direct['used_rows']==80
    source=storage.save('ordered',ordered.sample(frac=1,random_state=19))
    preflight=check(source['id'],spec)
    assert preflight['valid'],preflight
    result=sql_analysis.run(source['id'],spec)
    assert result['used_rows']==80
    assert result['metrics']==direct['metrics']
    if method=='autoregression':
        assert result['evaluation']['order_columns']==['time','sequence']
        assert result['evaluation']['observation_basis']=='observation_steps'
    with pytest.raises(HTTPException):run(ordered,spec.model_copy(update={'order_columns':[],'order_column':'time'}))

@pytest.mark.parametrize('bad',['duplicate','missing','infinite'])
@pytest.mark.parametrize('method',['autoregression','cusum','pettitt'])
def test_invalid_combined_keys_fail_before_and_during_execution(ordered,bad,method):
    if bad=='duplicate':ordered.loc[1,['time','sequence']]=ordered.loc[0,['time','sequence']]
    if bad=='missing':ordered.loc[1,'sequence']=np.nan
    if bad=='infinite':ordered['sequence']=ordered.sequence.astype(float);ordered.loc[1,'sequence']=np.inf
    spec=AnalysisConfig(method=method,features=['reading'],order_columns=['time','sequence'],hyperparameters={'lags':3})
    source=storage.save('bad order',ordered)
    assert not check(source['id'],spec)['valid']
    with pytest.raises(HTTPException):run(ordered,spec)


def test_composite_keys_are_all_excluded_from_recommended_measure_roles():
    from app.features.analytics.feature_candidates import required_roles
    spec=AnalysisConfig(method='autoregression',order_columns=['time','sequence'])
    assert required_roles(spec)==['time','sequence']
