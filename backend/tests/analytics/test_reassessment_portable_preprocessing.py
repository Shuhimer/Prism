"""Persisted preprocessing keeps unit changes and raw offsets out of geometry."""
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app import models, storage
from app.analysis import AnalysisConfig


@pytest.mark.parametrize('method',['kmeans','pca','isolation_forest','dbscan'])
def test_saved_parameters_preserve_large_offset_geometry(tmp_path,monkeypatch,method):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'portable-conditioning.sqlite')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY',raising=False)
    x=np.tile(np.arange(8)*2.,15);z=np.tile([0.,1.,0.,1.,1.,0.,1.,0.],15)
    raw=pd.DataFrame({'x':x,'z':z})
    results=[]
    for offset in [0.,1.e16]:
        frame=raw.assign(x=x+offset)
        identifier=storage.save('affine model',frame)['id']
        config=AnalysisConfig(method=method,features=['x','z'],k=2,eps=1.5,min_samples=2,
                             execution_mode='exact',hyperparameters={'pca_components':1,'seed':42})
        trained=models.train(identifier,config)
        artifact=models.get(trained['model_id'])['artifact']
        if method=='dbscan':
            from app import execution
            from app.query_models import TableQuery
            rows=execution.query(trained['output_dataset_id'],TableQuery(limit=200))['rows']
            results.append({'cluster':np.array([row['analysis_cluster'] for row in rows])})
        else:
            state=artifact['parameters']['preconditioning']
            assert state['anchor']==pytest.approx([offset,0.])
            assert state['prescale']==pytest.approx([14.,1.])
            results.append(models.infer(artifact,frame[['x','z']].to_numpy()))
    assert results[0].keys()==results[1].keys()
    for name in results[0]:
        assert results[0][name]==pytest.approx(results[1][name])


def test_large_raw_population_with_small_valid_isolation_cohort_is_not_incremental(tmp_path):
    path=tmp_path/'mostly-missing.parquet'
    pq.write_table(pa.table({'x':list(np.linspace(-2,2,64))+[None]*100000}),path)
    parameters,n,_=models.fit(path,['x'],AnalysisConfig(method='isolation_forest',features=['x'],
        execution_mode='exact',hyperparameters={'n_estimators':10}),100064)
    assert n==64
    assert parameters['preconditioning']['anchor']==pytest.approx([-2.])
    assert parameters['preconditioning']['prescale']==pytest.approx([4.])
