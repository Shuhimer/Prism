from uuid import uuid4
import pytest
from fastapi import HTTPException
from ..support.cluster import wait


def test_persisted_model_prediction_cross_api_and_tamper(cluster):
    from app.cluster import db
    workspace=uuid4().hex
    with cluster['client'](workspace) as a,cluster['client'](workspace,18081) as b,cluster['client']('other-'+workspace) as other:
        source=wait(a,a.post('/api/datasets',files={'file':('fit.csv',b'x,z,y\n1,4,14\n2,3,13\n3,1,9\n4,6,26\n5,2,16\n6,9,39\n')}))['result']['dataset_id']
        run=wait(b,a.post(f'/api/datasets/{source}/analysis',json={'method':'regression','features':['x','z'],'target':'y','persist_model':True}))['result']['analysis']
        identifier=run['model_id']
        meta=b.get('/api/models/'+identifier);assert meta.status_code==200,meta.text
        assert meta.json()['inference_supported']
        assert b.get('/api/models').json()[0]['id']==identifier
        assert other.get('/api/models/'+identifier).status_code==404
        output=b.get('/api/datasets/'+run['output_dataset_id']).json();assert output['rows']==6
        snapshot=b.get('/api/datasets/'+run['source_snapshot_dataset_id']).json();assert snapshot['rows']==6
        assert run['output_dataset_id']!=run['source_snapshot_dataset_id']!=source
        predicted=wait(a,b.post('/api/models/'+identifier+'/predict',json={'dataset_id':source}))['result']['dataset_id']
        rows=wait(a,b.post('/api/datasets/'+predicted+'/query',json={}))['result']['value']['rows']
        assert [r['analysis_prediction'] for r in rows]==pytest.approx([r['y'] for r in rows])
        assert [r[run['row_id_column']] for r in rows]==list(range(1,7))
        assert other.post('/api/models/'+identifier+'/predict',json={'dataset_id':source}).status_code==404
        with db.connection() as conn:
            original=conn.execute('SELECT signature FROM prism_models WHERE workspace=%s AND id=%s',(workspace,identifier)).fetchone()['signature']
            conn.execute("UPDATE prism_models SET signature='corrupt' WHERE workspace=%s AND id=%s",(workspace,identifier))
        try: assert b.get('/api/models/'+identifier).status_code==409
        finally:
            with db.connection() as conn: conn.execute('UPDATE prism_models SET signature=%s WHERE workspace=%s AND id=%s',(original,workspace,identifier))


def test_model_retry_uses_stable_child_ids_and_fences_publication(cluster,monkeypatch,tmp_path):
    from app import storage,models
    from app.analysis import AnalysisConfig
    from app.cluster import repository,db,blobs
    from app.cluster.context import scope,Attempt
    workspace=uuid4().hex
    with cluster['client'](workspace) as client:
        source=wait(client,client.post('/api/datasets',files={'file':('fit.csv',b'x,z,y\n1,4,14\n2,3,13\n3,1,9\n4,6,26\n5,2,16\n6,9,39\n')}))['result']['dataset_id']
    monkeypatch.setenv('DATA_VIZ_DATA_DIR',str(tmp_path/'worker-data'))
    monkeypatch.setattr(repository,'queue',lambda _: 'prism.test-model-fencing')
    spec=AnalysisConfig(method='regression',features=['x','z'],target='y')
    with scope('owner',workspace):
        job=repository.submit('analysis',{'identifier':source,'spec':spec.model_dump()})
        first=repository.claim(job['id'])
        with scope('owner',workspace,Attempt(job['id'],first['attempt'],'base-result')),storage.use_catalog(tmp_path/'first'/'catalog.sqlite3'),blobs.cache_scope():
            initial=models.train(source,spec)
        with pytest.raises(HTTPException) as hidden: models.get(initial['model_id'])
        assert hidden.value.status_code==404
        # Expire and reclaim in one transaction so a live dispatcher cannot recover the job in between.
        with db.connection() as conn:
            conn.execute("UPDATE prism_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",(job['id'],))
            second=repository.claim(job['id'])
        with scope('owner',workspace,Attempt(job['id'],second['attempt'],'base-result')),storage.use_catalog(tmp_path/'second'/'catalog.sqlite3'),blobs.cache_scope():
            retry=models.train(source,spec)
            assert retry['model_id']==initial['model_id']
            assert retry['output_dataset_id']==initial['output_dataset_id']
            assert retry['source_snapshot_dataset_id']==initial['source_snapshot_dataset_id']
            repository.finish(job['id'],second['attempt'],result={'analysis':retry})
        assert models.get(retry['model_id'])['fence']==second['attempt']
        with scope('owner',workspace,Attempt(job['id'],first['attempt'],'base-result')):
            with pytest.raises(repository.LostLease): models.save_artifact(retry['model_id'],'stale',models.get(retry['model_id'])['artifact'])
        published=[d for d in repository.datasets() if d['id'] in {retry['source_snapshot_dataset_id'],retry['output_dataset_id']}]
        assert len(published)==2
