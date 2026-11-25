import json
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import models,storage,execution,sql_analysis
from app.analysis import AnalysisConfig
from app.query_models import TableQuery, CrossFilter


@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY',raising=False)


def data():
    rng=np.random.default_rng(42)
    x=rng.normal(size=100);z=rng.normal(size=100)
    return storage.save('training',pd.DataFrame({'x':x,'z':z,'y':2*x+3*z,'note':['ok']*99+['last']}))


@pytest.mark.parametrize('method',['regression','kmeans','pca','isolation_forest','dbscan'])
def test_models_persist_full_rows_and_safe_restore(method):
    source=data()
    spec=AnalysisConfig(method=method,features=['x','z'],target='y',persist_model=True)
    result=sql_analysis.run(source['id'],spec)
    stored=models.get(result['model_id'])
    assert stored['artifact']['method']==method
    assert models.public(stored)['output_dataset_id']==result['output_dataset_id']
    output=execution.query(result['output_dataset_id'],TableQuery(limit=200))
    source_rows=execution.query(result['source_snapshot_dataset_id'],TableQuery(limit=200))
    key=result['row_id_column']
    assert len(output['rows'])==100
    assert [r[key] for r in output['rows']]==[r[key] for r in source_rows['rows']]
    assert [r['note'] for r in output['rows']]==['ok']*99+['last']
    assert all(r['analysis_status']=='predicted' for r in output['rows'])
    if method=='dbscan':
        with pytest.raises(HTTPException) as invalid: models.predict(result['model_id'],source['id'])
        assert invalid.value.status_code==422
    else:
        prediction=models.predict(result['model_id'],source['id'])
        new=execution.query(prediction['id'],TableQuery(limit=200))['rows']
        for name in ('analysis_prediction','analysis_cluster','analysis_PC1','analysis_anomaly_score'):
            if name in output['columns']:
                assert [r[name] for r in new]==pytest.approx([r[name] for r in output['rows']])


def test_invalid_rows_preserved_and_missing_predictor_rejected():
    source=data();result=models.train(source['id'],AnalysisConfig(method='regression',features=['x','z'],target='y'))
    target=storage.save('new',pd.DataFrame({'x':[1.,None,3.],'z':[2.,4.,np.inf]}))
    prediction=models.predict(result['model_id'],target['id'])
    rows=execution.query(prediction['id'],TableQuery())['rows']
    assert [r[prediction['row_id_column']] for r in rows]==[1,2,3]
    assert rows[0]['analysis_prediction']==pytest.approx(8)
    assert [r['analysis_status'] for r in rows]==['predicted','invalid_features','invalid_features']
    assert rows[1]['analysis_prediction'] is None
    bad=storage.save('missing',pd.DataFrame({'x':[1,2,3]}))
    with pytest.raises(HTTPException) as invalid: models.predict(result['model_id'],bad['id'])
    assert invalid.value.status_code==422


@pytest.mark.parametrize('selection', [None, ['x9','x2','x9']])
def test_saved_model_uses_the_report_predictors(selection):
    rng=np.random.default_rng(701)
    names=[f'x{i}' for i in range(10)]
    source=storage.save('predictor selection',pd.DataFrame(rng.normal(size=(40,10)),columns=names))
    options={'features':selection} if selection is not None else {}
    spec=AnalysisConfig(method='kmeans',persist_model=True,**options)
    result=sql_analysis.run(source['id'],spec)
    artifact=models.get(result['model_id'])['artifact']
    expected=['x9','x2'] if selection is not None else names[:8]
    assert artifact['configuration']['features']==artifact['features']==result['parameters']['features']==expected


def test_direct_model_training_rejects_explicitly_empty_predictors():
    source=data()
    with pytest.raises(HTTPException) as exc:
        models.train(source['id'],AnalysisConfig(method='kmeans',features=[]))
    assert exc.value.status_code==422


def test_artifact_tampering_and_identity_swap_are_rejected():
    source=data();result=models.train(source['id'],AnalysisConfig(method='regression',features=['x','z'],target='y'))
    identifier=result['model_id']
    with models.local_conn() as conn:
        raw=conn.execute('SELECT artifact FROM models WHERE id=?',(identifier,)).fetchone()[0]
        artifact=json.loads(raw);artifact['parameters']['intercept']=999
        payload=models.canonical(artifact)
        import hashlib
        conn.execute('UPDATE models SET artifact=?,digest=? WHERE id=?',(payload.decode(),hashlib.sha256(payload).hexdigest(),identifier))
    with pytest.raises(HTTPException) as corrupted: models.get(identifier)
    assert corrupted.value.status_code==409


def test_sample_training_still_produces_population_outputs():
    source=data()
    result=models.train(source['id'],AnalysisConfig(method='kmeans',features=['x','z'],execution_mode='sample',sample_size=20))
    assert result['model_training']['used_rows']==20
    assert storage.get(result['output_dataset_id'])['rows']==100
    assert models.list_models(20,0)[0]['training']['mode']=='sample'


def test_isolation_portable_interpreter_matches_sklearn():
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    source=data();spec=AnalysisConfig(method='isolation_forest',features=['x','z'])
    result=models.train(source['id'],spec)
    values=np.array([[r['x'],r['z']] for r in execution.query(source['id'],TableQuery(limit=200))['rows']])
    scaler=StandardScaler().fit(values)
    estimator=IsolationForest(contamination=.05,random_state=42,n_estimators=100,n_jobs=1).fit(scaler.transform(values))
    predicted=models.infer(models.get(result['model_id'])['artifact'],values)
    assert predicted['anomaly_score']==pytest.approx(estimator.score_samples(scaler.transform(values)),abs=1e-12)
    assert predicted['label'].tolist()==estimator.predict(scaler.transform(values)).tolist()


def test_row_identifier_avoids_existing_columns_and_snapshot_has_lineage():
    source=storage.save('collision',pd.DataFrame({'__prism_row_id':range(10),'x':range(10),'z':range(10,20),'y':range(20,30)}))
    result=models.train(source['id'],AnalysisConfig(method='regression',features=['x','z'],target='y'))
    assert result['row_id_column']!='__prism_row_id'
    assert models.get(result['model_id'])['artifact']['source_dataset_id']==source['id']


def test_saved_regression_handles_correlated_different_units():
    rng=np.random.default_rng(9)
    a=rng.normal(size=1000);b=.8*a+rng.normal(size=1000)*.2
    source=storage.save('units',pd.DataFrame({'large':1e9*a,'small':b,'constant':3.,'y':a+2*b}))
    result=models.train(source['id'],AnalysisConfig(method='regression',features=['large','small','constant'],target='y'))
    parameters=models.get(result['model_id'])['artifact']['parameters']
    assert parameters['coefficients']==pytest.approx([1e-9,2,0],abs=1e-12)
    output=execution.query(result['output_dataset_id'],TableQuery(limit=1000))['rows']
    assert [row['analysis_prediction'] for row in output]==pytest.approx([row['y'] for row in output],abs=1e-10)


@pytest.mark.parametrize('method',['kmeans','pca'])
def test_large_incremental_artifact_includes_one_row_tail(method):
    count=13*8192+1
    x=np.arange(count,dtype=float)
    source=storage.save('large',pd.DataFrame({'x':x,'z':np.sin(x/20)}))
    result=models.train(source['id'],AnalysisConfig(method=method,features=['x','z']))
    assert result['model_training']['used_rows']==count
    assert storage.get(result['output_dataset_id'])['rows']==count
    # OFFSET over an unordered parallel scan is not a row identity. Locate the
    # materialized snapshot's final ID explicitly, regardless of query engine.
    row_id=result['row_id_column']
    rows=execution.query(result['output_dataset_id'],TableQuery(filters=[CrossFilter(column=row_id,operator='in',values=[str(count)])]))['rows']
    assert len(rows)==1
    tail=rows[0]
    assert tail[row_id]==count
    assert tail['analysis_status']=='predicted'
    from app import engine
    output=engine.source(result['output_dataset_id'])
    snapshot=engine.source(result['source_snapshot_dataset_id'])
    key=engine.ident(row_id)
    with engine.session() as conn:
        totals=conn.execute(f'SELECT count(*),count(DISTINCT {key}),min({key}),max({key}) FROM ({output})').fetchone()
        assert totals==(count,count,1,count)
        # Every output ID must refer to exactly the same immutable snapshot row,
        # including the final one-row batch; source scan order is immaterial.
        mismatches=conn.execute(f'''SELECT count(*) FROM ({snapshot}) s FULL JOIN ({output}) o ON s.{key}=o.{key}
            WHERE s.{key} IS NULL OR o.{key} IS NULL OR s.x IS DISTINCT FROM o.x OR s.z IS DISTINCT FROM o.z''').fetchone()[0]
        assert mismatches==0


def test_signing_key_concurrent_creation_is_atomic():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        keys=list(pool.map(lambda _:models.signing_key(),range(32)))
    assert len(set(keys))==1
    assert len(keys[0])==48
    assert (storage.catalog_path().parent/'.model-signing-key').stat().st_mode & 0o777 == 0o600


def test_failed_local_artifact_save_rolls_back_derived_files(monkeypatch):
    source=data()
    original=set((storage.catalog_path().parent/'files').glob('*.parquet'))
    def fail(*_): raise HTTPException(503,'unavailable')
    monkeypatch.setattr(models,'save_artifact',fail)
    with pytest.raises(HTTPException): models.train(source['id'],AnalysisConfig(method='regression',features=['x','z'],target='y'))
    assert [d['id'] for d in storage.list_datasets()]==[source['id']]
    assert set((storage.catalog_path().parent/'files').glob('*.parquet'))==original


def test_signed_artifact_cannot_be_rebound_to_another_model_id():
    source=data();result=models.train(source['id'],AnalysisConfig(method='regression',features=['x','z'],target='y'))
    with models.local_conn() as conn:
        conn.execute("INSERT INTO models(id,name,artifact,digest,signature) SELECT 'copied',name,artifact,digest,signature FROM models WHERE id=?",(result['model_id'],))
    with pytest.raises(HTTPException) as rejected: models.get('copied')
    assert rejected.value.status_code==409


def test_cluster_signing_key_is_required_and_has_minimum_length(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','cluster')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY',raising=False)
    with pytest.raises(HTTPException) as missing: models.signing_key()
    assert missing.value.status_code==503
    monkeypatch.setenv('PRISM_MODEL_SIGNING_KEY','too-short')
    with pytest.raises(HTTPException) as short: models.signing_key()
    assert short.value.status_code==503
    key='service-generated-test-key-0123456789'
    monkeypatch.setenv('PRISM_MODEL_SIGNING_KEY',key)
    assert models.signing_key()==key.encode()
    assert models.signing_key()==key.encode()
    assert not (storage.catalog_path().parent/'.model-signing-key').exists()

@pytest.mark.parametrize('method',['descriptive','normality','regression','kmeans','pca','isolation_forest','dbscan'])
def test_default_analysis_repeats_without_creating_snapshot_datasets(method):
    source=data()
    def stored_datasets():
        with storage.connect() as conn:return [tuple(row) for row in conn.execute('SELECT id,definition FROM datasets ORDER BY id')]
    before=stored_datasets()
    files_before={str(p):p.stat().st_size for p in storage.catalog_path().parent.rglob('*.parquet')}
    request=AnalysisConfig(method=method,features=['x','z'],target='y')
    for _ in range(2):
        result=sql_analysis.run(source['id'],request)
        assert result['dataset_id']==source['id'] and result['basis']
        assert 'model_id' not in result and 'source_snapshot_dataset_id' not in result and 'output_dataset_id' not in result
    assert stored_datasets()==before
    assert {str(p):p.stat().st_size for p in storage.catalog_path().parent.rglob('*.parquet')}==files_before


def test_sample_training_uses_complete_rows_before_reservoir():
    rng=np.random.default_rng(42)
    x=np.full(12000,np.nan);x[-50:]=rng.normal(size=50)
    source=storage.save('sparse model',pd.DataFrame({'x':x,'z':rng.normal(size=12000)}))
    result=models.train(source['id'],AnalysisConfig(method='kmeans',features=['x','z'],execution_mode='sample',sample_size=50))
    assert result['model_training']['used_rows']==50
