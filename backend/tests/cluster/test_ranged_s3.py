"""Real S3 range transport and PostgreSQL publication for both query engines."""
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app import engine,polars_engine,storage
from app.cluster import blobs,ranged,repository
from app.cluster.context import Attempt,scope


@pytest.mark.parametrize('execution_engine',['polars','duckdb'])
def test_s3_ranges_profile_and_query_without_local_staging(cluster,monkeypatch,tmp_path,execution_engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',execution_engine)
    monkeypatch.setenv('DATA_VIZ_DATA_DIR',str(tmp_path/'scratch'))
    monkeypatch.setenv('PRISM_CACHE_BYTES','1')
    monkeypatch.setenv('PRISM_RANGE_BLOCK_BYTES','65536')
    monkeypatch.setenv('PRISM_RANGE_CACHE_BYTES','131072')
    monkeypatch.setenv('PRISM_JOB_LEASE_SECONDS','90')
    monkeypatch.setattr(repository,'queue',lambda _: 'prism.test-ranges')
    monkeypatch.setattr(blobs,'local',lambda _:pytest.fail('Parquet query staged a whole S3 object'))
    path=tmp_path/'wide.parquet'
    pq.write_table(pa.table({f'c{i}':range(40000) for i in range(12)}),path,
                   row_group_size=4000,compression='NONE',use_dictionary=False)
    workspace='ranges-'+uuid4().hex
    with scope('owner',workspace),storage.use_catalog(tmp_path/'workspace.sqlite3'):
        item=blobs.put(path)
        assert item['size']>1_000_000
        client=blobs.client();original=client.get_object;requests=[]
        def get(**kwargs):
            assert kwargs['IfMatch']==item['etag']
            assert kwargs.get('VersionId')==item.get('version')
            assert kwargs['Range'].startswith('bytes=')
            response=original(**kwargs)
            assert response['ETag']==item['etag'] and response['ContentRange'].endswith('/'+str(item['size']))
            requests.append((kwargs['Range'],response['ContentLength']))
            return response
        monkeypatch.setattr(client,'get_object',get)
        try:
            job=repository.submit('demo',{})
            claimed=repository.claim(job['id']);assert claimed
            identifier=uuid4().hex
            with scope('owner',workspace,Attempt(job['id'],claimed['attempt'],identifier)),blobs.cache_scope():
                profile=storage.register('ranged',{'kind':'file','object':item})
                assert profile['rows']==40000
                assert profile['summary'][0]['median']==19999.5
                repository.finish(job['id'],claimed['attempt'],result={'dataset_id':identifier})
            assert repository.dataset_row(identifier)['published']
            with ranged._cache_lock:ranged._cache.clear();ranged._cache_bytes=0
            requests.clear()
            with blobs.cache_scope():
                if execution_engine=='polars':
                    source=polars_engine.source(identifier)
                    assert source.select('c0').head(5).collect()['c0'].to_list()==list(range(5))
                else:
                    with engine.session() as conn:
                        assert conn.execute(f'SELECT c0 FROM ({engine.source(identifier)}) ORDER BY c0 LIMIT 5').fetchall()==[(i,) for i in range(5)]
            assert requests and sum(size for _,size in requests)<item['size']//3
            assert not (tmp_path/'scratch'/'cache').exists()
            # Exercise the server's actual conditional-read enforcement too.
            monkeypatch.setattr(client,'get_object',original)
            with blobs.cache_scope(),pytest.raises(OSError):
                ranged.parquet({**item,'etag':'"stale-snapshot"'})
        finally:
            client.delete_object(Bucket=blobs.bucket(),Key=item['key'])
