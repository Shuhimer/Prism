"""Actual model persistence/inference and heldout affine numeric counterexamples."""
import copy
import hashlib
import json
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import models,storage,execution,sql_analysis
from app.analysis import AnalysisConfig
from app.query_models import TableQuery

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'portable-review.sqlite')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY',raising=False)


def grid():
    unit=np.spacing(1e308)
    a=np.repeat(np.arange(-2,3,dtype=float),5);b=np.tile(np.arange(-2,3,dtype=float),5)
    x=1e308+unit*a;z=1e308+unit*b
    return pd.DataFrame({'x':x,'z':z,'y':2*(x-z)}),unit


def test_actual_signed_saved_grid_model_predicts_finite_cancelling_products():
    frame,unit=grid();saved=storage.save('Finite affine grid',frame)
    spec=AnalysisConfig(method='regression',features=['x','z'],target='y',execution_mode='exact')
    outcome=models.train(saved['id'],spec)
    stored=models.get(outcome['model_id']);artifact=stored['artifact']
    assert 'normalized_ols' in artifact['parameters']
    models.checked_artifact(artifact)
    direct=models.infer(artifact,frame[['x','z']].to_numpy())['prediction']
    assert np.isfinite(direct).all()
    assert np.max(np.abs((direct-frame.y.to_numpy())/unit))<1e-10
    initial=execution.query(outcome['output_dataset_id'],TableQuery(limit=100))['rows']
    assert all(row['analysis_status']=='predicted' for row in initial)
    assert np.array([row['analysis_prediction'] for row in initial])==pytest.approx(frame.y.to_numpy(),abs=unit*1e-10)
    prediction=models.predict(outcome['model_id'],saved['id'])
    rows=execution.query(prediction['id'],TableQuery(limit=100))['rows']
    assert all(row['analysis_status']=='predicted' for row in rows)
    assert [row['analysis_prediction'] for row in rows]==pytest.approx(direct,abs=unit*1e-10)
    # Normalized state is signed evidence too; editing it cannot bypass HMAC.
    with models.local_conn() as connection:
        raw=connection.execute('SELECT artifact FROM models WHERE id=?',(outcome['model_id'],)).fetchone()[0]
        forged=json.loads(raw);forged['parameters']['normalized_ols']['intercept']=1.
        payload=models.canonical(forged)
        connection.execute('UPDATE models SET artifact=?,digest=? WHERE id=?',(payload.decode(),hashlib.sha256(payload).hexdigest(),outcome['model_id']))
    with pytest.raises(HTTPException) as invalid:models.get(outcome['model_id'])
    assert invalid.value.status_code==409


def test_legacy_artifact_unchanged_and_normalized_state_shape_guarded():
    legacy={'schema_version':1,'method':'regression','features':['x'],'parameters':{'coefficients':[2.],'intercept':1.}}
    models.checked_artifact(legacy)
    assert models.infer(legacy,np.array([[1.],[2.]]))['prediction'].tolist()==[3.,5.]
    state={'anchor':[0.],'prescale':[1.],'coefficients':[1.],'intercept':0.,'target_anchor':0.,'target_scale':1.}
    for key,value in [('prescale',[0.]),('anchor',[float('nan')]),('coefficients',[1.,2.]),('target_scale',-1.)]:
        candidate=copy.deepcopy(legacy);candidate['schema_version']=2;candidate['parameters']['normalized_ols']={**state,key:value}
        with pytest.raises(HTTPException):models.checked_artifact(candidate)
    candidate=copy.deepcopy(legacy);candidate['parameters']['coefficients']=[None]
    with pytest.raises(HTTPException):models.checked_artifact(candidate)


def test_actual_saved_inverse_affine_cancellation_predicts_finite_outside_training():
    x=np.linspace(0.,1.,20);frame=pd.DataFrame({'x':x,'y':-1e308+1.1e308*x})
    saved=storage.save('Finite inverse affine',frame)
    outcome=models.train(saved['id'],AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact'))
    target=storage.save('Evaluation outside fit domain',pd.DataFrame({'x':[2.]}))
    prediction=models.predict(outcome['model_id'],target['id'])
    row=execution.query(prediction['id'],TableQuery(limit=10))['rows'][0]
    assert row['analysis_status']=='predicted'
    assert row['analysis_prediction']==pytest.approx(1.2e308,rel=1e-13)


def test_actual_hash_heldout_inverse_affine_matches_full_evaluation_scope():
    x=np.r_[np.linspace(0,1,20),2.];frame=pd.DataFrame({'x':x,'y':np.r_[-1e308+1.1e308*x[:-1],1.2e308]})
    saved=storage.save('Hash evaluation corner',frame)
    result=sql_analysis.run(saved['id'],AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact',hyperparameters={'seed':3,'test_size':.25}))
    held=[point for point in result['plot']['data'] if point['x']==1.2e308]
    assert len(held)==1 and held[0]['y']==pytest.approx(1.2e308,rel=1e-13)
    for component in result['diagnostics'].values():
        assert component['receipt']['valid_rows']==result['evaluation']['test_rows']
        assert component['receipt']['excluded_rows']==0
