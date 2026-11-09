"""Finite native zero is not proof that the exact represented mean is zero."""
from decimal import Decimal,localcontext
import numpy as np
import pandas as pd
import pytest
from app import storage,sql_charts,polars_charts
from app.charts import ChartConfig


@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'subnormal-mean.sqlite')


@pytest.mark.parametrize('values,status,expected',[
    ([0.,np.nextafter(0.,1.)],'underflow',None),
    ([np.nextafter(0.,1.)]*5,'finite',np.nextafter(0.,1.)),
    ([-np.nextafter(0.,1.),np.nextafter(0.,1.)],'finite',0.),
    ([1.,3.],'finite',2.),
])
def test_both_entrypoints_preserve_subnormal_mean_status(values,status,expected):
    saved=storage.save('Subnormal mean review',pd.DataFrame({'g':['a']*len(values),'v':values}))
    config=ChartConfig(kind='bar',x='g',y='v',aggregation='mean')
    with localcontext() as context:
        context.prec=1600
        exact=sum(map(Decimal.from_float,values),Decimal(0))/len(values)
    for prepare in [sql_charts.prepare,polars_charts.prepare]:
        result=prepare(saved['id'],config)
        receipt=result['aggregation']['groups'][0]
        assert result['data'][0]['value']==expected
        assert receipt['value_status']==status
        if status=='underflow':
            assert Decimal(receipt['value_text'])>0
            assert float(Decimal(receipt['value_text'])/exact)==pytest.approx(1.)
        if prepare is polars_charts.prepare:
            if status=='underflow':
                assert result['engine']=='duckdb'
                assert 'subnormal_mean_resolution' in result['execution_receipt']['risks']
            if values==[1.,3.]:assert result['engine']=='polars'


@pytest.mark.parametrize('values,expected',[
    ([0.,np.nextafter(0.,1.)],np.nextafter(0.,1.)),
    ([-np.nextafter(0.,1.),np.nextafter(0.,1.)],0.),
])
def test_no_new_sum_rule_needed_for_representable_smallest_quantum(values,expected):
    saved=storage.save('Subnormal sum control',pd.DataFrame({'g':['a']*len(values),'v':values}))
    config=ChartConfig(kind='bar',x='g',y='v',aggregation='sum')
    for prepare in [sql_charts.prepare,polars_charts.prepare]:
        result=prepare(saved['id'],config)
        assert result['data'][0]['value']==expected
        assert result['aggregation']['groups'][0]['value_status']=='finite'
    assert polars_charts.prepare(saved['id'],config)['engine']=='polars'
