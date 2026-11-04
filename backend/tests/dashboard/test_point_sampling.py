import io
import polars as pl
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import storage

@pytest.mark.parametrize('engine',['polars','duckdb'])
@pytest.mark.parametrize('extended',[False,True])
def test_point_scope_and_oversized_sample(tmp_path,monkeypatch,engine,extended):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'points.sqlite3')
    frame=pl.DataFrame({'x':list(range(6001))+[None],'y':list(range(6001))+[1]})
    buf=io.BytesIO();frame.write_parquet(buf)
    with TestClient(app) as client:
        response=client.post('/api/datasets',files={'file':('points.parquet',buf.getvalue())});assert response.status_code==200,response.text
        path=f"/api/datasets/{response.json()['id']}/chart"
        config={'kind':'scatter','x':'x','y':'y','x_type':'value' if extended else 'auto'}
        sampled=client.post(path,json={**config,'max_points':10}).json()
        assert len(sampled['data'])==10 and sampled['truncated']
        for extra in [{'max_points':1000000},{'point_mode':'full'}]:
            result=client.post(path,json={**config,**extra});assert result.status_code==200,result.text
            assert len(result.json()['data'])==6001 and not result.json()['truncated']
        result=client.post(path,json={**config,'point_mode':'full','cross_filters':[{'column':'x','operator':'range','lower':0,'upper':3}]})
        assert result.status_code==200 and len(result.json()['data'])==4
        monkeypatch.setenv('PRISM_CHART_MAX_FULL_POINTS','100')
        failed=client.post(path,json={**config,'point_mode':'full'})
        assert failed.status_code==422 and 'density' in failed.text
