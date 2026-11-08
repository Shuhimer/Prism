"""Biased linear ACF references and native regular-series integration."""
from decimal import Decimal,localcontext
from datetime import date,datetime,timedelta,timezone
import json

import duckdb
import numpy as np
import pytest
from fastapi import HTTPException

from app.charts import ChartConfig
from app.features.visualization.source import Source
from app.features.visualization.acf import coefficients,run


def decimal_reference(values,lags):
    with localcontext() as context:
        context.prec=1400
        values=[Decimal.from_float(float(v)) for v in values]
        mean=sum(values)/len(values)
        centered=[value-mean for value in values]
        denominator=sum(value*value for value in centered)
        return np.array([float(sum(centered[i]*centered[i-k] for i in range(k,len(values)))/denominator) for k in range(lags+1)])


@pytest.mark.parametrize('values',[
    [1.,0.,0.,0.],
    [1.,2.,4.,8.,16.],
    [-1.7e308,1.7e308,-1.7e308,1.7e308],
    [1e150,1e150+1e140,1e150+2e140,1e150+4e140],
    [0.,5e-324,1e-323,5e-324],
])
def test_all_lags_match_independent_decimal_reference(values):
    result=coefficients(values,len(values)-1)
    np.testing.assert_allclose(result,decimal_reference(values,len(values)-1),rtol=1e-12,atol=1e-12)
    assert result[0]==1


def test_linear_padding_biased_normalization_and_scale_invariance():
    values=np.array([1.,0.,0.,0.])
    np.testing.assert_allclose(coefficients(values,3),[1,-1/12,-1/6,-1/4],atol=1e-12)
    rng=np.random.default_rng(42)
    y=rng.normal(size=127)
    first=coefficients(y,80)
    np.testing.assert_allclose(first,coefficients(-7*y+3,80),atol=1e-12)
    np.testing.assert_allclose(first,coefficients(y*1e150+2e150,80),atol=1e-12)
    centered=y-y.mean()
    direct=np.array([np.dot(centered[k:],centered[:len(y)-k])/np.dot(centered,centered) for k in range(81)])
    np.testing.assert_allclose(first,direct,atol=1e-12)


@pytest.mark.parametrize('values',[[1.,1.],[1.7e308]*4,[0.,0.]])
def test_constant_series_unavailable_without_fake_lag_zero(values):
    with pytest.raises(HTTPException,match='constant|variance'):
        coefficients(values,1)


def compute(con,sql,*,scope='auto',window=100000,grid='auto',lags=40,zone='UTC'):
    columns={row[0]:row[1] for row in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    config=ChartConfig.model_construct(kind='acf',x='t',y='v',time_zone=zone).model_copy(update={
        'series_scope':scope,'series_window_rows':window,'series_grid':grid,'acf_lags':lags})
    source=Source(con,sql,columns,config)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':'acf','source_rows':n,'total_rows':n,'engine':'duckdb','note':''})


def test_native_order_lag_clamp_and_source_window_counts():
    with duckdb.connect() as con:
        sql='SELECT (9007199254740992+i)::HUGEINT t,(i%7)::DOUBLE v FROM range(12) q(i)'
        result=compute(con,sql,window=8,lags=1000)
        meta=result['acf']
        assert meta['source_rows']==12 and meta['selected_rows']==8
        assert meta['effective_lags']==7 and meta['requested_lags']==1000
        assert meta['cohort']['older_rows']==4 and meta['cohort']['scope_applied']=='latest'
        assert meta['cohort']['window_start']=='9007199254740996'
        assert result['selections']==[]
        assert result['note'].startswith('Selected contiguous ordered cohort;')
        assert meta['selection_scope']=='none' and meta['derived_brush'] is False
        assert meta['reference_band']['upper']==pytest.approx(1.96/np.sqrt(8))
        np.testing.assert_allclose([row['value'] for row in result['data']],decimal_reference([4,5,6,0,1,2,3,4],7),atol=1e-12)
        json.dumps(result,allow_nan=False)
        with pytest.raises(HTTPException,match='Full|full'):
            compute(con,sql,scope='full',window=8)


def test_selected_missing_no_compression_and_older_measurement_recovery():
    with duckdb.connect() as con:
        sql='SELECT i t,CASE WHEN i=0 THEN NULL ELSE (i%3)::DOUBLE END v FROM range(8) q(i)'
        latest=compute(con,sql,scope='latest',window=4)
        assert latest['acf']['selected_rows']==4
        assert latest['acf']['cohort']['measurement_validation_scope']=='selected_window'
        with pytest.raises(HTTPException,match='missing|nonfinite'):
            compute(con,sql,scope='full')
        with pytest.raises(HTTPException,match='irregular|gap'):
            compute(con,'SELECT i t,(i%3)::DOUBLE v FROM range(8) q(i) WHERE i!=4')
        with pytest.raises(HTTPException,match='unique|duplicate'):
            compute(con,'SELECT i//2 t,(i%3)::DOUBLE v FROM range(8) q(i)')


def test_monthly_calendar_and_ns_native_order():
    with duckdb.connect() as con:
        monthly="SELECT DATE '2024-01-01'+i*INTERVAL '1 month' t,(i%4)::DOUBLE v FROM range(8) q(i)"
        result=compute(con,monthly)
        assert result['acf']['cohort']['grid_applied']=='calendar'
        assert result['acf']['cohort']['cadence']=='month'
        with pytest.raises(HTTPException,match='irregular|gap'):
            compute(con,monthly,grid='elapsed')
        nanos="SELECT make_timestamp_ns(1735689600000000000+i) t,(i%3)::DOUBLE v FROM range(8) q(i)"
        ns=compute(con,nanos,grid='elapsed')
        assert ns['acf']['cohort']['cadence']=='1 nanoseconds'
        assert ns['acf']['selected_rows']==8


def test_hundred_thousand_rows_and_bounded_lags():
    with duckdb.connect() as con:
        result=compute(con,'SELECT i t,sin(i::DOUBLE/7) v FROM range(100000) q(i)',lags=1000)
        assert result['acf']['selected_rows']==100000
        assert len(result['data'])==1001
        assert result['acf']['cohort']['scope_applied']=='full'


def test_actual_http_calendar_dst_entrypoints_and_no_grants(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    from app.cluster.shared_boards import selectable_columns
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'acf.sqlite3')
    stream=io.BytesIO()
    # Equal New York local noon across the DST change; elapsed hours are unequal.
    times=[datetime(2025,3,7,17,tzinfo=timezone.utc),datetime(2025,3,8,17,tzinfo=timezone.utc),datetime(2025,3,9,16,tzinfo=timezone.utc),datetime(2025,3,10,16,tzinfo=timezone.utc)]
    pl.DataFrame({'t':times,'v':[1.,3.,2.,5.]}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('acf.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id']
        config=ChartConfig(kind='acf',x='t',y='v',time_zone='America/New_York',series_grid='auto',acf_lags=40)
        result=sql_charts.prepare(identifier,config)
        assert result==polars_charts.prepare(identifier,config)
        assert result['acf']['cohort']['cadence']=='day'
        assert result['selections']==[]
        assert selectable_columns([{'id':'acf','datasetId':identifier,'config':config.model_dump()}],identifier,
                                  {'t':'TIMESTAMP WITH TIME ZONE','v':'DOUBLE'})=={}
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        assert response.json()['data'][0]['lag']==0 and response.json()['data'][0]['value']==1
        assert response.json()['selections']==[]
