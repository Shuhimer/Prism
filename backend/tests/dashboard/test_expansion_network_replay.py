"""Native Float edge identities replay both ways without changing labels/filter semantics."""
import pandas as pd
import polars as pl
import pytest
from app import storage,execution,polars_engine
from app.charts import ChartConfig
from app.query_models import CrossFilter,TableQuery

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'network.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')


def test_minimal_count_network_and_inactive_numeric_state_normalize_before_validation():
    config=ChartConfig(kind='network',x='s',group='t',aggregation='mean',resource='missing',time_unit='day',x_type='value',bandwidth=float('nan'),max_points=float('nan'),measures=['missing'])
    assert config.y=='' and config.aggregation=='count'
    assert config.time_unit=='raw' and config.x_type=='auto' and config.resource=='' and config.measures==[]
    assert ChartConfig(kind='network',x='s',group='t',y='weight',aggregation='count').aggregation=='sum'
    saved=storage.save('minimal',pd.DataFrame({'s':['A','B'],'t':['B','A']}))
    result=execution.chart(saved['id'],config)
    assert result['source_rows']==2 and len(result['data'])==2
    assert all(row['count']==1 for row in result['data'])


def test_float_exponent_edges_and_legacy_bar_round_trip_to_graph_and_table():
    saved=storage.save('float',pd.DataFrame({'s':[1e-7,1e-7,1e-7,2e-7],'t':['B','B','C','B'],'value':[1.,2.,3.,4.]}))
    graph=execution.chart(saved['id'],ChartConfig(kind='network',x='s',group='t'))
    point=next(choice for edge,choice in zip(graph['data'],graph['selections']) if edge['count']==2)
    filters=[CrossFilter(**c) for c in point['conditions']]
    table=execution.query(saved['id'],TableQuery(columns=['s','t'],filters=filters))
    bar=execution.chart(saved['id'],ChartConfig(kind='bar',x='s',y='value',cross_filters=filters))
    assert table['engine']=='polars' and table['total_rows']==bar['source_rows']==2
    assert bar['data'][0]['label']=='1e-7'  # existing Polars presentation retained
    # Reproduce the old producer's raw presentation token: SQL graph lookup was0.
    old=execution.chart(saved['id'],ChartConfig(kind='network',x='s',group='t',cross_filters=[CrossFilter(column='s',operator='in',values=['1e-7'])]))
    assert old['source_rows']==0
    source_bar=execution.chart(saved['id'],ChartConfig(kind='bar',x='s',y='value'))
    index=next(i for i,row in enumerate(source_bar['data']) if row['label']=='1e-7')
    native=[CrossFilter(**c) for c in source_bar['selections'][index]['conditions']]
    assert native[0].values==['1e-07']
    replay=execution.chart(saved['id'],ChartConfig(kind='network',x='s',group='t',cross_filters=native))
    rows=execution.query(saved['id'],TableQuery(columns=['s','t'],filters=native))
    assert replay['source_rows']==rows['total_rows']==3 and len(replay['data'])==2


def test_grouped_zero_edges_mint_both_aliases_but_plain_zero_filters_remain_strict():
    saved=storage.save('zeros',pd.DataFrame({'s':[-0.,+0.,-0.],'t':['A','A','B'],'value':[1.,2.,3.]}))
    graph=execution.chart(saved['id'],ChartConfig(kind='network',x='s',group='t'))
    point=next(choice for edge,choice in zip(graph['data'],graph['selections']) if edge['count']==2)
    conditions=[CrossFilter(**c) for c in point['conditions']]
    assert set(next(c.values for c in conditions if c.column=='s'))=={'0.0','-0.0'}
    assert execution.query(saved['id'],TableQuery(columns=['s','t'],filters=conditions))['total_rows']==2
    assert execution.chart(saved['id'],ChartConfig(kind='bar',x='t',y='value',cross_filters=conditions))['source_rows']==2
    for token,expected in [('0.0',1),('-0.0',2)]:
        filters=[CrossFilter(column='s',operator='in',values=[token])]
        assert execution.query(saved['id'],TableQuery(columns=['s'],filters=filters))['total_rows']==expected


def test_canonical_float_parser_does_not_reinterpret_numeric_looking_strings():
    source=pl.DataFrame({'number':[1.,1e-7],'text':['01','1']}).lazy()
    columns={'number':'DOUBLE','text':'VARCHAR'}
    assert polars_engine.apply_filters(source,[CrossFilter(column='number',operator='in',values=['01'])],columns).collect().height==0
    assert polars_engine.apply_filters(source,[CrossFilter(column='text',operator='in',values=['01'])],columns).collect().height==1
    assert polars_engine.apply_filters(source,[CrossFilter(column='number',operator='in',values=['1e-07'])],columns).collect().height==1
    assert polars_engine.apply_filters(source,[CrossFilter(column='number',operator='in',values=['1e-7'])],columns).collect().height==1
