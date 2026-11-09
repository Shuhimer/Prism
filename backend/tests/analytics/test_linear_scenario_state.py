"""Linear scenarios must exist for sampled and frame routes, without test leakage."""
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.simulation import ScenarioRequest,predict,simulate
from fastapi.testclient import TestClient
from app.main import app
from ..support.analysis_jobs import complete


def frame():
    rng=np.random.default_rng(23);x=rng.normal(size=120);z=rng.normal(size=120)
    return pd.DataFrame({'x':x,'z':z,'y':2*x-.4*z+rng.normal(0,.2,120)})


def test_frame_scenario_reuses_fitted_training_model_and_training_bounds():
    data=frame();spec=AnalysisConfig(method='regression',features=['x','z'],target='y',hyperparameters={'seed':7})
    fitted=run(data,spec);state=fitted['simulation'];train,test=train_test_split(data,test_size=.25,random_state=7)
    native=LinearRegression().fit(train[['x','z']],train.y)
    assert state['baseline']==pytest.approx(train[['x','z']].median().tolist())
    assert state['minimum']==pytest.approx(train[['x','z']].min().tolist())
    assert state['maximum']==pytest.approx(train[['x','z']].max().tolist())
    for values in [[.2,-.4],[1.,2.]]:
        assert predict(state,values)['prediction']==pytest.approx(native.predict(pd.DataFrame([values],columns=['x','z']))[0])
    altered=data.copy();altered.loc[test.index,'y']+=1000
    assert run(altered,spec)['simulation']==state


@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_explicit_sample_retains_multivariable_scenario(tmp_path,monkeypatch,engine):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    source=storage.save('sampled regression',frame());spec=AnalysisConfig(method='regression',features=['x','z'],target='y',execution_mode='sample',sample_size=80)
    fitted=sql_analysis.run(source['id'],spec);state=fitted['simulation']
    assert fitted['used_rows']==80 and fitted['source_rows']==120
    baseline=dict(zip(state['features'],state['baseline']))
    outcome=simulate(state,ScenarioRequest(values={**baseline,'x':.2,'z':-.4},surface={'x':'x','y':'z','x_lower':-1,'x_upper':1,'y_lower':-1,'y_upper':1,'points':3}))
    assert len(outcome['surface']['cells'])==9
    assert outcome['scenario']['prediction']==pytest.approx(predict(state,[.2,-.4])['prediction'])


def test_actual_stored_ols_scenario_retains_finite_inverse_affine_extrapolation(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'finite-affine.sqlite3')
    x=np.linspace(0.,1.,20)
    with TestClient(app) as client:
        dataset=storage.save('Finite extrapolated affine result',pd.DataFrame({'x':x,'y':-1e308+1.1e308*x}))['id']
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json={
            'method':'regression','features':['x'],'target':'y','execution_mode':'exact'}))
        result=client.post(f'/api/analysis-runs/{job["id"]}/simulate',json={'values':{'x':2.}})
        assert result.status_code==200,result.text
        assert result.json()['scenario']['prediction']==pytest.approx(1.2e308,rel=1e-13)
        assert result.json()['outside_training_range']==['x']
        overflow=client.post(f'/api/analysis-runs/{job["id"]}/simulate',json={'values':{'x':3.}})
        assert overflow.status_code==422
        assert 'nonfinite' in overflow.text.lower()


def test_binary_affine_cancellation_preserves_existing_probability_branch():
    state={'version':1,'kind':'linear','features':['x'],'mean':[0.],'scale':[1.],
        'coef':[[1.1e308]],'intercept':[-1e308],'classification':True,'classes':['no','yes']}
    assert predict(state,[2.])=={'prediction':'yes','probabilities':{'no':0.,'yes':1.}}
