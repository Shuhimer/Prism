from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.features.analytics.regular_series import load_sql,load_frame


def test_native_huge_and_decimal_order_exact_and_bounded():
    con=duckdb.connect()
    source="SELECT (340282366920938463463374607431768211450::UHUGEINT+i::UHUGEINT) t,i::DOUBLE y FROM range(5) r(i)"
    data=load_sql(con,source,{'t':'UHUGEINT','y':'DOUBLE'},order='t',measure='y',window_rows=3)
    assert data.native_order==list(range(340282366920938463463374607431768211452,340282366920938463463374607431768211455))
    assert data.receipt['older_rows']==2 and data.receipt['cadence']=='1'
    frame=pd.DataFrame({'t':[Decimal('1.00000000000000000001')+Decimal(i)/Decimal(10)**20 for i in range(3)],'y':[1.,2.,3.]})
    assert load_frame(frame,order='t',measure='y').receipt['grid_applied']=='elapsed'


def test_window_validation_does_not_drop_rows_and_global_order_guard():
    frame=pd.DataFrame({'t':range(5),'y':[np.nan,np.nan,1.,2.,3.]})
    latest=load_frame(frame,order='t',measure='y',window_rows=3)
    assert latest.values.tolist()==[1.,2.,3.] and latest.receipt['source_rows']==5
    with pytest.raises(HTTPException):
        load_frame(frame,order='t',measure='y',scope='full',window_rows=3)
    frame.loc[0,'t']=1
    with pytest.raises(HTTPException):load_frame(frame,order='t',measure='y',window_rows=3)
    with pytest.raises(HTTPException):load_frame(pd.DataFrame({'t':[1,2,4],'y':[1.,2.,3.]}),order='t',measure='y')
    with pytest.raises(HTTPException):load_frame(pd.DataFrame({'t':[1,2,3],'y':[1.,None,3.]}),order='t',measure='y')


def test_calendar_month_and_dst_and_nanosecond_sql():
    month=pd.DataFrame({'t':pd.date_range('2024-01-01',periods=4,freq='MS'),'y':range(4)})
    assert load_frame(month,order='t',measure='y').receipt['cadence']=='month'
    dst=pd.DataFrame({'t':pd.date_range('2024-03-09',periods=4,freq='D',tz='America/New_York'),'y':range(4)})
    assert load_frame(dst,order='t',measure='y',time_zone='America/New_York').receipt['cadence']=='day'
    with pytest.raises(HTTPException):load_frame(dst,order='t',measure='y',grid='elapsed')
    con=duckdb.connect()
    source="SELECT unnest([TIMESTAMP_NS '2024-01-01 00:00:00.000000001',TIMESTAMP_NS '2024-01-01 00:00:00.000000002',TIMESTAMP_NS '2024-01-01 00:00:00.000000003']) t,1.0 y"
    result=load_sql(con,source,{'columns':{'t':'TIMESTAMP_NS','y':'DOUBLE'}},order='t',measure='y')
    assert result.receipt['cadence']=='1 nanoseconds'
    assert result.native_order[1].value-result.native_order[0].value==1


def test_million_source_only_latest_window_reaches_python():
    con=duckdb.connect()
    data=load_sql(con,'SELECT i t,i::DOUBLE y FROM range(1000000) r(i)',{'t':'BIGINT','y':'DOUBLE'},order='t',measure='y',window_rows=10)
    assert len(data.native_order)==10 and data.receipt['source_rows']==1000000 and data.receipt['older_rows']==999990
    assert data.native_order[0]==999990


def test_float_grid_roundoff_tolerance_rejects_real_gaps():
    frame=pd.DataFrame({'t':np.arange(10)*.1,'y':np.arange(10)})
    assert 'tolerance' in load_frame(frame,order='t',measure='y').receipt['cadence']
    with pytest.raises(HTTPException):load_frame(frame.drop(index=5),order='t',measure='y')
    huge=pd.DataFrame({'t':[1e16,1e16+2,1e16+6],'y':[1.,2.,3.]})
    with pytest.raises(HTTPException):load_frame(huge,order='t',measure='y')


def test_request_policy_keeps_sample_and_scenario_out_of_ordered_window():
    from types import SimpleNamespace
    from app.features.analytics.regular_series_policy import validate_settings,options
    from app.features.analytics.ordered_handlers import get_handler,ORDERED_METHODS
    base=dict(execution_mode='auto',persist_model=False,tuning=SimpleNamespace(enabled=False),scenario_run_id='',scenario=None,
              group='',target='',order_column='t',order_columns=[],hyperparameters=SimpleNamespace(series_window_rows=20,series_grid='auto',series_time_zone='UTC'))
    request=SimpleNamespace(**base)
    validate_settings(request,['y'])
    assert options(request)['scope']=='auto' and options(request)['window_rows']==20
    assert ORDERED_METHODS=={'seasonal_decompose'} and get_handler('welch_anova') is None and get_handler('../../unsafe') is None
    for changes in [dict(execution_mode='sample'),dict(scenario_run_id='snapshot'),dict(persist_model=True),dict(order_columns=['t','other']),dict(group='g')]:
        with pytest.raises(HTTPException):validate_settings(SimpleNamespace(**(base|changes)),['y'])


def test_sql_missing_older_measurements_not_misreported_as_validated():
    con=duckdb.connect()
    source='SELECT i t,CASE WHEN i<8 THEN NULL ELSE i::DOUBLE END y FROM range(10) r(i)'
    data=load_sql(con,source,{'t':'BIGINT','y':'DOUBLE'},order='t',measure='y',scope='latest',window_rows=2)
    assert data.receipt['selected_rows']==2 and data.receipt['older_rows']==8
    assert data.receipt['measurement_validation_scope']=='selected_window'
    assert data.receipt['order_validation_scope']=='full_source'
    with pytest.raises(HTTPException):load_sql(con,source,{'t':'BIGINT','y':'DOUBLE'},order='t',measure='y',scope='full')
    with pytest.raises(HTTPException):load_sql(con,'SELECT * FROM (VALUES (1,1.),(1,2.),(2,3.)) r(t,y)',{'t':'INTEGER','y':'DOUBLE'},order='t',measure='y',window_rows=2)


def test_float32_grid_jitter_sql_frame_parity():
    frame=pd.DataFrame({'t':np.arange(10,dtype=np.float32)*np.float32(.1),'y':np.arange(10)})
    native=load_frame(frame,order='t',measure='y')
    con=duckdb.connect();con.register('input',frame)
    sql=load_sql(con,'SELECT * FROM input',{'t':'FLOAT','y':'BIGINT'},order='t',measure='y')
    assert native.receipt['cadence']==sql.receipt['cadence']
    assert native.values.tolist()==sql.values.tolist()


@pytest.mark.parametrize('dates',[pd.date_range('2024-01-01',periods=12,freq='MS').date,pd.date_range('2024-03-08',periods=5,freq='D').date])
def test_date_calendar_uses_effective_utc_even_with_new_york_requested(dates):
    frame=pd.DataFrame({'t':dates,'y':np.arange(len(dates),dtype=float)})
    direct=load_frame(frame,order='t',measure='y',grid='calendar',time_zone='America/New_York')
    con=duckdb.connect();con.register('date_input',frame)
    sql=load_sql(con,'SELECT * FROM date_input',{'t':'DATE','y':'DOUBLE'},order='t',measure='y',grid='calendar',time_zone='America/New_York')
    for series in [direct,sql]:
        assert series.receipt['time_zone']=='UTC'
        assert series.receipt['grid_applied']=='calendar'
        assert series.receipt['cadence']==('month' if len(dates)==12 else 'day')
