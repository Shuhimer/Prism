"""Linear scenarios must exist for sampled and frame routes, without test leakage."""
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.simulation import ScenarioRequest,predict,simulate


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
