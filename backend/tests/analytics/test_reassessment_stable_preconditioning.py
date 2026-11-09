"""Actual legacy-model affine invariance and portable preprocessing state."""
import json
import warnings
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import adjusted_rand_score
from threadpoolctl import threadpool_limits
from app.analysis import AnalysisConfig,run
from app.features.analytics.stable_coordinates import fit_portable,transform_portable,precondition,from_bounds,standardize


def test_actual_large_offset_counterexamples_restore_geometry_without_label_assumptions():
    base=pd.DataFrame({'x':np.arange(5,dtype=float)*2,'z':[0.,1.,0.,1.,0.]})
    shifted=base.copy();shifted.x+=1e16
    for method in ['kmeans','pca','dbscan']:
        cfg=AnalysisConfig(method=method,features=['x','z'],k=2,eps=1.5,min_samples=2,execution_mode='exact',hyperparameters={'pca_components':1,'seed':42})
        with threadpool_limits(limits=1):a=run(base,cfg);b=run(shifted,cfg)
        assert [m['value'] for m in a['metrics']]==pytest.approx([m['value'] for m in b['metrics']],abs=1e-12)
        if method=='kmeans':
            assert adjusted_rand_score([r['cluster'] for r in a['tables'][1]['rows']],[r['cluster'] for r in b['tables'][1]['rows']])==1


@pytest.mark.parametrize('method',['kmeans','pca','dbscan','isolation_forest','lof'])
def test_one_dimensional_extreme_units_and_ordinary_transform(method):
    frame=pd.DataFrame({'x':np.r_[np.linspace(-1.6,-.5,20),np.linspace(.5,1.6,20)]})
    cfg=AnalysisConfig(method=method,features=['x'],k=2,eps=.5,min_samples=2,execution_mode='exact',hyperparameters={'pca_components':1,'n_estimators':10})
    with threadpool_limits(limits=1),warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        a=run(frame,cfg);b=run(frame*1e308,cfg)
    assert not [w for w in captured if issubclass(w.category,RuntimeWarning)]
    assert a['used_rows']==b['used_rows']==40
    assert all(m['value'] is None or np.isfinite(m['value']) for m in b['metrics'])
    assert [m['value'] for m in a['metrics']]==pytest.approx([m['value'] for m in b['metrics']],rel=1e-8,abs=1e-10)
    assert len(b['plot']['data'])==40


def test_portable_roundtrip_training_bounds_and_constant_unit_convention():
    x=np.c_[np.array([0.,2.,4.,6.])+1e16,[7.]*4]
    z,state=fit_portable(x)
    assert z==pytest.approx(StandardScaler().fit_transform(np.c_[[0.,2.,4.,6.],[7.]*4]),abs=1e-14)
    state=json.loads(json.dumps(state))
    assert transform_portable(x,state)==pytest.approx(z,abs=0)
    assert state['anchor'][1]==7 and state['prescale'][1]==state['scale'][1]==1
    bounds=from_bounds(x.min(axis=0),x.max(axis=0))
    assert precondition(x,bounds)==pytest.approx((x-np.array(bounds['anchor']))/np.array(bounds['prescale']))


def test_transform_domain_rejection_and_validation_instead_of_nonfinite():
    _,state=fit_portable(np.array([[0.],[np.nextafter(0.,1.)]]))
    with pytest.raises(HTTPException):transform_portable([[1e308]],state)
    with pytest.raises(HTTPException):transform_portable([[1.]],{**state,'prescale':[0.]})
    with pytest.raises(HTTPException):from_bounds([2.],[1.])


def test_ordinary_two_dimensional_parity_and_existing_standardize_coefficients():
    x=np.random.default_rng(52).normal(size=(100,3))*[10,.1,1]+[40,2,7]
    z,state=fit_portable(x)
    assert z==pytest.approx(StandardScaler().fit_transform(x),abs=1e-12)
    previous,centers,scales,constant=standardize(x)
    assert previous==pytest.approx(z,abs=1e-12)
    assert not constant.any()
    assert np.array([float(s) for s in scales])==pytest.approx(StandardScaler().fit(x).scale_)
