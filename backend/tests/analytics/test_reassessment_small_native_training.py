"""Native OLS validates fullN once and retains its original p+2 hash-train rule."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage,models,execution
from app.main import app
from app.analysis import AnalysisConfig
from app.features.analytics.streamed_ols import fit_sql
from app import engine as e
from app.query_models import TableQuery
from fastapi import HTTPException


@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'small-native.sqlite')


@pytest.mark.parametrize('engine',['duckdb','polars'])
@pytest.mark.parametrize('seed,training',[(5512,4),(123427,3)])
def test_actual_native_preflight_and_small_training_match_baseline(monkeypatch,engine,seed,training):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    frame=pd.DataFrame({'x':np.arange(20,dtype=float),'y':2*np.arange(20,dtype=float)+1})
    identifier=storage.save('Eligible small native holdout',frame)['id']
    spec={'method':'regression','features':['x'],'target':'y','execution_mode':'exact','hyperparameters':{'seed':seed,'test_size':.4}}
    with TestClient(app) as client:
        checked=client.post(f'/api/datasets/{identifier}/analysis/validate',json=spec)
        assert checked.status_code==200 and checked.json()['valid'],checked.text
        assert checked.json()['ols_partition']['train_rows']==training
        result=client.post(f'/api/datasets/{identifier}/analysis',json=spec)
        assert result.status_code==200,result.text
        value=result.json()
        assert value['evaluation']['split']=='deterministic_hash_holdout'
        assert value['evaluation']['train_rows']==training and value['evaluation']['test_rows']==20-training
        assert value['ols']['training_rows']==training
        assert value['metrics'][0]['value']==pytest.approx(1.)
        assert value['metrics'][1]['value']<1e-12
        assert all(item['receipt']['valid_rows']==20-training for item in value['diagnostics'].values())
        if engine=='duckdb' and seed==5512:
            persisted=client.post(f'/api/datasets/{identifier}/analysis',json={**spec,'persist_model':True})
            assert persisted.status_code==200,persisted.text
            saved=persisted.json();artifact=models.get(saved['model_id'])['artifact']
            assert saved['evaluation']['train_rows']==4
            assert artifact['training']['used_rows']==20  # documented separate full-cohort refit
            predicted=models.predict(saved['model_id'],identifier)['id']
            rows=execution.query(predicted,TableQuery(limit=20))['rows']
            assert [row['analysis_prediction'] for row in rows]==pytest.approx(frame.y)


def test_below_p_plus_two_hash_train_falls_back_and_default_fit_stays_strict():
    from app.features.analytics.preflight import check
    from app import sql_analysis
    x=np.array([0.,1.]+[2.]*18);frame=pd.DataFrame({'x':x,'y':2*x+1})
    identifier=storage.save('Two hash training rows',frame)['id']
    spec=AnalysisConfig(method='regression',features=['x'],target='y',execution_mode='exact',hyperparameters={'seed':15,'test_size':.4})
    checked=check(identifier,spec)
    assert checked['valid'] and checked['ols_partition']['split']=='resubstitution'
    result=sql_analysis.run(identifier,spec)
    assert result['evaluation']['train_rows']==result['evaluation']['test_rows']==20
    assert result['evaluation']['split']=='resubstitution'
    with e.session() as connection:
        connection.register('short_full_source',frame.iloc[:4])
        with pytest.raises(HTTPException) as error:
            fit_sql(connection,'SELECT * FROM short_full_source',['x'],'y')
        assert error.value.status_code==422
