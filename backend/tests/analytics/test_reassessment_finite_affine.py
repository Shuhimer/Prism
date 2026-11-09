"""Only arithmetic failure triggers the bounded exact affine fallback."""
import numpy as np
import pytest
from app.features.analytics.finite_affine import dot


def test_finite_extrapolated_output_survives_intermediate_product_overflow():
    assert dot([2.],[1.1e308],-1.e308)==pytest.approx(1.2e308)
    assert dot([[2.],[0.]],[[1.1e308],[-1.1e308]],[-1.e308,1.e308])==pytest.approx(np.array([[1.2e308,-1.2e308],[-1.e308,1.e308]]))


def test_large_cancelled_products_keep_small_nonzero_residue():
    assert dot([1.e308,1.,1.e308],[2.,1.,-2.],0.)==1.


def test_unrepresentable_output_is_not_clamped_and_ordinary_fast_path_is_unchanged():
    assert np.isinf(dot([2.],[1.e308],0.))
    x=np.array([[1.,2.],[3.,4.]])
    assert np.array_equal(dot(x,[.3,.7],2.),x@np.array([.3,.7])+2.)
    assert dot(np.empty((0,2)),[1.,2.],0.).shape==(0,)
