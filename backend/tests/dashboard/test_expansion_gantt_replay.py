"""Native Gantt tuple filters replay into legacy charts and Polars tables."""
import pandas as pd
import polars as pl
import pytest
from app import storage,execution,polars_charts,sql_charts,polars_engine
from app.charts import ChartConfig
from app.query_models import CrossFilter,TableQuery

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'replay.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')


def test_adjacent_ns_tuple_replays_exact_duplicates_and_singleton_in_chart_and_table():
    starts=pd.to_datetime(['2024-01-01 00:00:00.000000001','2024-01-01 00:00:00.000000002','2024-01-01 00:00:00.000000001'])
    saved=storage.save('ns',pd.DataFrame({'start':starts,'end':starts+pd.Timedelta(1,'ns'),'task':['A']*3,'value':[1.,2.,3.]}))
    chart=execution.chart(saved['id'],ChartConfig(kind='gantt',x='start',y='end',group='task'))
    assert [row['matching_tuple_rows'] for row in chart['data']]==[2,2,1]
    for choice,expected in [(chart['selections'][0],2),(chart['selections'][2],1)]:
        conditions=[CrossFilter(**c) for c in choice['conditions']]
        config=ChartConfig(kind='bar',x='task',y='value',cross_filters=conditions)
        sql=sql_charts.prepare(saved['id'],config)
        portable=polars_charts.prepare(saved['id'],config)
        table=execution.query(saved['id'],TableQuery(columns=['task','value'],filters=conditions))
        assert sql['source_rows']==portable['source_rows']==table['total_rows']==expected
        assert table['engine']=='polars' and table['returned_rows']==expected
        assert portable['engine']=='duckdb'


@pytest.mark.parametrize('kind',['date','timezone'])
def test_date_and_original_mixed_offset_instants_replay_in_both_paths(kind):
    if kind=='date':
        starts=[pd.Timestamp('2024-03-10').date(),pd.Timestamp('2024-03-11').date()]
        ends=starts
    else:
        # Different supplied offset spellings denote one instant; persisted native
        # identity is the engine's UTC canonical string, not Python microseconds.
        starts=pd.to_datetime(['2024-03-10 07:00:00+00:00','2024-03-10 03:00:00-04:00'],utc=True)
        starts=starts.as_unit('ns')
        ends=starts+pd.Timedelta(hours=1)
    saved=storage.save(kind,pd.DataFrame({'start':starts,'end':ends,'task':['A','A'],'value':[1.,2.]}))
    chart=execution.chart(saved['id'],ChartConfig(kind='gantt',x='start',y='end',group='task',time_zone='America/New_York'))
    expected=1 if kind=='date' else 2
    conditions=[CrossFilter(**c) for c in chart['selections'][0]['conditions']]
    table=execution.query(saved['id'],TableQuery(columns=['task','value'],filters=conditions))
    bar=execution.chart(saved['id'],ChartConfig(kind='bar',x='task',y='value',cross_filters=conditions))
    assert table['total_rows']==bar['source_rows']==expected
    assert table['engine']=='polars'
    assert chart['time_zone']==('UTC' if kind=='date' else 'America/New_York')


def test_temporal_literals_do_not_truncate_into_coarser_rows_and_other_filters_unchanged():
    frame=pl.DataFrame({'t':[pd.Timestamp('2024-01-01').to_pydatetime(),None],'label':['a','b']}).lazy()
    selected=polars_engine.apply_filters(frame,[CrossFilter(column='t',operator='in',values=['2024-01-01 00:00:00.000000001'])],{'t':'TIMESTAMP','label':'VARCHAR'})
    assert selected.collect().height==0
    selected=polars_engine.apply_filters(frame,[CrossFilter(column='t',operator='in',values=['not-a-time',None])],{'t':'TIMESTAMP','label':'VARCHAR'})
    assert selected.collect().get_column('label').to_list()==['b']
    selected=polars_engine.apply_filters(frame,[CrossFilter(column='label',operator='in',values=['a'])],{'t':'TIMESTAMP','label':'VARCHAR'})
    assert selected.collect().height==1
