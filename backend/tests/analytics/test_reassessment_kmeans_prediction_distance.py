"""Signed portable KMeans predictions must retain their nearest-center meaning."""
import copy
from decimal import Decimal,localcontext

import numpy as np
import pandas as pd
import pytest
from sklearn.cluster import KMeans

from app import storage,models,execution
from app.analysis import AnalysisConfig
from app.query_models import TableQuery


def exact_labels(values,centers):
    """Independent full squared distances, not the relative-score implementation."""
    with localcontext() as context:
        context.prec=4096
        return [min(range(len(centers)),key=lambda index:sum(
            ((Decimal.from_float(float(value))-Decimal.from_float(float(center)))**2
             for value,center in zip(row,centers[index])),Decimal(0))) for row in values]


@pytest.mark.parametrize('magnitude',[1e155,1e300])
def test_actual_signed_saved_kmeans_keeps_large_finite_nearest_center(tmp_path,monkeypatch,magnitude):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'nearest.sqlite3')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY',raising=False)
    native_fit=KMeans.fit;fits=[]
    def fit(self,values,*args,**kwargs):
        fits.append(np.array(values,copy=True));return native_fit(self,values,*args,**kwargs)
    monkeypatch.setattr(KMeans,'fit',fit)
    training=pd.DataFrame({'x':[-2.,-1.,1.,2.]*10})
    identifier=storage.save('Ordinary KMeans training',training)['id']
    trained=models.train(identifier,AnalysisConfig(method='kmeans',features=['x'],k=2))
    stored=models.get(trained['model_id']);artifact=copy.deepcopy(stored['artifact']);parameters=artifact['parameters']
    assert len(fits)==1 and fits[0].shape==(40,1)
    raw=np.array([[-magnitude],[magnitude]])
    # Evaluate the declared frozen two-stage transform independently.
    stage=(raw-np.asarray(parameters['preconditioning']['anchor']))/np.asarray(parameters['preconditioning']['prescale'])
    standardized=(stage-np.asarray(parameters['mean']))/np.asarray(parameters['scale'])
    expected=exact_labels(standardized,parameters['centers'])
    assert expected[0]!=expected[1]
    target=storage.save('Large finite new inputs',pd.DataFrame(raw,columns=['x']))['id']
    predicted=models.predict(trained['model_id'],target)
    rows=execution.query(predicted['id'],TableQuery(limit=10))['rows']
    names=predicted['output_columns']
    assert [int(row[names['cluster']]) for row in rows]==expected
    assert [row[names['status']] for row in rows]==['predicted','predicted']
    assert [row['x'] for row in rows]==[-magnitude,magnitude]
    assert models.get(trained['model_id'])['artifact']==artifact and len(fits)==1
    # Ordinary new-data behavior and complete/invalid row accounting stay intact.
    ordinary=storage.save('Ordinary and invalid inputs',pd.DataFrame({'x':[-1.,0.,1.,np.nan,np.inf]}))['id']
    ordinary_result=models.predict(trained['model_id'],ordinary)
    ordinary_rows=execution.query(ordinary_result['id'],TableQuery(limit=10))['rows']
    transformed=((np.array([[-1.],[0.],[1.]])-parameters['preconditioning']['anchor'])/parameters['preconditioning']['prescale']-parameters['mean'])/parameters['scale']
    assert [int(row[ordinary_result['output_columns']['cluster']]) for row in ordinary_rows[:3]]==exact_labels(transformed,parameters['centers'])
    assert [row[ordinary_result['output_columns']['status']] for row in ordinary_rows]==['predicted']*3+['invalid_features']*2
    assert all(row[ordinary_result['output_columns']['cluster']] is None for row in ordinary_rows[3:])
    assert models.get(trained['model_id'])['artifact']==artifact and len(fits)==1
    invalid=storage.save('All invalid new inputs',pd.DataFrame({'x':[np.nan,np.inf]}))['id']
    invalid_result=models.predict(trained['model_id'],invalid)
    invalid_rows=execution.query(invalid_result['id'],TableQuery(limit=10))['rows']
    assert [row[invalid_result['output_columns']['status']] for row in invalid_rows]==['invalid_features']*2
    assert all(row[invalid_result['output_columns']['cluster']] is None for row in invalid_rows)
    assert models.get(trained['model_id'])['artifact']==artifact and len(fits)==1
