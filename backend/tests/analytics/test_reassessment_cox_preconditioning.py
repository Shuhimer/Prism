"""Cox fit/scenarios preserve predictor units and validate portable stages."""
import copy

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app.analysis import AnalysisConfig, run
from app.features.analytics.simulation import predict, simulate, ScenarioRequest
from fastapi.testclient import TestClient
from app import storage
from app.main import app
from ..support.analysis_jobs import complete
from ..support.legacy_scenario_reader_832fdb1 import predict as old_predict


def fitted(multiplier=1.):
    n=120
    frame=pd.DataFrame({'x':np.linspace(-1,1,n)*multiplier,'z':np.cos(np.arange(n))*multiplier,
        'duration':np.arange(1,n+1,dtype=float),'event':(np.arange(n)%3!=0).astype(int)})
    return run(frame,AnalysisConfig(method='cox_ph',features=['x','z'],target='duration',event_column='event',
        hyperparameters={'survival_time':60}))


@pytest.mark.parametrize('units',[1e200,1e-200])
def test_cox_same_standardized_coefficients_and_scenario_surface(units):
    ordinary=fitted();scaled=fitted(units)
    assert [row['coefficient'] for row in scaled['tables'][0]['rows']]==pytest.approx(
        [row['coefficient'] for row in ordinary['tables'][0]['rows']],rel=1e-7,abs=1e-8)
    assert np.isfinite(scaled['simulation']['mean']).all() and np.isfinite(scaled['simulation']['scale']).all()
    assert scaled['simulation']['minimum'][0]==-units and scaled['simulation']['maximum'][0]==units
    assert predict(scaled['simulation'],[.2*units,-.1*units])==pytest.approx(predict(ordinary['simulation'],[.2,-.1]))
    assert scaled['simulation']['kind']=='preconditioned_v2' and scaled['simulation']['version']==2
    with pytest.raises(HTTPException) as rejected:old_predict(scaled['simulation'],[.2*units,-.1*units])
    assert rejected.value.status_code==422
    def scenario(result,factor):
        return simulate(result['simulation'],ScenarioRequest(values={'x':.2*factor,'z':-.1*factor},
            vary='x',lower=-.5*factor,upper=.5*factor,points=5,
            surface={'x':'x','y':'z','x_lower':-.5*factor,'x_upper':.5*factor,
                'y_lower':-.5*factor,'y_upper':.5*factor,'points':3}))
    left,right=scenario(ordinary,1.),scenario(scaled,units)
    assert right['scenario']['prediction']==pytest.approx(left['scenario']['prediction'])
    assert [row['prediction'] for row in right['curve']]==pytest.approx([row['prediction'] for row in left['curve']])
    # Compare outputs only: the surface input coordinates deliberately change units.
    assert [row['value'] for row in right['surface']['cells']]==pytest.approx([row['value'] for row in left['surface']['cells']])


@pytest.mark.parametrize('field,value',[('anchor',[0.]),('anchor',[float('inf'),0.]),
    ('prescale',[0.,1.]),('prescale',[-1.,1.]),('prescale',[float('nan'),1.])])
def test_malformed_preconditioning_rejects(field,value):
    state=copy.deepcopy(fitted()['simulation']);state['preconditioning'][field]=value
    with pytest.raises(HTTPException) as error:predict(state,[0.,0.])
    assert error.value.status_code==422


def test_optional_stage_preserves_legacy_and_applies_to_linear_state():
    state={'kind':'linear','features':['x'],'mean':[1.],'scale':[2.],'coef':[3.],
        'intercept':4.,'classification':False}
    assert predict(state,[5.])['prediction']==10.
    state['preconditioning']={'anchor':[10.],'prescale':[2.]}
    state.update(version=2,kind='preconditioned_v2',model_kind='linear')
    assert predict(state,[20.])['prediction']==10.


@pytest.mark.parametrize('changes',[{'version':3},{'version':1},{'model_kind':'unknown'},
    {'model_kind':'preconditioned_v2'},{'kind':'linear'},{'preconditioning':None}])
def test_protocol_rejects_unsupported_or_unwrapped_preprocessing(changes):
    state=fitted()['simulation'];state.update(changes)
    with pytest.raises(HTTPException) as error:predict(state,[0.,0.])
    assert error.value.status_code==422


def test_protocol_rejects_missing_stage_and_unknown_legacy_version():
    state=fitted()['simulation'];state.pop('preconditioning')
    with pytest.raises(HTTPException):predict(state,[0.,0.])
    legacy={'version':7,'kind':'linear','features':['x'],'mean':[1.],'scale':[2.],
        'coef':[3.],'intercept':4.,'classification':False}
    with pytest.raises(HTTPException):predict(legacy,[5.])
    legacy['version']=1
    assert predict(legacy,[5.])==old_predict(legacy,[5.])


@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_actual_source_preflight_and_stored_cox_scenario(engine,tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'cox.sqlite3')
    n=120;units=1e200
    frame=pd.DataFrame({'x':np.linspace(-1,1,n)*units,'z':np.cos(np.arange(n))*units,
        'duration':np.arange(1,n+1,dtype=float),'event':(np.arange(n)%3!=0).astype(int)})
    config={'method':'cox_ph','features':['x','z'],'target':'duration','event_column':'event',
        'hyperparameters':{'survival_time':60}}
    with TestClient(app) as client:
        dataset=storage.save('Cox engineering units',frame)['id']
        checked=client.post(f'/api/datasets/{dataset}/analysis/validate',json=config)
        assert checked.status_code==200 and checked.json()['valid'],checked.text
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))
        response=client.post(f'/api/analysis-runs/{job["id"]}/simulate',json={'values':{'x':.2*units,'z':-.1*units}})
        assert response.status_code==200,response.text
        expected=predict(fitted()['simulation'],[.2,-.1])['prediction']
        assert response.json()['scenario']['prediction']==pytest.approx(expected)
        state=job['result']['analysis']['simulation']
        assert state['baseline']==pytest.approx(np.median(frame[['x','z']],axis=0))
