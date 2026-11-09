"""Unit equivariance, native groups, required box moments and full-tail receipts."""
from decimal import Decimal
import json
import math
import duckdb
import numpy as np
import pytest
from app.charts import ChartConfig
from app.features.visualization.source import Source
from app.features.visualization.distributions import run


def compute(con,sql,kind='kde',group='',bandwidth=None,x=''):
    columns={r[0]:r[1] for r in con.execute(f'DESCRIBE SELECT * FROM ({sql})').fetchall()}
    c=ChartConfig(kind=kind,y='v',x=x,group=group,**({'bandwidth':bandwidth} if bandwidth is not None else {}))
    source=Source(con,sql,columns,c)
    n=con.execute(f'SELECT count(*) FROM ({sql})').fetchone()[0]
    return run(source,{'kind':kind,'source_rows':n,'total_rows':n,'note':''})


@pytest.mark.parametrize('kind',['kde','violin'])
def test_automatic_bandwidth_equivariance_and_density_units(kind):
    with duckdb.connect() as con:
        con.execute('CREATE TABLE t AS SELECT -2.+4.*i/99 AS v FROM range(100) t(i)')
        original=compute(con,'SELECT v FROM t',kind)
        scaled=compute(con,'SELECT v*1e-20 AS v FROM t',kind)
        a=original['distribution_summary']['groups'][0]
        b=scaled['distribution_summary']['groups'][0]
        assert float(Decimal(b['bandwidth_text'])/Decimal(a['bandwidth_text']))==pytest.approx(1e-20,rel=1e-12)
        if kind=='kde':
            for old,new in zip(original['data'],scaled['data']):
                assert float(Decimal(new['density_text'])*Decimal('1e-20'))==pytest.approx(float(Decimal(old['density_text'])),rel=1e-11,abs=1e-14)
                assert float(Decimal(new['measurement_text'])/Decimal('1e-20'))==pytest.approx(float(Decimal(old['measurement_text'])),abs=1e-12)
        json.dumps(scaled,allow_nan=False)


def test_large_offset_and_explicit_bandwidth_keep_same_kernel():
    with duckdb.connect() as con:
        original=compute(con,'SELECT (i-2)*2. AS v FROM range(5) t(i)',bandwidth=.8)
        shifted=compute(con,'SELECT 1e16+(i-2)*2. AS v FROM range(5) t(i)',bandwidth=.8)
        assert original['distribution_summary']['groups'][0]['bandwidth_text']==shifted['distribution_summary']['groups'][0]['bandwidth_text']
        assert [float(Decimal(r['density_text'])) for r in original['data']]==pytest.approx([float(Decimal(r['density_text'])) for r in shifted['data']],rel=1e-12)


def test_kde_null_and_literal_group_identity_does_not_merge_curves():
    with duckdb.connect() as con:
        r=compute(con,"SELECT * FROM (VALUES(0.,NULL::VARCHAR),(1.,NULL),(2.,NULL),(100.,'None'),(101.,'None'),(102.,'None')) t(v,g)",group='g')
        assert len({row['group_key'] for row in r['data']})==2
        assert len({row['group'] for row in r['data']})==2
        assert {tuple(c['conditions'][0]['values']) for c in r['selections']}=={(None,),('None',)}


def test_box_no_unnecessary_sd_and_constant_tiny_huge_cases():
    with duckdb.connect() as con:
        for sql in ['SELECT v FROM (VALUES(-1e308::DOUBLE),(1e308::DOUBLE)) t(v)',
                    'SELECT 7. AS v FROM range(10)',
                    'SELECT v FROM (VALUES(1e-320::DOUBLE),(2e-320::DOUBLE),(3e-320::DOUBLE)) t(v)']:
            r=compute(con,sql,'box')
            assert all(math.isfinite(value) for row in r['data'] for value in row['values'])
            assert r['distribution_summary']['quantile_method']=='type7_exact'
            assert r['data'][0]['outlier_count']==0
            json.dumps(r,allow_nan=False)


def test_box_all_outliers_counted_and_both_tails_preserved():
    with duckdb.connect() as con:
        sql='SELECT 0. v FROM range(1000) UNION ALL SELECT -10. FROM range(100) UNION ALL SELECT 10. FROM range(100)'
        r=compute(con,sql,'box');row=r['data'][0]
        assert row['count']==1200 and row['outlier_count']==200
        assert row['lower_outlier_count']==row['upper_outlier_count']==100
        assert len(row['outliers'])==row['displayed_outlier_count']==50
        assert row['omitted_outlier_count']==150
        assert min(row['outliers'])<0<max(row['outliers'])
        assert row['displayed_lower_outliers']+row['displayed_upper_outliers']==50


@pytest.mark.parametrize('n',[50,51])
def test_box_outlier_display_boundary(n):
    with duckdb.connect() as con:
        r=compute(con,f'SELECT 0. v FROM range(1000) UNION ALL SELECT 10.+i FROM range({n}) t(i)','box')
        row=r['data'][0]
        assert row['outlier_count']==n and row['displayed_outlier_count']==min(50,n)
        assert row['omitted_outlier_count']==max(0,n-50)
        assert Decimal(row['outlier_texts'][0])==10 and Decimal(row['outlier_texts'][-1])==9+n


def test_source_valid_exclusions_and_approximation_threshold():
    with duckdb.connect() as con:
        r=compute(con,"SELECT v FROM (VALUES(1.),(2.),(3.),(NULL),('Infinity'::DOUBLE)) t(v)",'box')
        assert r['distribution_summary']['source_rows']==5
        assert r['distribution_summary']['valid_rows']==3 and r['distribution_summary']['excluded_rows']==2
        large=compute(con,'SELECT (i%17)::DOUBLE v FROM range(100001) t(i)','box')
        assert large['distribution_summary']['quantile_method']=='tdigest_approximate'


def test_positive_manual_tiny_bandwidth_constant_group_and_density_integral():
    with duckdb.connect() as con:
        r=compute(con,'SELECT 0. AS v FROM range(10)',bandwidth=1e-320)
        group=r['distribution_summary']['groups'][0]
        assert group['bandwidth_mode']=='supplied'
        assert float(Decimal(group['bandwidth_text']))==1e-320
        assert all(math.isfinite(row['value']) for row in r['data'])
        ordinary=compute(con,'SELECT i/100. AS v FROM range(101) t(i)')
        area=np.trapezoid([float(Decimal(row['density_text'])) for row in ordinary['data']],
                          [float(Decimal(row['measurement_text'])) for row in ordinary['data']])
        assert area==pytest.approx(1,abs=.005)

def test_actual_api_box_routes_share_affine_tails_and_group_scope(tmp_path,monkeypatch):
    import io
    import polars as pl
    from fastapi.testclient import TestClient
    from app import storage,sql_charts,polars_charts
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'distributions.sqlite3')
    stream=io.BytesIO()
    pl.DataFrame({'v':[0.]*1000+[-1e308]*60+[1e308]*60+[None],
                  'g':['a']*1121}).write_parquet(stream)
    with TestClient(app) as client:
        uploaded=client.post('/api/datasets',files={'file':('distribution.parquet',stream.getvalue())})
        assert uploaded.status_code==200,uploaded.text
        identifier=uploaded.json()['id'];config=ChartConfig(kind='box',y='v',group='g')
        sql=sql_charts.prepare(identifier,config);frame=polars_charts.prepare(identifier,config)
        assert {k:v for k,v in sql.items() if k!='execution_receipt'}=={k:v for k,v in frame.items() if k!='execution_receipt'}
        assert sql['extended'] is True
        assert sql['data'][0]['outlier_count']==120 and sql['data'][0]['omitted_outlier_count']==70
        assert sql['distribution_summary']['valid_rows']==1120
        assert sql['selections'][0]['conditions']==[{'column':'g','operator':'in','values':['a']}]
        response=client.post(f'/api/datasets/{identifier}/chart',json=config.model_dump())
        assert response.status_code==200,response.text
        filtered=client.post(f'/api/datasets/{identifier}/chart',json={**config.model_dump(),'cross_filters':sql['selections'][0]['conditions']})
        assert filtered.status_code==200 and filtered.json()['source_rows']==1121
