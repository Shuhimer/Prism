import numpy as np
import pytest
from scipy.linalg import toeplitz
from app.features.analytics.partial_autocorrelation import evaluate


def test_independent_direct_covariance_toeplitz_reference():
    x=np.random.default_rng(15).normal(size=200);z=x-x.mean()
    gamma=np.array([z[k:]@z[:len(z)-k]/len(z) for k in range(21)])
    reference=[1.]+[np.linalg.solve(toeplitz(gamma[:k]),gamma[1:k+1])[-1] for k in range(1,21)]
    result=evaluate(x,20)
    assert result['status']=='computed'
    assert [row['value'] for row in result['data']]==pytest.approx(reference,abs=1e-12)


def test_ar1_ar2_and_periodic_qualification():
    rng=np.random.default_rng(2);x=np.zeros(12000)
    for i in range(2,len(x)):x[i]=.65*x[i-1]-.3*x[i-2]+rng.normal()
    result=evaluate(x[1000:],10)
    assert result['data'][1]['value']==pytest.approx(.5,abs=.08)
    assert result['data'][2]['value']==pytest.approx(-.3,abs=.04)
    assert max(abs(row['value']) for row in result['data'][3:])<.05
    assert evaluate(np.tile([1.,-1.],50),20)['status']=='computed'
    assert result['reference_band']['kind']=='pointwise_white_noise_reference'


def test_offset_extremes_constants_lag_boundary_and_reject_missing():
    base=np.array([0.,2.,4.,6.,2.,0.])
    assert [r['value'] for r in evaluate(base+1e16,3)['data']]==pytest.approx([r['value'] for r in evaluate(base,3)['data']],abs=1e-12)
    assert evaluate(np.tile([-1.7e308,1.7e308],50),30)['status']=='computed'
    assert evaluate(np.ones(20),10)['status']=='unavailable_constant'
    assert evaluate([0.,1.,2.],40)['effective_lags']==1
    with pytest.raises(Exception):evaluate([0.,np.nan,1.],1)


def test_degenerate_lag_system_preserves_earlier_valid_lags(monkeypatch):
    from app.features.analytics import partial_autocorrelation as module
    monkeypatch.setattr(module,'irfft',lambda spectrum,n:np.ones(n))
    result=module.evaluate(np.arange(20,dtype=float),5)
    assert result['status']=='partial_unavailable'
    assert result['data'][1]['value']==1
    assert all(row['value'] is None and row['status']=='unavailable_ill_conditioned' for row in result['data'][2:])
