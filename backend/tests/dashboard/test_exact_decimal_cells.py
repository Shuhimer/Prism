"""Table values must round-trip into their own equality filters without IEEE loss."""
from decimal import Decimal
import pandas as pd
import pytest
from app import storage,execution
from app.query_models import TableQuery
from app.charts import ChartConfig

VALUES=['0.10000000000000000001','0.10000000000000000002','0.10000000000000000003']


@pytest.fixture(params=['polars','duckdb'])
def source(tmp_path,monkeypatch,request):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',request.param)
    return storage.save('exact Decimal cells',pd.DataFrame({'amount':[Decimal(v) for v in VALUES],'row':[0,1,2],'group':['A','B','C']}))


def test_decimal_cell_uses_the_original_value_for_equality(source):
    result=execution.query(source['id'],TableQuery())
    displayed=result['rows'][0]['amount']
    clicked=execution.query(source['id'],TableQuery(table_filters=[{'column':'amount','operator':'eq','value':str(displayed)}]))
    assert clicked['total_rows']==1 and clicked['rows'][0]['row']==0
    assert [row['amount'] for row in result['rows']]==VALUES


def test_decimal_preview_is_exact_without_changing_chart_arithmetic(source):
    assert [row['amount'] for row in storage.get(source['id'])['preview']]==VALUES
    result=execution.chart(source['id'],ChartConfig(kind='bar',x='group',y='amount',aggregation='sum'))
    assert all(isinstance(row['value'],(int,float)) for row in result['data'])


def test_legacy_preview_is_repaired_once_without_reprofiling(source,monkeypatch):
    import json
    from concurrent.futures import ThreadPoolExecutor
    from app import engine
    old=storage.get(source['id']);old['preview']=[{**row,'amount':float(row['amount'])} for row in old['preview']]
    with storage.connect() as conn:conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(old),source['id']))
    calls=[];original=engine.rows
    def counted(connection,sql,**options):
        if options.get('exact_decimals'):calls.append(sql)
        return original(connection,sql,**options)
    monkeypatch.setattr(engine,'rows',counted)
    monkeypatch.setattr(execution,'profile',lambda *_:pytest.fail('Cached statistics must not be recomputed.'))
    with ThreadPoolExecutor(max_workers=4) as pool:profiles=list(pool.map(lambda _:storage.get(source['id']),range(8)))
    assert len(calls)==1
    assert all([row['amount'] for row in profile['preview']]==VALUES for profile in profiles)
    assert all(profile['summary']==old['summary'] for profile in profiles)


def test_decimal_header_bin_filters_match_their_exact_counts(source):
    from app.features.datasets.distributions import distribution,DistributionRequest
    result=distribution(source['id'],DistributionRequest(column='amount',mode='all'))
    assert sum(bin['count'] for bin in result['bins'])==3
    for bin in result['bins']:
        matched=execution.query(source['id'],TableQuery(table_filters=[
            {'column':'amount','operator':'gte','value':bin.get('filter_lower',str(bin['lower']))},
            {'column':'amount','operator':'lte' if bin['upper_inclusive'] else 'lt','value':bin.get('filter_upper',str(bin['upper']))}]))
        assert matched['total_rows']==bin['count']


@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_adjacent_large_integer_header_bin_filters_match_counts(tmp_path,monkeypatch,engine):
    from app.features.datasets.distributions import distribution,DistributionRequest
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    source=storage.save('large integer header',pd.DataFrame({'n':pd.Series([9007199254740992,9007199254740993],dtype='uint64')}))
    result=distribution(source['id'],DistributionRequest(column='n',mode='all'))
    assert sum(bin['count'] for bin in result['bins'])==2
    for bin in result['bins']:
        matched=execution.query(source['id'],TableQuery(table_filters=[{'column':'n','operator':'gte','value':bin.get('filter_lower',str(bin['lower']))},{'column':'n','operator':'lte' if bin['upper_inclusive'] else 'lt','value':bin.get('filter_upper',str(bin['upper']))}]))
        assert matched['total_rows']==bin['count']
