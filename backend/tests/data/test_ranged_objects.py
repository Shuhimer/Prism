"""Immutable range reads preserve engine semantics without full-object staging."""
import io
import json
import re
import pyarrow as pa
import pyarrow.parquet as pq
import polars as pl
import pytest
from app import engine,polars_engine,storage
from app.cluster import blobs,ranged


class Store:
    def __init__(self,data):self.data=data;self.requests=[];self.closed=0;self.changed=False
    def get_object(self,**request):
        assert request['IfMatch']=='"snapshot"' and request['VersionId']=='v1'
        assert 'Range' in request
        self.requests.append(request)
        start,end=map(int,re.fullmatch(r'bytes=(\d+)-(\d+)',request['Range']).groups())
        store=self
        class Body(io.BytesIO):
            def close(self):store.closed+=1;super().close()
        return {'Body':Body(self.data[start:end+1]),'ContentLength':end-start+1,
                'ContentRange':f'bytes {start}-{end}/{len(self.data)}','ETag':'"changed"' if self.changed else '"snapshot"','VersionId':'v1'}


@pytest.fixture
def remote(monkeypatch,tmp_path,request):
    buffer=io.BytesIO()
    # Distinct, uncompressed chunks make transferred bytes measurable.
    table=pa.table({f'c{i}':pa.array(range(40000),type=pa.int64()) for i in range(getattr(request,'param',12))})
    pq.write_table(table,buffer,row_group_size=4000,compression='NONE',use_dictionary=False)
    store=Store(buffer.getvalue())
    monkeypatch.setattr(blobs,'client',lambda:store)
    monkeypatch.setenv('PRISM_S3_BUCKET','test-bucket')
    monkeypatch.setenv('PRISM_RANGE_BLOCK_BYTES','65536')
    monkeypatch.setenv('PRISM_RANGE_CACHE_BYTES','131072')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    with ranged._cache_lock:ranged._cache.clear();ranged._cache_bytes=0
    item={'key':blobs.prefix()+'data/test.parquet','size':len(store.data),'etag':'"snapshot"','version':'v1'}
    return item,store


def test_polars_projection_filter_limit_slice_and_count(remote):
    item,store=remote
    with blobs.cache_scope():
        source=ranged.parquet(item)
        assert source.select('c0').head(5).collect()['c0'].to_list()==list(range(5))
        transferred=sum(int(r['Range'].split('-')[1])-int(r['Range'].split('=')[1].split('-')[0])+1 for r in store.requests)
        assert transferred<len(store.data)//3
        assert source.filter(pl.col('c1')>=123).select('c0').slice(2,5).collect()['c0'].to_list()==list(range(125,130))
        assert source.select('c0').slice(10,3).collect()['c0'].to_list()==[10,11,12]
        assert source.head(5).filter(pl.col('c0')>3).select('c0').collect()['c0'].to_list()==[4]
        assert source.slice(10,3).filter(pl.col('c0')>11).select('c0').collect()['c0'].to_list()==[12]
        assert source.select('c0').sort('c0',descending=True).head(3).collect()['c0'].to_list()==[39999,39998,39997]
        assert source.filter(pl.col('c1')>39995).select(pl.len()).collect().item()==4
        assert source.select(pl.len()).collect().item()==40000
        assert source.filter(pl.col('c1')<0).select('c0').collect().height==0
    assert store.closed==len(store.requests)
    with ranged._cache_lock:assert ranged._cache_bytes<=131072
    with pytest.raises(Exception,match='scope'):source.select('c0').head(1).collect()


def test_duckdb_projection_and_scope_tokens(remote):
    item,store=remote
    with blobs.cache_scope():
        path=ranged.url(item)
        with engine.session() as conn:
            assert conn.execute(f"SELECT c0 FROM read_parquet('{path}') ORDER BY c0 LIMIT 5").fetchall()==[(i,) for i in range(5)]
            assert conn.execute(f"SELECT count(*) FROM read_parquet('{path}') WHERE c1>=39995").fetchone()[0]==5
        assert store.closed==len(store.requests)
        assert sum(int(r['Range'].split('-')[1])-int(r['Range'].split('=')[1].split('-')[0])+1 for r in store.requests)<len(store.data)
    with blobs.cache_scope(),engine.session() as conn:
        with pytest.raises(Exception):conn.execute(f"SELECT * FROM read_parquet('{path}')")


def test_mismatch_and_workspace_path_fail_closed(remote):
    item,store=remote;store.changed=True
    with blobs.cache_scope():
        with pytest.raises(OSError,match='snapshot'):ranged.parquet(item)
        assert store.closed==len(store.requests)
        with pytest.raises(Exception):ranged.url({**item,'key':'workspaces/elsewhere/data.parquet'})


def test_engine_sources_use_ranges_not_local_stage(remote,monkeypatch):
    item,store=remote
    monkeypatch.setattr(storage,'definition',lambda _: {'kind':'file','object':item})
    monkeypatch.setattr(blobs,'local',lambda _:pytest.fail('Whole-object staging is forbidden'))
    with blobs.cache_scope():
        assert polars_engine.source('dataset').select('c0').head(2).collect()['c0'].to_list()==[0,1]
        with engine.session() as conn:
            assert conn.execute(f'SELECT c0 FROM ({engine.source("dataset")}) ORDER BY c0 LIMIT 2').fetchall()==[(0,),(1,)]


@pytest.mark.parametrize('remote',[26],indirect=True)
def test_large_sorted_viewport_reads_pinned_ranges(remote,monkeypatch):
    from app import execution
    from app.query_models import TableQuery

    item,store=remote
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    monkeypatch.setattr(blobs,'local',lambda _:pytest.fail('Whole-object staging is forbidden'))
    profile={'rows':40_000,'columns':[{'name':f'c{i}','dtype':'BIGINT'} for i in range(26)]}
    with storage.connect() as connection:
        connection.execute('INSERT INTO datasets (id,name,created_at,rows,columns,content,definition,profile_json) VALUES (?,?,?,?,?,?,?,?)',
                           ('remote','Remote','2026-01-01',40_000,26,b'',json.dumps({'kind':'file','object':item}),json.dumps(profile)))
    with blobs.cache_scope():
        result=execution.query('remote',TableQuery(columns=['c1'],sort={'column':'c0','direction':'desc'},offset=30_000,limit=3))
    assert result['engine']=='duckdb' and result['total_rows']==40_000
    assert result['rows']==[{'c1':9999},{'c1':9998},{'c1':9997}]
    assert store.requests and store.closed==len(store.requests)


def test_native_predicate_null_semantics_and_types(remote,monkeypatch):
    item,store=remote
    from datetime import date,datetime,timezone
    frame=pl.DataFrame({'x':[None,1,2,3,4],'text':['a',None,'null','b','a'],
                        'day':[None,date(2026,1,1),date(2026,1,2),date(2026,1,3),date(2026,1,4)],
                        'time':[None]+[datetime(2026,1,i,tzinfo=timezone.utc) for i in range(1,5)]})
    buffer=io.BytesIO();frame.write_parquet(buffer);store.data=buffer.getvalue()
    item={**item,'key':blobs.prefix()+'data/nullable.parquet','size':len(store.data)}
    with blobs.cache_scope():
        source=ranged.parquet(item)
        expressions=[pl.col('x').is_null(),pl.col('text').is_in(['a',None]),~pl.col('text').is_in(['a']),pl.col('x')!=2,pl.col('day')>=date(2026,1,2),pl.col('time')<datetime(2026,1,3,tzinfo=timezone.utc)]
        for predicate in expressions:
            assert source.filter(predicate).collect().to_dicts()==frame.filter(predicate).to_dicts()
        assert source.head(0).collect().height==0


@pytest.mark.parametrize('field,value',[('ContentLength',1),('ContentRange','bytes 0-1/2'),('VersionId','v2')])
def test_inconsistent_range_metadata_is_rejected(remote,monkeypatch,field,value):
    item,store=remote;original=store.get_object
    def changed(**kwargs):return {**original(**kwargs),field:value}
    monkeypatch.setattr(store,'get_object',changed)
    with blobs.cache_scope():
        with pytest.raises(OSError,match='snapshot'):ranged.parquet(item)
    assert store.closed==len(store.requests)


def test_footer_count_does_not_read_column_data(remote):
    item,store=remote
    with blobs.cache_scope():
        assert ranged.row_count(item)==40000
        requests=len(store.requests)
        assert ranged.row_count(item)==40000 and len(store.requests)==requests
        assert all(int(r['Range'].split('=')[1].split('-')[0])>item['size']-131072 for r in store.requests)


def test_analysis_validation_reads_cluster_object(remote, monkeypatch):
    from app.features.datasets import api
    item, store = remote
    profile = {'rows': 40000, 'columns': [{'name': 'c0', 'dtype': 'BIGINT', 'numeric': True}]}
    monkeypatch.setattr(api, 'enabled', lambda: True)
    monkeypatch.setattr(api.service, 'get', lambda _: profile)
    monkeypatch.setattr(storage, 'metadata_profile', lambda _: profile)
    monkeypatch.setattr(storage, 'definition', lambda _: {'kind': 'file', 'object': item})
    result = api.validate_analysis('remote-dataset', {'method': 'normality', 'features': ['c0']})
    assert result['valid'], result['errors']
    assert store.requests
