"""Median middles retain represented Float64 identity, not shortest decimal text."""
from decimal import Decimal,localcontext
import numpy as np
import sys
import pandas as pd
import pytest
from app import storage,polars_charts,sql_charts
from app.charts import ChartConfig


@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'median-basis.sqlite')


@pytest.mark.parametrize('values,status,expected',[
    ([0.,np.nextafter(0.,1.)],'underflow',None),
    ([-sys.float_info.min,np.nextafter(sys.float_info.min,np.inf)],'underflow',None),
    ([sys.float_info.min,-np.nextafter(sys.float_info.min,np.inf)],'underflow',None),
    ([-1.,1.],'finite',0.),
    ([-np.nextafter(0.,1.),0.],'underflow',None),
    ([-np.nextafter(0.,1.),np.nextafter(0.,1.)],'finite',0.),
    ([np.nextafter(0.,1.)]*3,'finite',np.nextafter(0.,1.)),
    ([np.nextafter(0.,1.),2*np.nextafter(0.,1.)],'finite',2*np.nextafter(0.,1.)),
    ([.1,.2],'finite',(.1+.2)/2),
    ([1.,3.],'finite',2.),
])
def test_both_native_entrypoints_preserve_exact_middle_basis(values,status,expected):
    identifier=storage.save('Median represented-value reference',pd.DataFrame({'g':['a']*len(values),'v':values}))['id']
    config=ChartConfig(kind='bar',x='g',y='v',aggregation='median')
    ordered=sorted(values)
    with localcontext() as context:
        context.prec=1600
        exact=(Decimal.from_float(ordered[(len(values)-1)//2])+Decimal.from_float(ordered[len(values)//2]))/2
    for prepare in [polars_charts.prepare,sql_charts.prepare]:
        result=prepare(identifier,config);receipt=result['aggregation']['groups'][0]
        assert result['data'][0]['value']==expected
        assert receipt['value_status']==status
        if status=='underflow':
            assert Decimal(receipt['value_text'])!=0
            assert float(Decimal(receipt['value_text'])/exact)==pytest.approx(1.)
            if prepare is polars_charts.prepare:
                assert result['engine']=='duckdb'
                assert 'subnormal_median_resolution' in result['execution_receipt']['risks']
        if values in [[1.,3.],[-1.,1.]] and prepare is polars_charts.prepare:assert result['engine']=='polars'


def test_native_integer_and_decimal_middle_values_keep_lossless_units():
    from app import engine as e
    from app.features.visualization.source import Source
    from app.features.visualization.numeric_aggregates import collect
    cases=[('BIGINT',['9007199254740993','9007199254740995'],Decimal('9007199254740994')),('DECIMAL(38,18)',['9007199254740993.000000000000000001','9007199254740993.000000000000000003'],Decimal('9007199254740993.000000000000000002'))]
    for dtype,values,expected in cases:
        query='SELECT * FROM (VALUES'+','.join(f"('a',CAST('{value}' AS {dtype}))" for value in values)+')t(g,v)'
        with e.session() as connection:
            source=Source(connection,query,e.schema(connection,query),ChartConfig(kind='bar',x='g',y='v',aggregation='median'))
            rows,_=collect(source,[('label',source.x())],[('value','v','median')],200,partial=True)
        assert rows[0]['_values']['value']['value']==expected
