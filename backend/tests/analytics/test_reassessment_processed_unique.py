import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage,analysis
from app.main import app
from app.analysis import AnalysisConfig
from app.features.analytics.sql_preprocessing import fit_sql,count_unique
from app import engine as e


@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_actual_preflight_and_execution_reject_processed_collapsed_vectors(tmp_path,monkeypatch,engine):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'processed.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    frame=pd.DataFrame({'x':[-1e308,1e-300,2e-300,3e-300,1e308]})
    saved=storage.save('Five native three processed',frame)
    config={'method':'kmeans','features':['x'],'execution_mode':'exact','k':4}
    with TestClient(app) as client:
        checked=client.post(f'/api/datasets/{saved["id"]}/analysis/validate',json=config)
        assert checked.status_code==200,checked.text
        body=checked.json()
        assert not body['valid'] and body['processed_unique']==3
        assert any('preprocessing' in error for error in body['errors'])
        response=client.post(f'/api/datasets/{saved["id"]}/analysis',json=config)
        assert response.status_code==422,response.text
        config['k']=3
        checked=client.post(f'/api/datasets/{saved["id"]}/analysis/validate',json=config)
        assert checked.json()['valid'],checked.text
        response=client.post(f'/api/datasets/{saved["id"]}/analysis',json=config)
        assert response.status_code==200,response.text
    with e.session() as connection:
        connection.register('raw',frame)
        fitted=fit_sql(connection,'SELECT * FROM raw',['x'])
        assert count_unique(connection,'SELECT * FROM raw',['x'],fitted=fitted)==3
        assert fitted['rows']==5
