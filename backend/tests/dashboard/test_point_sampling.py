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


def test_dense_sampling_uses_filtered_population_and_sparse_falls_back(tmp_path,monkeypatch):
    from app import execution
    from app.charts import ChartConfig
    from app.features.visualization import point_sampling
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    monkeypatch.setenv('PRISM_POINT_CACHE_BYTES','0')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'sampling.sqlite3')
    data=storage.save('dense',pl.DataFrame({'x':range(10000),'y':range(10000)}).to_pandas())
    original=point_sampling.indices;calls=[]
    def sample(population,size):
        calls.append((population,size));return original(population,size)
    monkeypatch.setattr(point_sampling,'indices',sample)
    spec=ChartConfig(kind='scatter',x='x',y='y',max_points=100,cross_filters=[{'column':'x','operator':'range','lower':8000}])
    first=execution.chart(data['id'],spec);second=execution.chart(data['id'],spec)
    assert calls==[(2000,100)]*2
    assert first['data']==second['data'] and len(first['data'])==100
    assert first['source_rows']==2000 and all(r['x']>=8000 for r in first['data'])
    assert len({r['x'] for r in first['data']})==100
    sparse=storage.save('sparse',pl.DataFrame({'x':range(10000),'y':[None]*5000+list(range(5000))}).to_pandas())
    result=execution.chart(sparse['id'],ChartConfig(kind='scatter',x='x',y='y',max_points=100))
    assert len(calls)==2 and len(result['data'])==100 and all(r['x']>=5000 for r in result['data'])


@pytest.mark.parametrize('population,size',[(0,0),(1,1),(100,100),(100000000,5000)])
def test_sampling_index_budget(population,size):
    from app.features.visualization.point_sampling import indices
    selected=indices(population,size)
    assert selected==indices(population,size)
    assert len(set(selected))==size and all(0<=index<population for index in selected)


def test_full_sql_overflow_skips_python_point_materialization(monkeypatch):
    import duckdb
    from fastapi import HTTPException
    from app import engine
    from app.charts import ChartConfig
    from app.features.visualization.point_budget import sql_points

    config=ChartConfig(kind='scatter',x='x',y='y',point_mode='full')
    with duckdb.connect() as con:
        query='SELECT i AS x, i AS y FROM range(1000000) t(i)'
        sparse,truncated=sql_points(con,query+' WHERE i < 3',config,1000000,3)
        assert [p['x'] for p in sparse]==[0,1,2] and not truncated
        with pytest.raises(HTTPException) as stale:
            sql_points(con,query,config,0,3)
        assert stale.value.status_code==422
        monkeypatch.setattr(engine,'rows',lambda *args:pytest.fail('Materialized points before rejecting overflow'))
        with pytest.raises(HTTPException) as error:
            sql_points(con,query,config,1000000,200000)
        assert error.value.status_code==422
