"""Full-source aggregate weights, denominator safety and truthful engine fallback."""
from decimal import Decimal
import json
import duckdb
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.charts import ChartConfig
from app.main import app
from app.features.visualization.source import Source
from app.features.visualization.aggregates import run
from app.features.visualization.numeric_aggregates import collect

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):monkeypatch.setattr(storage,'DB_PATH',tmp_path/'aggregates.sqlite')


def source(connection,sql,config):
    columns={r[0]:r[1] for r in connection.execute('DESCRIBE SELECT * FROM ('+sql+')').fetchall()}
    return Source(connection,sql,columns,ChartConfig(**config))

@pytest.mark.parametrize('weights,expected',[([1e307,1e307],[50.,50.]),([3.4e307,1e307],[77.27272727272727,22.727272727272727])])
def test_finite_percentage_multiply_never_overflows(weights,expected):
    with duckdb.connect() as connection:
        sql=f"SELECT * FROM(values('x','a',{weights[0]}::DOUBLE),('x','b',{weights[1]}::DOUBLE))t(x,g,v)"
        result=run(source(connection,sql,{'kind':'percent_stacked','x':'x','group':'g','y':'v'}),{'note':'','source_rows':2})
    assert [row['value'] for row in result['data']]==pytest.approx(expected)
    assert sum(row['value'] for row in result['data'])==pytest.approx(100.)
    assert all(row['contributing_count']==1 for row in result['data'])
    json.dumps(result,allow_nan=False)


def test_overflowing_raw_weight_and_pareto_keep_valid_full_percentages():
    with duckdb.connect() as connection:
        sql="SELECT * FROM(values('x','a',1.7e308::DOUBLE),('x','a',1.7e308::DOUBLE),('x','b',1e308::DOUBLE))t(x,g,v)"
        result=run(source(connection,sql,{'kind':'percent_stacked','x':'x','group':'g','y':'v'}),{'note':'','source_rows':3})
        assert [row['value'] for row in result['data']]==pytest.approx([77.27272727272727,22.727272727272727])
        assert result['data'][0]['raw_value'] is None and result['data'][0]['raw_value_status']=='overflow'
        assert Decimal(result['data'][0]['raw_value_text'])>Decimal('3e308')
        assert result['aggregation']['contributing_rows']==3
        pareto=run(source(connection,sql,{'kind':'pareto','x':'g','y':'v'}),{'note':'','source_rows':3})
        assert [row['cumulative'] for row in pareto['data']]==pytest.approx([77.27272727272727,100.])
        assert pareto['data'][0]['value_status']=='overflow'
    json.dumps(result,allow_nan=False);json.dumps(pareto,allow_nan=False)

@pytest.mark.parametrize('aggregation',['sum','mean','median'])
def test_native_large_integer_precision_and_cancellation(aggregation):
    with duckdb.connect() as connection:
        sql="SELECT * FROM(values('a',9007199254740993::HUGEINT),('a',9007199254740995::HUGEINT))t(g,v)"
        s=source(connection,sql,{'kind':'bar','x':'g','y':'v','aggregation':aggregation})
        rows,receipt=collect(s,[('label',s.x())],[('value','v',aggregation)],200,partial=True)
        expected=Decimal(18014398509481988) if aggregation=='sum' else Decimal(9007199254740994)
        assert rows[0]['_values']['value']['value']==expected
        assert receipt['groups'][0]['contributing_count']==2
    with duckdb.connect() as connection:
        sql="SELECT * FROM(values('a',1e308::DOUBLE),('a',1::DOUBLE),('a',-1e308::DOUBLE))t(g,v)"
        s=source(connection,sql,{'kind':'bar','x':'g','y':'v'})
        rows,_=collect(s,[('label',s.x())],[('value','v','sum')],200,partial=True)
        assert rows[0]['_values']['value']['value']==1

@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_actual_legacy_overflow_capacity_and_ordinary_engine(monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    with TestClient(app) as client:
        normal=storage.save('Normal',pd.DataFrame({'g':['a','a','b'],'v':[1.,2.,3.]}))
        response=client.post(f'/api/datasets/{normal["id"]}/chart',json={'kind':'bar','x':'g','y':'v'})
        assert response.status_code==200,response.text
        assert response.json()['engine']==engine
        assert response.json()['data']==[{'label':'a','value':3.},{'label':'b','value':3.}]
        assert response.json()['aggregation']['contributing_rows']==3
        extreme=storage.save('Overflow',pd.DataFrame({'g':['a','a'],'v':[1.7e308,1.7e308]}))
        response=client.post(f'/api/datasets/{extreme["id"]}/chart',json={'kind':'bar','x':'g','y':'v'})
        assert response.status_code==200,response.text
        row=response.json()['data'][0]
        assert row['value'] is None and row['value_status']=='overflow'
        assert row['contributing_count']==2
        assert response.json()['engine']=='duckdb'
        integer=storage.save('Integer capacity',pd.DataFrame({'g':['a','a'],'v':[2**62,2**62]}))
        response=client.post(f'/api/datasets/{integer["id"]}/chart',json={'kind':'bar','x':'g','y':'v'})
        assert response.status_code==200,response.text
        assert Decimal(response.json()['aggregation']['groups'][0]['value_text'])==Decimal(2**63)
        if engine=='polars':assert 'fixed_width_sum_capacity' in response.json()['execution_receipt']['risks']

@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_category_omission_mass_and_unsafe_partial_composition(monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    frame=pd.DataFrame({'g':[f'g{i:03d}' for i in range(201)],'v':[1.]*200+[10000.]})
    saved=storage.save('Full denominator',frame)
    with TestClient(app) as client:
        result=client.post(f'/api/datasets/{saved["id"]}/chart',json={'kind':'bar','x':'g','y':'v'}).json()
        assert len(result['data'])==200 and result['truncated']
        assert result['aggregation']['full_groups']==201 and result['aggregation']['omitted_groups']==1
        assert result['aggregation']['full_value']==10200
        assert result['aggregation']['omitted_value']==10000
        for kind in ['pie','donut','funnel','treemap']:
            response=client.post(f'/api/datasets/{saved["id"]}/chart',json={'kind':kind,'x':'g','y':'v'})
            assert response.status_code==422 and 'Filter' in response.text,response.text
        mean=client.post(f'/api/datasets/{saved["id"]}/chart',json={'kind':'bar','x':'g','y':'v','aggregation':'mean'}).json()
        assert not mean['aggregation']['additive_mass']
        assert mean['aggregation']['omitted_value'] is None


def test_saved_metric_native_count_ratio_semantics_are_preserved():
    from app.features.metrics.expressions import bind
    with duckdb.connect() as connection:
        sql="SELECT * FROM(values('a','nan'::DOUBLE,1::DOUBLE),('a',1::DOUBLE,2::DOUBLE),('a',NULL::DOUBLE,'nan'::DOUBLE))t(g,v,w)"
        s=source(connection,sql,{'kind':'bar','x':'g','y':'v','aggregation':'count'})
        with bind({'measure':'v','denominator':'w','aggregation':'count','denominator_aggregation':'count','calculation':'ratio'}):
            rows,receipt=collect(s,[('label',s.x())],[('value','v','count')],200,partial=True)
        assert float(rows[0]['_values']['value']['value'])==pytest.approx(2/3)
        assert receipt['contributing_rows']==2
        assert not receipt['additive_mass']

@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_radar_keeps_twenty_prefix_with_full_omission_and_negative_gate(monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    frame=pd.DataFrame({'g':[f'g{i:02d}' for i in range(30)],'v':list(range(30))})
    saved=storage.save('Radar prefix',frame)
    with TestClient(app) as client:
        response=client.post(f'/api/datasets/{saved["id"]}/chart',json={'kind':'radar','x':'g','y':'v'})
        assert response.status_code==200,response.text
        value=response.json()
        assert len(value['data'])==20 and value['truncated']
        assert value['aggregation']['full_groups']==30 and value['aggregation']['omitted_groups']==10
        assert value['aggregation']['omitted_value']==sum(range(20,30))
        frame.loc[29,'v']=-1
        negative=storage.save('Omitted negative',frame)
        response=client.post(f'/api/datasets/{negative["id"]}/chart',json={'kind':'radar','x':'g','y':'v'})
        assert response.status_code==422

@pytest.mark.parametrize('aggregation',['sum','mean','min','max','median'])
def test_native_order_statistic_unit_not_erased_by_polars(aggregation):
    from app import sql_charts,polars_charts
    frame=pd.DataFrame({'g':['a'],'v':[9007199254740993]});saved=storage.save('Native exact unit',frame)
    config=ChartConfig(kind='bar',x='g',y='v',aggregation=aggregation)
    for entrypoint in [sql_charts.prepare,polars_charts.prepare]:
        result=entrypoint(saved['id'],config)
        assert Decimal(result['aggregation']['groups'][0]['value_text'])==Decimal(9007199254740993)
        assert result['engine']=='duckdb'
    if aggregation=='min':
        ordinary=storage.save('Ordinary min',pd.DataFrame({'g':['a'],'v':[3]}))
        assert polars_charts.prepare(ordinary['id'],config)['engine']=='polars'

@pytest.mark.parametrize('aggregation',['min','max','median'])
def test_float32_order_statistic_keeps_same_float64_measurement_basis(aggregation):
    import numpy as np
    from app import sql_charts,polars_charts
    saved=storage.save('Native float32',pd.DataFrame({'g':['a'],'v':np.array([.1],dtype=np.float32)}))
    config=ChartConfig(kind='bar',x='g',y='v',aggregation=aggregation)
    left,right=sql_charts.prepare(saved['id'],config),polars_charts.prepare(saved['id'],config)
    assert left['data'][0]['value']==right['data'][0]['value']==float(np.float32(.1))

@pytest.mark.parametrize('engine',['duckdb','polars'])
@pytest.mark.parametrize('residue',[-1.,1.])
def test_radar_full_group_sign_uses_exact_cancellation_not_raw_contributors(monkeypatch,engine,residue):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    frame=pd.DataFrame({'g':[f'g{i:02d}' for i in range(20)]+['zz']*3,'v':[1.]*20+[1e308,residue,-1e308]})
    saved=storage.save('Exact omitted radar sign',frame)
    with TestClient(app) as client:
        response=client.post(f'/api/datasets/{saved["id"]}/chart',json={'kind':'radar','x':'g','y':'v'})
    if residue<0:assert response.status_code==422,response.text
    else:
        assert response.status_code==200,response.text
        receipt=response.json()['aggregation']
        assert receipt['full_groups']==21 and receipt['omitted_groups']==1
        assert Decimal(receipt['omitted_value_text'])==1
