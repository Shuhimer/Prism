"""No-fit preflight must use the native OLS training hash, not only global N."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage,engine as e
from app.main import app
from app.analysis import AnalysisConfig
from app.features.analytics import streamed_ols
from app.features.analytics.preflight import check


@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'ols-preflight.sqlite')


def sparse():
    frame=pd.DataFrame({'x':np.arange(20,dtype=float),'y':np.zeros(20)})
    frame.loc[2,'y']=1.
    return frame


@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_actual_ols_preflight_rejects_constant_hash_training_and_seed_recovers(monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    saved=storage.save('Sparse native training target',sparse())
    spec={'method':'regression','features':['x'],'target':'y','execution_mode':'exact','hyperparameters':{'seed':42,'test_size':.25}}
    with TestClient(app) as client:
        # Validation must not call the OLS solver or source dataframe loader.
        with monkeypatch.context() as local:
            local.setattr(streamed_ols,'fit_sql',lambda *a,**k:pytest.fail('Preflight must not fit'))
            local.setattr(storage,'load',lambda *a,**k:pytest.fail('No full source dataframe'))
            checked=client.post(f'/api/datasets/{saved["id"]}/analysis/validate',json=spec)
        assert checked.status_code==200,checked.text
        body=checked.json()
        assert not body['valid']
        assert body['ols_partition']=={'split':'deterministic_hash_holdout','complete_rows':20,'train_rows':13,'test_rows':7,'training_target_varies':False}
        assert any('training target is constant' in message for message in body['errors'])
        outcome=client.post(f'/api/datasets/{saved["id"]}/analysis',json=spec)
        assert outcome.status_code==422,outcome.text
        with e.session() as connection:
            connection.register('sparse_input',sparse())
            for seed in range(50):
                partition=streamed_ols.hash_partition(connection,'SELECT * FROM sparse_input',['x'],'y',AnalysisConfig(**{**spec,'hyperparameters':{'seed':seed}}).hyperparameters)
                if partition['holdout'] and partition['training_target_varies']:break
        spec['hyperparameters']['seed']=seed
        checked=client.post(f'/api/datasets/{saved["id"]}/analysis/validate',json=spec).json()
        assert checked['valid'],checked
        outcome=client.post(f'/api/datasets/{saved["id"]}/analysis',json=spec)
        assert outcome.status_code==200,outcome.text
        result=outcome.json()
        assert result['evaluation']['train_rows']==checked['ols_partition']['train_rows']
        assert result['evaluation']['test_rows']==checked['ols_partition']['test_rows']


def test_small_resubstitution_and_explicit_sample_keep_their_own_split_policy():
    saved=storage.save('Smaller sparse full target',sparse().iloc[:19])
    spec=AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact')
    checked=check(saved['id'],spec)
    assert checked['valid'] and checked['ols_partition']['split']=='resubstitution'
    assert checked['ols_partition']['train_rows']==19
    full=storage.save('Bounded random sample',sparse())
    sampled=spec.model_copy(update={'execution_mode':'sample','sample_size':20})
    checked=check(full['id'],sampled)
    assert checked['valid'],checked
    assert 'ols_partition' not in checked  # frame path does not use the native hash
