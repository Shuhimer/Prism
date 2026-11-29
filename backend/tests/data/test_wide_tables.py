"""Wide sources retain every column; only table viewports are bounded."""
import numpy as np
import pandas as pd
import pytest
from app import storage,imports,execution,ingestion,engine,relational,models
from app.analysis import AnalysisConfig
from app.query_models import TableQuery,CrossFilter,PivotSpec


@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')


@pytest.mark.parametrize('backend',['polars','duckdb'])
@pytest.mark.parametrize('width',[300,1001])
@pytest.mark.parametrize('format',['csv','json','parquet','xlsx'])
def test_wide_formats_keep_full_schema_and_page_columns(tmp_path,monkeypatch,backend,width,format):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    frame=pd.DataFrame({f'c{i}':np.arange(23)+i*100 for i in range(width)})
    path=tmp_path/('wide.'+format)
    if format=='csv': frame.to_csv(path,index=False)
    elif format=='json': frame.to_json(path,orient='records')
    elif format=='parquet': frame.to_parquet(path,index=False)
    else: frame.to_excel(path,index=False,engine='openpyxl')
    data=imports.ingest(path.name,path,True)
    assert len(data['columns'])==data['total_columns']==width
    assert len(data['summary'])==width
    assert data['summary'][-1]['mean']==pytest.approx((width-1)*100+11)
    assert data['preview_columns']==list(frame.columns[:100])
    assert data['preview_truncated_columns']
    assert all(list(row)==data['preview_columns'] for row in data['preview'])
    default=execution.query(data['id'],TableQuery())
    assert default['columns']==list(frame.columns[:100])
    assert default['total_columns']==width and default['total_rows']==23
    tail=execution.query(data['id'],TableQuery(column_offset=width-5,column_limit=5))
    assert tail['columns']==list(frame.columns[-5:])
    assert not tail['has_more_columns']
    assert tail['rows'][-1][f'c{width-1}']==(width-1)*100+22
    # Explicit projected column names preserve their order and bypass automatic
    # column slicing; the returned row count still respects the cell budget.
    explicit=execution.query(data['id'],TableQuery(columns=list(frame.columns),limit=1000))
    assert explicit['columns']==list(frame.columns)
    assert explicit['returned_rows']*len(explicit['columns'])<=engine.PREVIEW_CELLS
    assert explicit['limit']==min(1000,engine.PREVIEW_CELLS//width)
    page=execution.query(data['id'],TableQuery(columns=[f'c{width-1}','c0'],column_offset=999999,limit=3,offset=20))
    assert page['columns']==[f'c{width-1}','c0']
    assert [r['c0'] for r in page['rows']]==[20,21,22]
    filtered=execution.query(data['id'],TableQuery(columns=['c0'],filters=[CrossFilter(column='c0',operator='range',lower=20)]))
    assert filtered['total_rows']==3
    past=execution.query(data['id'],TableQuery(column_offset=width+10))
    assert past['columns']==[] and past['rows']==[]


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_large_physical_pages_have_no_duplicate_or_missing_rows(monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    count=106497
    source=storage.save('order',pd.DataFrame({'row':np.arange(count),'paired':np.arange(count)*3}))
    first=execution.query(source['id'],TableQuery(columns=['row'],offset=count-1000,limit=500))
    second=execution.query(source['id'],TableQuery(columns=['row','paired'],offset=count-500,limit=500))
    assert [r['row'] for r in first['rows']+second['rows']]==list(range(count-1000,count))
    assert all(r['paired']==r['row']*3 for r in second['rows'])
    assert execution.query(source['id'],TableQuery(offset=1_000_001))['rows']==[]


def test_large_sorted_pages_spill_and_keep_hidden_tie_breakers(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    count=100_001
    source=storage.save('sorted',pd.DataFrame({'group':np.arange(count)%2,
        'key':np.arange(count-1,-1,-1),'paired':np.arange(count-1,-1,-1)*3}))
    options={'sort':{'column':'group','direction':'desc'},'offset':49_998,'limit':5}
    keys=execution.query(source['id'],TableQuery(columns=['key'],**options))
    paired=execution.query(source['id'],TableQuery(columns=['paired'],**options))
    assert keys['engine']==paired['engine']=='duckdb'
    assert keys['row_order']==paired['row_order']=='user_sorted'
    assert [row['key'] for row in keys['rows']]==[99997,99999,0,2,4]
    assert [row['paired'] for row in paired['rows']]==[row['key']*3 for row in keys['rows']]
    assert keys['has_more'] and keys['total_rows']==count
    snapshot=execution.query(source['id'],TableQuery(columns=['key'],limit=2))
    assert snapshot['engine']=='polars' and snapshot['rows']==[{'key':100000},{'key':99999}]


def test_ten_thousand_columns_keep_late_statistics_queries_and_chart(tmp_path,monkeypatch):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from app.charts import ChartConfig

    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    monkeypatch.setenv('DATA_VIZ_IMPORT_ROOT',str(tmp_path))
    width,count=10_000,128
    names=[f'c{i}' for i in range(width)]
    path=tmp_path/'wide.parquet'
    shared=pa.array(np.arange(count)//2)
    # Every column has ties. c0 also conflicts with snapshot row order, so a
    # whole-row tie-break could not accidentally satisfy the ordinal checks.
    arrays=[pa.array((count-1-np.arange(count))//2)]+[shared]*(width-3)+[
        pa.array(['a','b']*(count//2)),pa.array(np.arange(count)//2*10)]
    pq.write_table(pa.Table.from_arrays(arrays,names),path)

    dataset=imports.ingest('ten thousand columns',path)
    assert dataset['total_columns']==len(dataset['columns'])==width
    assert dataset['preview_columns']==names[:100]
    assert len(dataset['summary'])==width-1
    late=dataset['summary'][-1]
    assert late['column']=='c9999' and late['count']==count
    assert late['mean']==late['median']==315 and late['unique_finite']==count//2

    for backend in ('polars','duckdb'):
        monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
        page=execution.query(dataset['id'],TableQuery(column_offset=9999,offset=1,limit=3))
        assert page['total_columns']==width and page['rows']==[{'c9999':0},{'c9999':10},{'c9999':10}]
        options={'sort':{'column':'c9998','direction':'desc'},'offset':1,'limit':3}
        sorted_page=execution.query(dataset['id'],TableQuery(columns=['c9999'],**options))
        companion=execution.query(dataset['id'],TableQuery(columns=['c9998'],**options))
        assert sorted_page['row_order']==companion['row_order']=='user_sorted'
        assert sorted_page['rows']==[{'c9999':10},{'c9999':20},{'c9999':30}]
        assert companion['rows']==[{'c9998':'b'}]*3

    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    chart=execution.chart(dataset['id'],ChartConfig(kind='bar',x='c9998',y='c9999',aggregation='sum'))
    assert chart['data']==[{'label':'a','value':20160.0},{'label':'b','value':20160.0}]


def test_duckdb_projects_fixed_width_profile_batches(tmp_path,monkeypatch):
    import pyarrow as pa
    import pyarrow.parquet as pq

    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','duckdb')
    monkeypatch.setenv('DATA_VIZ_IMPORT_ROOT',str(tmp_path))
    monkeypatch.setattr(engine,'WIDE_PROFILE_COLUMNS',64)
    native_rows=engine.rows
    projected=[]
    def records(connection,sql,**options):
        if 'FROM _prism_profile_batch' in sql:
            projected.append(sql)
        return native_rows(connection,sql,**options)
    monkeypatch.setattr(engine,'rows',records)
    names=[f'c{i}' for i in range(64)]
    path=tmp_path/'projected.parquet'
    pq.write_table(pa.Table.from_arrays([pa.array([None,-3,1,9])]*64,names),path)
    dataset=imports.ingest('projected profile',path)
    assert len(projected)==2 and [column['name'] for column in dataset['columns']]==names
    assert dataset['columns'][-1]['missing']==1 and dataset['columns'][-1]['unique']==3
    summary=dataset['summary'][-1]
    assert summary['count']==3 and summary['mean']==pytest.approx(7/3) and summary['median']==1


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_virtual_viewports_use_same_row_order_across_column_selection(monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    source=storage.save('virtual',pd.DataFrame({'group':['z','a','m','b'],'kind':['metric']*4,'value':[1,4,2,3]}))
    pivot=relational.create_pivot(source['id'],PivotSpec(rows=['group'],column='kind',value='value'))
    left=execution.query(pivot['id'],TableQuery(columns=['group'],offset=1,limit=2))
    right=execution.query(pivot['id'],TableQuery(columns=['metric'],offset=1,limit=2))
    assert [r['group'] for r in left['rows']]==['b','m']
    assert [r['metric'] for r in right['rows']]==[3,2]
    assert left['row_order']=='lexicographic_all_columns'


def test_legacy_profile_accepts_wide_csv_with_bounded_preview():
    frame=pd.DataFrame({f'c{i}':[i,i+1] for i in range(1001)})
    data=ingestion.profile(ingestion.parse(frame.to_csv(index=False).encode(),'wide.csv'))
    assert len(data['columns'])==1001
    assert data['total_columns']==1001
    assert len(data['preview'][0])==100


def test_model_preserves_wide_input_and_adds_outputs():
    source=storage.save('model-wide',pd.DataFrame({f'c{i}':np.arange(10)+i for i in range(300)}))
    result=models.train(source['id'],AnalysisConfig(method='regression',features=['c0','c1'],target='c2'))
    output=storage.get(result['output_dataset_id'])
    assert output['total_columns']==303
    rows=execution.query(output['id'],TableQuery(columns=['c299','analysis_prediction']))['rows']
    assert len(rows)==10
    assert [r['analysis_prediction'] for r in rows]==pytest.approx(list(range(2,12)))


@pytest.mark.parametrize('format',['csv','json','parquet','xlsx'])
def test_legacy_expansion_budget_is_cells_not_a_fixed_column_limit(monkeypatch,format):
    import io
    from fastapi import HTTPException
    monkeypatch.setattr(ingestion,'MAX_PARSED_CELLS',200)
    frame=pd.DataFrame({f'c{i}':range(3) for i in range(100)})
    buffer=io.BytesIO()
    if format=='csv': content=frame.to_csv(index=False).encode()
    elif format=='json': content=frame.to_json(orient='records').encode()
    elif format=='parquet': frame.to_parquet(buffer,index=False);content=buffer.getvalue()
    else: frame.to_excel(buffer,index=False,engine='openpyxl');content=buffer.getvalue()
    with pytest.raises(HTTPException) as limited: ingestion.parse(content,'data.'+format)
    assert limited.value.status_code==413


def test_legacy_sparse_json_checks_expanded_shape_before_dataframe(monkeypatch):
    import json
    from fastapi import HTTPException
    monkeypatch.setattr(ingestion,'MAX_PARSED_CELLS',100)
    content=json.dumps([{f'column_{i}':i} for i in range(20)]).encode()
    with pytest.raises(HTTPException) as limited: ingestion.parse(content,'sparse.json')
    assert limited.value.status_code==413


@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_wide_join_and_selected_pivot_keep_all_columns(monkeypatch,backend):
    from app.query_models import JoinSpec,JoinKey
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    left=storage.save('left',pd.DataFrame({'key':range(5),**{f'c{i}':np.arange(5)+i*100 for i in range(300)}}))
    right=storage.save('right',pd.DataFrame({'key':range(5),**{f'd{i}':np.arange(5)+i*100 for i in range(300)}}))
    joined=relational.create_join(JoinSpec(left_id=left['id'],right_id=right['id'],keys=[JoinKey(left='key',right='key')]))
    assert joined['total_columns']==602
    assert len(joined['columns'])==602
    assert len(joined['preview'][0])==100
    rows=execution.query(joined['id'],TableQuery(columns=['key','c299','d299']))['rows']
    assert [r['key'] for r in rows]==list(range(5))
    assert [r['d299'] for r in rows]==list(range(29900,29905))
    pivot=relational.create_pivot(joined['id'],PivotSpec(rows=['key'],column='c0',value='d299'))
    assert pivot['rows']==5 and len(pivot['columns'])==6
    values=execution.query(pivot['id'],TableQuery())['rows']
    assert values[0]['0']==29900 and values[4]['4']==29904
