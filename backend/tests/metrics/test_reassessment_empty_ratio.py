"""Saved KPI SUM-empty must remain NULL rather than ordinary-chart SUM zero."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app


@pytest.mark.parametrize('engine',['duckdb','polars'])
@pytest.mark.parametrize('aggregation',['sum','count'])
def test_actual_saved_ratio_empty_invalid_and_real_zero_numerators(tmp_path,monkeypatch,engine,aggregation):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'empty-ratio.sqlite')
    groups=['all_null','all_invalid','real_zero','denominator_null','denominator_zero']
    frame=pd.DataFrame({'g':groups,'n':[None,np.inf,0.,1.,1.],'d':[2.,2.,2.,None,0.]})
    dataset=storage.save('Empty numerator ratio',frame)['id']
    with TestClient(app) as client:
        metric=client.post('/api/metrics',json={'data_policy':'snapshot','name':'Nullable ratio','dataset_id':dataset,'measure':'n','aggregation':aggregation,'calculation':'ratio','denominator':'d','denominator_aggregation':'sum'})
        assert metric.status_code==200,metric.text
        config={'kind':'bar','x':'g','y':'n','metric':{'id':metric.json()['id'],'version':1}}
        response=client.post(f'/api/datasets/{dataset}/chart',json=config)
        assert response.status_code==200,response.text
        values={row['label']:row['value'] for row in response.json()['data']}
        if aggregation=='sum':assert values['all_null'] is None
        else:assert values['all_null']==0
        if aggregation=='sum':assert values['all_invalid'] is None
        else:assert values['all_invalid']==.5  # native COUNT includes non-NULL Inf
        assert values['real_zero']==(0 if aggregation=='sum' else .5)
        assert values['denominator_null'] is None and values['denominator_zero'] is None
        ordinary=client.post(f'/api/datasets/{dataset}/chart',json={'kind':'bar','x':'g','y':'n','aggregation':'sum'})
        assert ordinary.status_code==200,ordinary.text
        ordinary_values={row['label']:row['value'] for row in ordinary.json()['data']}
        assert ordinary_values['all_null']==ordinary_values['all_invalid']==0
