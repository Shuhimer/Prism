from .features.analytics.estimators import kmeans_options,isolation_options,neighbor_options,validate as validate_estimator
"""Service-created, authenticated JSON models and complete snapshot predictions.

No Python objects are deserialized. Fitted parameters are allowlisted, validated,
HMAC authenticated and interpreted by bounded NumPy operations. A materialized
snapshot gives every source row a stable identifier, including invalid rows.
"""
from contextlib import contextmanager
import hashlib
import hmac
import importlib.metadata
import json
import math
import os
import secrets
from pathlib import Path
from uuid import uuid4, uuid5, NAMESPACE_URL

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import engine as e, storage
from .cluster.context import enabled, identity, attempt

router = APIRouter(prefix='/api/models', tags=['models'])
KINDS = {'regression', 'kmeans', 'pca', 'isolation_forest', 'dbscan'}
MAX_ARTIFACT_BYTES = 16 * 1024**2
SCHEMA = '''
CREATE TABLE IF NOT EXISTS prism_models (
 workspace TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL,artifact JSONB NOT NULL,
 digest TEXT NOT NULL,signature TEXT NOT NULL,origin_job TEXT NOT NULL REFERENCES prism_jobs(id),
 fence INTEGER NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),PRIMARY KEY(workspace,id));
CREATE INDEX IF NOT EXISTS prism_models_workspace ON prism_models(workspace,created_at DESC);
'''


def migrate(conn):
    conn.execute(SCHEMA)


def signing_key():
    configured = os.environ.get('PRISM_MODEL_SIGNING_KEY')
    if configured:
        if len(configured.encode()) < 32:
            raise HTTPException(503, '모델 서명 키는 32바이트 이상이어야 합니다.')
        return configured.encode()
    if enabled():
        raise HTTPException(503, 'PRISM_MODEL_SIGNING_KEY 모델 서명 키를 구성해 주세요.')
    path = storage.catalog_path().parent / '.model-signing-key'
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        import tempfile
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as temporary:
            temporary.write(secrets.token_bytes(48));temporary.flush();os.fsync(temporary.fileno())
            candidate=Path(temporary.name)
        try:
            os.chmod(candidate,0o600)
            try: os.link(candidate,path)
            except FileExistsError: pass
        finally: candidate.unlink(missing_ok=True)
    key = path.read_bytes()
    if len(key) < 32:
        raise HTTPException(503, '로컬 모델 서명 키를 복원해 주세요.')
    return key


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def checked_artifact(value):
    """Verify sizes/shapes and allowlisted numeric parameters before interpretation."""
    if not isinstance(value, dict) or value.get('schema_version') not in {1,2} or value.get('method') not in KINDS:
        raise HTTPException(409, '지원하지 않는 모델 형식입니다.')
    features = value.get('features')
    if not isinstance(features, list) or not 1 <= len(features) <= 30 or len(set(features)) != len(features) or any(not isinstance(v, str) for v in features):
        raise HTTPException(409, '모델 변수 정의가 올바르지 않습니다.')
    n = len(features)
    if value['schema_version']==1 and isinstance(value.get('parameters'),dict) and {'normalized_ols','preconditioning'} & value['parameters'].keys():
        raise HTTPException(409,'Portable coordinate preprocessing requires model artifact version 2.')
    def array(key, shape):
        try:
            data = np.asarray(value['parameters'][key], dtype=float)
            if data.shape != shape or not np.isfinite(data).all(): raise ValueError()
            return data
        except (ValueError, TypeError, KeyError):
            raise HTTPException(409, '모델 매개변수의 크기나 수치가 올바르지 않습니다.') from None
    method = value['method']
    if method == 'regression':
        if 'normalized_ols' in value['parameters']:
            from .features.analytics.portable_linear import validate
            validate(value['parameters'],n)
        else:
            array('coefficients', (n,)); array('intercept', ())
    elif method != 'dbscan':
        array('mean', (n,))
        if np.any(array('scale', (n,)) <= 0): raise HTTPException(409, '모델 표준화 정의가 올바르지 않습니다.')
        if 'preconditioning' in value['parameters']:
            conditioning=value['parameters']['preconditioning']
            if not isinstance(conditioning,dict):raise HTTPException(409,'Invalid portable preprocessing state.')
            try:
                for name in ['anchor','prescale']:
                    vector=np.asarray(conditioning[name],dtype=float)
                    if vector.shape!=(n,) or not np.isfinite(vector).all() or name=='prescale' and np.any(vector<=0):
                        raise ValueError()
            except (KeyError,TypeError,ValueError,OverflowError):
                raise HTTPException(409,'Invalid portable preprocessing state.') from None
        if method == 'kmeans':
            centers = value['parameters'].get('centers', [])
            if not 2 <= len(centers) <= 12: raise HTTPException(409, '군집 수가 올바르지 않습니다.')
            array('centers', (len(centers), n))
        elif method == 'pca':
            components=value['parameters'].get('components',[])
            if not isinstance(components,(list,tuple)) or not 1<=len(components)<=min(10,n):raise HTTPException(409,'Invalid PCA component count')
            array('components', (len(components),n)); array('pca_mean', (n,))
        elif method == 'isolation_forest':
            trees = value['parameters'].get('trees', [])
            if not isinstance(trees,list) or not 1 <= len(trees) <= 100: raise HTTPException(409, '모델 트리 수가 올바르지 않습니다.')
            array('offset', ())
            samples = value['parameters'].get('max_samples',0)
            if not isinstance(samples,int) or not 2 <= samples <= 256: raise HTTPException(409, '모델 표본 수가 올바르지 않습니다.')
            for tree in trees:
                count = len(tree.get('left',[]))
                if not 1 <= count <= 511: raise HTTPException(409, '모델 트리 크기가 올바르지 않습니다.')
                if any(len(tree.get(key,[])) != count for key in ('right','feature','threshold','samples')): raise HTTPException(409, '모델 트리 배열이 일치하지 않습니다.')
                if not np.isfinite(np.asarray(tree['threshold'], dtype=float)).all(): raise HTTPException(409, '모델 임계값이 올바르지 않습니다.')
                for i,(left,right,feature,samples) in enumerate(zip(tree['left'],tree['right'],tree['feature'],tree['samples'])):
                    if not isinstance(samples,int) or not 1 <= samples <= 256: raise HTTPException(409, '모델 leaf가 올바르지 않습니다.')
                    if left == right == -1: continue
                    if not isinstance(left,int) or not isinstance(right,int) or not i < left < count or not i < right < count or not isinstance(feature,int) or not 0 <= feature < n:
                        raise HTTPException(409, '모델 트리 경로가 올바르지 않습니다.')
    return value


@contextmanager
def local_conn():
    with storage.connect() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS models (id TEXT PRIMARY KEY,name TEXT,artifact TEXT,digest TEXT,signature TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
        yield conn


def guard_dataset_lifecycle(conn,artifact):
    from . import assets
    assets.lock(conn)
    for key in ('source_dataset_id','source_snapshot_dataset_id','output_dataset_id'):
        identifier=artifact.get(key)
        if identifier and (assets.hidden(conn,'dataset',identifier) or assets.hidden(conn,'managed_source',identifier)):
            raise HTTPException(409,'A model dataset was deleted while training. Retry with an available dataset.')


def save_artifact(identifier, name, artifact):
    checked_artifact(artifact)
    from . import accounts
    with accounts.connection():pass  # Ensure local lifecycle tables exist before the write transaction.
    payload = canonical(artifact)
    if len(payload) > MAX_ARTIFACT_BYTES: raise HTTPException(413, '모델 artifact 한도를 초과했습니다.')
    digest = hashlib.sha256(payload).hexdigest()
    signature = hmac.new(signing_key(), canonical({'workspace':identity().workspace,'id':identifier,'artifact':artifact}), hashlib.sha256).hexdigest()
    if enabled():
        from .cluster import db, repository
        from psycopg.types.json import Jsonb
        job = attempt()
        with db.connection() as conn:
            repository.guard(conn)
            guard_dataset_lifecycle(conn,artifact)
            prior = conn.execute('SELECT origin_job FROM prism_models WHERE workspace=%s AND id=%s',(identity().workspace,identifier)).fetchone()
            if prior and prior['origin_job'] != job.job_id: raise HTTPException(409, '모델 ID 충돌입니다.')
            conn.execute('''INSERT INTO prism_models(workspace,id,name,artifact,digest,signature,origin_job,fence)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(workspace,id) DO UPDATE SET
                artifact=excluded.artifact,digest=excluded.digest,signature=excluded.signature,fence=excluded.fence''',
                (identity().workspace,identifier,name,Jsonb(artifact),digest,signature,job.job_id,job.fence))
    else:
        with local_conn() as conn:
            guard_dataset_lifecycle(conn,artifact)
            conn.execute('INSERT INTO models(id,name,artifact,digest,signature) VALUES (?,?,?,?,?)',(identifier,name,payload.decode(),digest,signature))
    return identifier


def get(identifier):
    if enabled():
        from .cluster import db
        with db.connection() as conn:
            row = conn.execute('''SELECT m.* FROM prism_models m JOIN prism_jobs j ON j.id=m.origin_job
                WHERE m.workspace=%s AND m.id=%s AND j.status='succeeded' AND j.attempt=m.fence''',(identity().workspace,identifier)).fetchone()
    else:
        with local_conn() as conn:
            value = conn.execute('SELECT id,name,artifact,digest,signature,created_at FROM models WHERE id=?',(identifier,)).fetchone()
        row = dict(zip(('id','name','artifact','digest','signature','created_at'),value)) if value else None
        if row: row['artifact'] = json.loads(row['artifact'])
    if not row: raise HTTPException(404, '모델이 없습니다.')
    try: payload = canonical(row['artifact'])
    except (ValueError, TypeError): raise HTTPException(409, '모델 형식이 손상되었습니다.') from None
    if len(payload)>MAX_ARTIFACT_BYTES or not hmac.compare_digest(hashlib.sha256(payload).hexdigest(),row['digest']) or not hmac.compare_digest(hmac.new(signing_key(),canonical({'workspace':identity().workspace,'id':identifier,'artifact':row['artifact']}),hashlib.sha256).hexdigest(),row['signature']):
        raise HTTPException(409, '모델 무결성 검증에 실패했습니다.')
    checked_artifact(row['artifact'])
    return row


def public(row):
    artifact = row['artifact']
    return {'id':row['id'],'name':row['name'],'created_at':str(row['created_at']),'method':artifact['method'],
            'features':artifact['features'],'training':artifact['training'],'inference_supported':artifact['method']!='dbscan',
            'source_dataset_id':artifact['source_dataset_id'],'source_snapshot_dataset_id':artifact['source_snapshot_dataset_id'],
            'output_dataset_id':artifact['output_dataset_id'],'row_id_column':artifact['row_id_column'],'versions':artifact['versions']}


@router.get('')
def list_models(limit:int=Query(20,ge=1,le=100),offset:int=Query(0,ge=0)):
    if enabled():
        from .cluster import db
        with db.connection() as conn:
            rows=conn.execute("""SELECT m.id FROM prism_models m JOIN prism_jobs j ON j.id=m.origin_job
                WHERE m.workspace=%s AND j.status='succeeded' AND j.attempt=m.fence ORDER BY m.created_at DESC,m.id LIMIT %s OFFSET %s""",(identity().workspace,limit,offset)).fetchall()
        ids=[row['id'] for row in rows]
    else:
        with local_conn() as conn: ids=[r[0] for r in conn.execute('SELECT id FROM models ORDER BY created_at DESC,id LIMIT ? OFFSET ?',(limit,offset))]
    return [public(get(identifier)) for identifier in ids]


@router.get('/{identifier}')
def read_model(identifier:str):
    return public(get(identifier))


class PredictBody(BaseModel):
    dataset_id:str


@router.post('/{identifier}/predict')
def submit_prediction(identifier:str,body:PredictBody):
    row=get(identifier)
    if row['artifact']['method']=='dbscan': raise HTTPException(422, 'DBSCAN은 새 데이터 추론을 정의하지 않습니다. 학습 결과 데이터셋을 사용하세요.')
    storage.get(body.dataset_id)
    if enabled():
        from .cluster import repository
        job=repository.submit('predict',{'model_id':identifier,'identifier':body.dataset_id})
    else:
        from . import jobs
        job=jobs.submit('predict',predict,identifier,body.dataset_id)
    return JSONResponse(job,status_code=202)


def snapshot(identifier, prefix):
    profile=storage.get(identifier)
    column='__prism_row_id'
    names={c['name'] for c in profile['columns']}
    while column in names: column='_'+column
    folder=storage.catalog_path().parent/'files';folder.mkdir(parents=True,exist_ok=True)
    path=folder/(uuid4().hex+'.parquet')
    try:
        with e.session() as conn:
            conn.execute('SET threads=1');conn.execute('SET preserve_insertion_order=true')
            batch_rows=max(1,min(8192,262144//(len(names)+1)))
            reader=conn.execute(f'SELECT row_number() OVER ()::BIGINT AS {e.ident(column)},* FROM ({e.source(identifier)})').fetch_record_batch(rows_per_batch=batch_rows)
            with storage.atomic_path(path) as partial, pq.ParquetWriter(partial,reader.schema,compression='zstd') as writer:
                for batch in reader: writer.write_batch(batch,row_group_size=batch_rows)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path,column,profile


def batches(path,columns=None,batch_size=8192):
    file=pq.ParquetFile(path)
    width=len(columns) if columns else len(file.schema_arrow)
    # Wide output snapshots use smaller batches, while model feature-only passes
    # preserve the existing 8,192-row incremental-learning semantics.
    size=batch_size if columns is not None and width<=32 else min(batch_size,max(1,262144//max(1,width)))
    yield from file.iter_batches(batch_size=size,columns=columns)


def numeric_batch(batch,features):
    import pandas as pd
    frame=batch.to_pandas()
    data=np.column_stack([pd.to_numeric(frame[name],errors='coerce').to_numpy(dtype=float,na_value=np.nan) for name in features])
    return data,np.isfinite(data).all(axis=1)


def training_data(path,features,request):
    # Reservoir is deterministic over the immutable, single-threaded snapshot.
    names=list(features)+([request.target] if request.method=='regression' else [])
    if request.execution_mode=='sample':
        with e.session() as conn:
            conn.execute('SET threads=1')
            valid=' AND '.join(f'{e.finite(n)} IS NOT NULL' for n in names)
            query=f'SELECT {",".join(e.ident(n) for n in names)} FROM (SELECT * FROM read_parquet({e.literal(path)}) WHERE {valid}) AS complete_training_rows USING SAMPLE reservoir({request.sample_size} ROWS) REPEATABLE(42)'
            frame=conn.execute(query).fetchdf()
        data=frame.apply(__import__('pandas').to_numeric,errors='coerce').to_numpy(dtype=float)
        data=data[np.isfinite(data).all(axis=1)]
        return data
    pieces=[]
    for batch in batches(path,names):
        data,valid=numeric_batch(batch,names);pieces.append(data[valid])
        if sum(len(p) for p in pieces)>100000: raise HTTPException(422, '이 모델의 저장 학습은 100,000행 이하 또는 명시적 표본을 사용하세요.')
    return np.concatenate(pieces) if pieces else np.empty((0,len(names)))


def fit(path,features,request,rows):
    """Fit portable parameters; large exact KMeans/PCA use bounded incremental batches."""
    from sklearn.preprocessing import StandardScaler
    from .features.analytics.stable_coordinates import from_bounds,precondition,fit_portable
    method=request.method
    incremental=rows>100000 and request.execution_mode=='exact' and method in {'kmeans','pca'}
    if method=='regression' and request.execution_mode=='exact':
        from .features.analytics.streamed_ols import fit_sql
        with e.session() as conn:
            fit=fit_sql(conn,f'SELECT * FROM read_parquet({e.literal(path)})',features,request.target,hyperparameters=request.hyperparameters)
        if fit['rows']<max(5,len(features)+2): raise HTTPException(422,'모델을 저장할 유효 행이 부족합니다.')
        from .features.analytics.portable_linear import parameters
        return parameters(fit),fit['rows'],None
    if incremental:
        from .features.analytics.estimators import validate_incremental_options
        validate_incremental_options(request)
        from sklearn.cluster import MiniBatchKMeans
        from sklearn.decomposition import IncrementalPCA
        expressions=[e.finite(name) for name in features]
        valid=' AND '.join(f'{value} IS NOT NULL' for value in expressions)
        terms=[term for expression in expressions for term in [f'min({expression})',f'max({expression})']]
        with e.session() as connection:
            bounds=connection.execute(f'SELECT {",".join(terms)} FROM read_parquet({e.literal(path)}) WHERE {valid}').fetchone()
        if any(value is None for value in bounds):raise HTTPException(422,'No complete finite observations for model preprocessing.')
        conditioning=from_bounds(bounds[::2],bounds[1::2])
        scaler=StandardScaler();used=0
        for batch in batches(path,features):
            data,valid=numeric_batch(batch,features);data=data[valid]
            if len(data): scaler.partial_fit(precondition(data,conditioning));used+=len(data)
        minimum=request.k if method=='kmeans' else request.hyperparameters.pca_components
        if used<max(5,minimum): raise HTTPException(422,'모델을 저장할 유효 행이 부족합니다.')
        model=MiniBatchKMeans(**kmeans_options(request,True)) if method=='kmeans' else IncrementalPCA(n_components=request.hyperparameters.pca_components,batch_size=request.hyperparameters.batch_size)
        for epoch in range(request.hyperparameters.kmeans_batch_passes if method=='kmeans' else 1):
            pending=np.empty((0,len(features)))
            for batch in batches(path,features,request.hyperparameters.batch_size):
                data,valid=numeric_batch(batch,features);data=data[valid]
                if not len(data):continue
                scaled=scaler.transform(precondition(data,conditioning))
                if len(pending)>=minimum and len(scaled)>=minimum:
                    model.partial_fit(pending);pending=scaled
                else:pending=np.concatenate([pending,scaled])
            if len(pending):model.partial_fit(pending)
    else:
        data=training_data(path,features,request)
        if len(data)<5: raise HTTPException(422,'모델을 저장할 유효 행이 부족합니다.')
        used=len(data)
        if method=='regression':
            from .features.analytics.streamed_ols import fit_sql
            from .features.analytics.portable_linear import parameters
            with e.session() as connection:
                connection.register('portable_selected_training',pa.table({name:data[:,i] for i,name in enumerate([*features,request.target])}))
                fitted=fit_sql(connection,'SELECT * FROM portable_selected_training',features,request.target,hyperparameters=request.hyperparameters)
            return parameters(fitted),used,None
        scaled,preparation=fit_portable(data)
        conditioning={key:preparation[key] for key in ['anchor','prescale']}
        if method=='kmeans':
            from sklearn.cluster import KMeans
            if request.k>len(np.unique(scaled,axis=0)): raise HTTPException(422,'고유 관측값보다 군집이 많습니다.')
            model=KMeans(**kmeans_options(request)).fit(scaled)
        elif method=='pca':
            from sklearn.decomposition import PCA
            from .features.analytics.estimators import pca_options
            model=PCA(**pca_options(request.hyperparameters)).fit(scaled)
        elif method=='isolation_forest':
            from sklearn.ensemble import IsolationForest
            model=IsolationForest(**isolation_options(request,len(scaled))).fit(scaled)
        else:
            from sklearn.cluster import DBSCAN
            if request.execution_mode!='exact' or rows>10000: raise HTTPException(422,'DBSCAN 전체 행 결과 저장은 10,000행 이하 exact 분석만 지원합니다.')
            labels=DBSCAN(eps=request.eps,min_samples=request.min_samples,**neighbor_options(request.hyperparameters)).fit_predict(scaled)
            return {},used,labels
    parameters={'mean':scaler.mean_.tolist() if incremental else preparation['mean'],
                'scale':scaler.scale_.tolist() if incremental else preparation['scale'],
                'preconditioning':conditioning}
    if method=='kmeans': parameters['centers']=model.cluster_centers_.tolist()
    elif method=='pca': parameters.update(components=model.components_.tolist(),pca_mean=model.mean_.tolist())
    elif method=='isolation_forest':
        trees=[]
        for estimator,feature_map in zip(model.estimators_,model.estimators_features_):
            tree=estimator.tree_;features_array=[int(feature_map[f]) if f>=0 else -2 for f in tree.feature]
            trees.append({'left':tree.children_left.tolist(),'right':tree.children_right.tolist(),'feature':features_array,'threshold':tree.threshold.tolist(),'samples':tree.n_node_samples.tolist()})
        parameters.update(trees=trees,max_samples=int(model.max_samples_),offset=float(model.offset_))
    return parameters,used,None


def average_path(n):
    n=np.asarray(n,dtype=float)
    return np.where(n<=1,0,np.where(n==2,1,2*(np.log(np.maximum(n-1,1))+np.euler_gamma)-2*(n-1)/np.maximum(n,1)))


def infer(artifact,data):
    method=artifact['method'];p=artifact['parameters']
    if method=='regression':
        if 'normalized_ols' in p:
            from .features.analytics.portable_linear import predict
            return {'prediction':predict(p,data)}
        from .features.analytics.finite_affine import dot
        return {'prediction':dot(data,p['coefficients'],p['intercept'])}
    if 'preconditioning' in p and len(data):
        from .features.analytics.stable_coordinates import transform_portable
        scaled=transform_portable(data,{**p['preconditioning'],'mean':p['mean'],'scale':p['scale']})
    else:
        scaled=(data-np.array(p['mean']))/np.array(p['scale'])
    if method=='kmeans':
        from .features.analytics.nearest_centers import assign
        return {'cluster':assign(scaled,p['centers'])}
    if method=='pca':
        projected=(scaled-np.array(p['pca_mean']))@np.array(p['components']).T
        return {f'PC{i+1}':projected[:,i] for i in range(projected.shape[1])}
    if method=='isolation_forest':
        scaled=scaled.astype(np.float32)
        depth=np.zeros(len(data))
        for tree in p['trees']:
            nodes=np.zeros(len(data),dtype=int);steps=np.zeros(len(data));left=np.array(tree['left']);right=np.array(tree['right']);feature=np.array(tree['feature']);threshold=np.array(tree['threshold'])
            for _ in range(512):
                active=left[nodes]!=-1
                if not active.any(): break
                rows=np.flatnonzero(active);current=nodes[rows]
                nodes[rows]=np.where(scaled[rows,feature[current]]<=threshold[current],left[current],right[current]);steps[rows]+=1
            depth+=steps+average_path(np.array(tree['samples'])[nodes])
        denominator=len(p['trees'])*float(average_path(p['max_samples']))
        score=-(2**(-depth/denominator))
        return {'anomaly_score':score,'label':np.where(score-p['offset']>=0,1,-1)}
    raise HTTPException(422,'이 모델은 새 데이터 추론을 지원하지 않습니다.')


def write_output(path,artifact,row_id,dbscan_labels=None):
    output=path.with_name(uuid4().hex+'.parquet');partial=output.with_name(output.name+'.partial');writer=None;ordinal=0
    source_names=pq.ParquetFile(path).schema_arrow.names
    def safe_name(name):
        candidate='analysis_'+name
        while candidate in source_names: candidate='_'+candidate
        return candidate
    result_names={name:safe_name(name) for name in ({'status','prediction','cluster','anomaly_score','label'}|{f'PC{i+1}' for i in range(10)})}
    try:
        for batch in batches(path):
            data,valid=numeric_batch(batch,artifact['features'])
            if artifact['method']=='dbscan':
                count=int(valid.sum());predictions={'cluster':dbscan_labels[ordinal:ordinal+count]};ordinal+=count
            else: predictions=infer(artifact,data[valid])
            prediction_valid=np.ones(int(valid.sum()),dtype=bool)
            for prediction in predictions.values():prediction_valid &= np.isfinite(prediction)
            output_valid=valid.copy();output_valid[valid]=prediction_valid
            status=np.where(valid,'predicted','invalid_features').astype(object);status[valid & ~output_valid]='unrepresentable_prediction'
            table=pa.Table.from_batches([batch])
            table=table.append_column(result_names['status'],pa.array(status))
            for name,prediction in predictions.items():
                values=np.full(len(data),np.nan);values[valid]=prediction
                table=table.append_column(result_names[name],pa.array(values,mask=~output_valid))
            if writer is None: writer=pq.ParquetWriter(partial,table.schema,compression='zstd')
            writer.write_table(table)
        if writer: writer.close();writer=None
        if partial.exists(): os.replace(partial,output)
    except BaseException:
        if writer:
            try: writer.close()
            except Exception: pass
        partial.unlink(missing_ok=True);output.unlink(missing_ok=True);raise
    return output,result_names


def register_file(path,name,key,lineage=None):
    definition={'kind':'file','path':str(path.relative_to(storage.catalog_path().parent))}
    if lineage: definition['lineage']=lineage
    return storage.register(name,definition,result_key=key)


def train(identifier,request):
    if request.method not in KINDS: raise HTTPException(422,'모델 저장은 회귀·군집·PCA·이상치 분석에서 지원합니다.')
    signing_key()  # fail before expensive work if deployment is not configured
    profile=storage.get(identifier)
    if request.execution_mode=='auto':
        from .features.analytics.scope import policy
        limits=policy(request)
        mode='exact' if limits['streamed'] or profile['rows']<=min(limits['source_limit'] or 100000,limits['valid_limit'] or 100000) else 'sample'
        request=request.model_copy(update={'execution_mode':mode,'sample_size':min(request.sample_size,limits['sample_limit'])})
    numeric=[c['name'] for c in profile['columns'] if c['numeric']]
    from .features.analytics.feature_policy import numeric_features,numeric_feature_count_error
    features=numeric_features(request,numeric)
    count_error=numeric_feature_count_error(request.method,features)
    if count_error: raise HTTPException(422,count_error)
    validate_estimator(request,features)
    if any(f not in numeric for f in features): raise HTTPException(422,'모델 수치형 변수를 확인해 주세요.')
    if request.method=='regression' and (request.target not in numeric or request.target in features): raise HTTPException(422,'회귀 목표 변수를 확인해 주세요.')
    if request.method=='dbscan' and (request.execution_mode!='exact' or profile['rows']>10000): raise HTTPException(422,'DBSCAN 결과 저장은 10,000행 이하 exact 분석만 지원합니다.')
    request=request.model_copy(update={'features':features})
    path,row_id,profile=snapshot(identifier,'training')
    output=None;registered=[];complete=False
    try:
        parameters,used,labels=fit(path,features,request,profile['rows'])
        artifact={'schema_version':2 if {'normalized_ols','preconditioning'} & parameters.keys() else 1,'method':request.method,'features':features,'parameters':parameters,
            'source_dataset_id':identifier,'row_id_column':row_id,
            'configuration':request.model_dump(),
            'source_definition_sha256':hashlib.sha256(canonical(storage.definition(identifier))).hexdigest(),
            'training':{'mode':request.execution_mode,'used_rows':used,'population_rows':profile['rows'],'sample_size':request.sample_size if request.execution_mode=='sample' else None,'seed':42,'refit':'all valid rows in training scope'},
            'versions':{name:importlib.metadata.version(name) for name in ('numpy','scikit-learn','duckdb')}}
        if 'term_selection' in parameters:
            artifact['training']['term_selection']=parameters['term_selection']
        checked_artifact(artifact)
        output,result_names=write_output(path,artifact,row_id,labels)
        snapshot_info=register_file(path,profile['name']+' · 모델 입력 스냅샷','model-input',{'source_dataset_id':identifier,'row_id_column':row_id,'row_id_scope':'materialized_snapshot'})
        registered.append(snapshot_info['id'])
        output_info=register_file(output,profile['name']+' · '+request.method+' 전체 행 결과','model-output',{'source_dataset_id':identifier,'source_snapshot_dataset_id':snapshot_info['id'],'row_id_column':row_id,'method':request.method})
        registered.append(output_info['id'])
        artifact.update(source_snapshot_dataset_id=snapshot_info['id'],output_dataset_id=output_info['id'],output_columns=result_names)
        job=attempt();model_id=uuid5(NAMESPACE_URL,'prism-model:'+job.job_id).hex if job else uuid4().hex
        save_artifact(model_id,profile['name']+' · '+request.method,artifact)
        complete=True
        return {'model_id':model_id,'output_dataset_id':output_info['id'],'source_snapshot_dataset_id':snapshot_info['id'],'row_id_column':row_id,'output_columns':result_names,'inference_supported':request.method!='dbscan','model_training':artifact['training']}
    finally:
        # Roll back local metadata before removing partially registered files.
        if not complete and not enabled():
            with storage.connect() as conn:
                for dataset_id in registered: conn.execute('DELETE FROM datasets WHERE id=?',(dataset_id,))
        # register moves cluster objects to S3; successful local datasets retain files.
        if enabled() or not complete:
            path.unlink(missing_ok=True)
            if output: output.unlink(missing_ok=True)


def predict(model_id,identifier):
    artifact=get(model_id)['artifact']
    if artifact['method']=='dbscan': raise HTTPException(422,'DBSCAN은 새 데이터 추론을 지원하지 않습니다.')
    profile=storage.get(identifier)
    available={c['name'] for c in profile['columns'] if c['numeric']}
    if any(f not in available for f in artifact['features']): raise HTTPException(422,'학습 변수와 같은 이름의 수치형 열이 필요합니다.')
    path,row_id,profile=snapshot(identifier,'prediction');output=None;registered=[];complete=False
    try:
        output,names=write_output(path,artifact,row_id)
        input_info=register_file(path,profile['name']+' · 추론 입력 스냅샷','prediction-input',{'source_dataset_id':identifier,'row_id_column':row_id,'row_id_scope':'materialized_snapshot'})
        registered.append(input_info['id'])
        result=register_file(output,profile['name']+' · '+artifact['method']+' 추론 결과','prediction-output',{'model_id':model_id,'source_dataset_id':identifier,'source_snapshot_dataset_id':input_info['id'],'row_id_column':row_id})
        registered.append(result['id']);complete=True
        return {**result,'model_id':model_id,'source_snapshot_dataset_id':input_info['id'],'row_id_column':row_id,'output_columns':names}
    finally:
        if not complete and not enabled():
            with storage.connect() as conn:
                for dataset_id in registered: conn.execute('DELETE FROM datasets WHERE id=?',(dataset_id,))
        if enabled() or not complete:
            path.unlink(missing_ok=True)
            if output: output.unlink(missing_ok=True)
