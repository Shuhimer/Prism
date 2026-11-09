"""Same held-out cases, translation-invariant scaling and training-only CV."""
import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.exceptions import NotFittedError
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from fastapi import HTTPException
from threadpoolctl import threadpool_limits
from app.analysis import AnalysisConfig
from app.features.analytics.supervised import fit
from app.features.analytics.stable_coordinates import StableStandardScaler


def fixture():
    return pd.DataFrame({'x':np.tile(np.arange(8)*2.,15),'z':np.tile([0.,1.,0.,1.,1.,0.,1.,0.],15)})


@pytest.mark.parametrize('classification',[False,True])
def test_actual_same_split_translation_preserves_regularization_and_predictions(classification):
    x=fixture();shift=x.copy();shift.x+=1e16
    y=(x.x>=8).astype(int) if classification else .3*x.x+.2*x.z
    train,test=train_test_split(np.arange(len(x)),test_size=.25,random_state=42,stratify=y if classification else None)
    cfg=AnalysisConfig(method='logistic_classification' if classification else 'ridge',hyperparameters={'max_iter':1000})
    model=LogisticRegression(C=1.,max_iter=1000,random_state=42) if classification else Ridge(alpha=1.)
    results=[]
    with threadpool_limits(limits=1):
        for data in [x,shift]:
            fitted=fit(clone(model),data.iloc[train],y.iloc[train],cfg,{'notes':[],'tables':[]},classification=classification)
            results.append(fitted.predict_proba(data.iloc[test]) if classification else fitted.predict(data.iloc[test]))
    assert results[0]==pytest.approx(results[1],abs=2e-13)


def test_search_fits_each_clone_only_on_training_fold_and_final_training_rows(monkeypatch):
    x=fixture();y=.3*x.x+.2*x.z
    train,test=train_test_split(np.arange(len(x)),test_size=.25,random_state=42)
    original=StableStandardScaler.fit;seen=[]
    def capture(self,X,y=None):
        seen.append(set(X.index));return original(self,X,y)
    monkeypatch.setattr(StableStandardScaler,'fit',capture)
    cfg=AnalysisConfig(method='ridge',tuning={'enabled':True,'folds':3,'trials':2})
    result={'notes':[],'tables':[]}
    with threadpool_limits(limits=1):fitted=fit(Ridge(alpha=1.),x.iloc[train],y.iloc[train],cfg,result)
    assert len(seen)==7 and seen[-1]==set(train)
    assert all(len(rows)==60 for rows in seen[:-1])
    assert all(rows<=set(train) and rows.isdisjoint(set(test)) for rows in seen)
    assert result['search']['folds']==3 and result['search']['trials']==2
    assert any('inside each training fold' in note for note in result['notes'])
    assert fitted.named_steps['scale'].preconditioning_['anchor']==x.iloc[train].min().tolist()


def test_ordinary_predictions_clone_and_fitted_stage_metadata():
    rng=np.random.default_rng(71);x=pd.DataFrame(rng.normal(size=(80,2))*[4,.2]+[9,-2],columns=['a','b']);y=2*x.a+x.b
    with pytest.raises(NotFittedError):StableStandardScaler().transform(x)
    scaler=StableStandardScaler().fit(x)
    assert clone(scaler).get_params()=={}
    assert scaler.get_feature_names_out().tolist()==['a','b']
    with pytest.raises(HTTPException):scaler.transform(x[['b','a']])
    stage=(x.to_numpy()-scaler.preconditioning_['anchor'])/scaler.preconditioning_['prescale']
    assert scaler.mean_==pytest.approx(stage.mean(axis=0))
    assert scaler.scale_==pytest.approx(stage.std(axis=0))
    assert scaler.transform(x)==pytest.approx(StandardScaler().fit_transform(x),abs=1e-13)
    ordinary=Pipeline([('scale',StandardScaler()),('model',Ridge(alpha=1.))]).fit(x,y)
    stable=Pipeline([('scale',StableStandardScaler()),('model',Ridge(alpha=1.))]).fit(x,y)
    assert stable.predict(x)==pytest.approx(ordinary.predict(x),abs=1e-12)
