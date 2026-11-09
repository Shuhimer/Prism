import numpy as np
import pytest
from scipy.stats import f
from fastapi import HTTPException
from app.features.analytics.hotelling import evaluate,reference_vector


def test_independent_whitened_quadratic_reference_and_named_clinical_null():
    x=np.random.default_rng(5).normal(size=(40,3))*[10,25,.5]+[120,200,4]
    null={'pressure':120.,'cholesterol':200.,'marker':4.}
    r=evaluate(x,list(null),null)
    delta=x.mean(axis=0)-np.array(list(null.values()));cov=np.cov(x,rowvar=False)
    whitened=np.linalg.solve(np.linalg.cholesky(cov),delta)
    t2=len(x)*np.sum(whitened**2);F=(40-3)*t2/(3*39)
    assert r['statistic']==pytest.approx(t2,rel=1e-11)
    assert r['f_statistic']==pytest.approx(F,rel=1e-11)
    assert r['p_value']==pytest.approx(f.sf(F,3,37))
    assert [row['reference_mean'] for row in r['features']]==[120,200,4]


def test_units_feature_permutation_and_n_equal_p_plus_one():
    x=np.array([[0.,0.],[2.,1.],[4.,0.]])
    r=evaluate(x,['a','b'],{'a':1,'b':.2})
    altered=evaluate(x[:,::-1]*[1e-9,1e9],['b','a'],{'a':1e9,'b':.2e-9})
    assert r['df2']==1 and r['statistic']==pytest.approx(altered['statistic'],rel=1e-12)
    shifted=evaluate(x+[1e16,0],['a','b'],{'a':1e16,'b':.2})
    assert shifted['statistic']==pytest.approx(evaluate(x,['a','b'],{'a':0,'b':.2})['statistic'],rel=1e-12)


@pytest.mark.parametrize('mapping',[{}, {'a':0},{'a':0,'b':0,'extra':1},{'a':0,'b':float('inf')}])
def test_invalid_null_mapping(mapping):
    with pytest.raises(HTTPException):reference_vector(['a','b'],mapping)


def test_singular_and_ill_conditioned_without_pseudoinverse():
    x=np.arange(20,dtype=float)
    with pytest.raises(HTTPException):evaluate(np.c_[x,2*x],['a','b'])
    rng=np.random.default_rng(6)
    near=np.c_[x,x+1e-6*rng.normal(size=20)]
    result=evaluate(near,['a','b'])
    assert result['test_status']=='unavailable_ill_conditioned'
    assert result['p_value'] is None and result['rank']==2


def test_validation_does_not_compute_descriptive_moments(monkeypatch):
    from app.features.analytics import hotelling
    monkeypatch.setattr(hotelling,'summarize',lambda *a:pytest.fail('rank preflight computed means/test'))
    x=np.random.default_rng(23).normal(size=(20,3))
    receipt=hotelling.validate(x,['a','b','c'],{'a':0,'b':1,'c':2})
    assert receipt['rank']==3 and receipt['n']==20
    assert not any(isinstance(value,np.ndarray) for value in receipt.values())


def test_opposite_extremes_remain_unit_aware_and_overflow_status_truthful():
    x=np.array([[-1.7e308,0.],[1.7e308,1.],[-1.6e308,2.],[1.6e308,0.]])
    r=evaluate(x,['a','b'])
    assert r['test_status']=='computed' and np.isfinite(r['f_statistic'])
    assert r['features'][0]['mean']==0
