"""Finite full-range histogram bins share exact represented boundaries and filters."""
import math
import sys
import pytest

from app.features.visualization.finite_edges import finite_edges


@pytest.mark.parametrize('values',[
 [-sys.float_info.max,sys.float_info.max],[-1.6e308,0.,1.6e308],
 [1e16,math.nextafter(1e16,math.inf)], [0.,math.ulp(0.),2*math.ulp(0.)],
 [sys.float_info.max]*3, [0.,1.,2.,3.]])
def test_edges_remain_finite_and_monotone_without_fake_constant_spread(values):
    edges=finite_edges(min(values),max(values),20)
    assert len(edges)<=21 and all(math.isfinite(v) for v in edges)
    assert edges[0]==min(values) and edges[-1]==max(values)
    assert edges==sorted(set(edges)) if min(values)!=max(values) else edges==[values[0],values[0]]


@pytest.mark.parametrize('values',[
 [-sys.float_info.max,sys.float_info.max],[-1.6e308,0.,1.6e308],
 [1e16,math.nextafter(1e16,math.inf),math.nextafter(1e16,math.inf)],
 [0.,math.ulp(0.),2*math.ulp(0.)], [sys.float_info.max]*3, [0.,1.,2.,3.]])
def test_histogram_both_entrypoints_actual_api_mass_json_and_every_bin_replay(tmp_path,monkeypatch,values):
    import io,json
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts,execution
    from app.charts import ChartConfig
    from app.query_models import CrossFilter,TableQuery
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'hist.sqlite3')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    stream=io.BytesIO();pl.DataFrame({'v':values+[None,float('inf'),float('nan')]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('hist.parquet',stream.getvalue())});assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id'];config=ChartConfig(kind='histogram',y='v',bins=20)
        results=[prepare(identifier,config) for prepare in [sql_charts.prepare,polars_charts.prepare]]
        assert results[0]['data']==results[1]['data'] and results[0]['selections']==results[1]['selections']
        for result in results:
            json.dumps(result,allow_nan=False)
            assert sum(row['value'] for row in result['data'])==len(values)
            assert result['histogram']['valid_rows']==len(values) and result['histogram']['excluded_rows']==3
            edges=result['histogram']['edges']
            for i,(row,choice) in enumerate(zip(result['data'],result['selections'])):
                expected=sum(value>=edges[i] and (value<edges[i+1] or i==len(edges)-2 and value<=edges[i+1]) for value in values)
                assert row['value']==expected
                table=execution.query(identifier,TableQuery(filters=[CrossFilter(**c) for c in choice['conditions']]))
                assert table['total_rows']==expected
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump());assert response.status_code==200,response.text

def test_ordinary_grid_is_bitwise_legacy_and_fallback_matches_decimal_reference():
    import numpy as np
    from decimal import Decimal,localcontext
    assert finite_edges(-3.,7.,20)==np.linspace(-3.,7.,21).tolist()
    low,high=-sys.float_info.max,sys.float_info.max
    with localcontext() as ctx:
        ctx.prec=1600
        expected=sorted(set([low]+[float((Decimal.from_float(low)*(20-i)+Decimal.from_float(high)*i)/20) for i in range(1,20)]+[high]))
    assert finite_edges(low,high,20)==expected
