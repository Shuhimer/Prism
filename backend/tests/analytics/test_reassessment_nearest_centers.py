"""Independent full-distance oracle for the risky relative-score inference path."""
from decimal import Decimal,localcontext
import numpy as np
import pytest
from app.features.analytics.nearest_centers import assign


def oracle(values,centers):
    with localcontext() as precision:
        precision.prec=4096
        return np.array([min(range(len(centers)),key=lambda j:sum(((Decimal.from_float(float(a))-Decimal.from_float(float(b)))**2 for a,b in zip(row,centers[j])),Decimal(0))) for row in values])


def test_ordinary_numpy_parity_and_empty_input():
    rng=np.random.default_rng(91);values=rng.normal(size=(300,7));centers=rng.normal(size=(6,7))
    expected=np.argmin(np.sum((values[:,None,:]-centers[None,:,:])**2,axis=2),axis=1)
    np.testing.assert_array_equal(assign(values,centers),expected)
    assert assign(np.empty((0,7)),centers).shape==(0,)


@pytest.mark.parametrize('values,centers',[
    ([[-1e155],[1e155],[-1e300],[1e300]],[[1.],[-1.]]),
    ([[1e16],[-1e16],[0.]],[[1.],[-1.]]),
    ([[1e-200],[-1e-200],[0.]],[[1e-200],[-1e-200]]),
    ([[1e308,1e308],[1e308,-1e308],[-1e308,1e308]],[[1e308,0.],[-1e308,0.],[0.,1e308]]),
    ([[0.,3.],[0.,3.]],[[1.,3.],[-1.,3.],[1.,3.]]),
])
def test_overflow_tiny_roundoff_gap_and_true_ties_use_full_distance_reference(values,centers):
    values=np.array(values);centers=np.array(centers)
    np.testing.assert_array_equal(assign(values,centers),oracle(values,centers))


def test_bounded_chunks_and_repeated_irrelevant_coordinates():
    values=np.tile([1e300,-1e300,2.],(5000,1));values[1::2,0]*=-1
    centers=np.array([[1.,0.,2.],[-1.,0.,2.]])
    result=assign(values,centers)
    assert np.all(result[::2]==0) and np.all(result[1::2]==1)


@pytest.mark.parametrize('values,centers',[
    ([[np.nan]],[[0.],[1.]]),([[0.]],[[np.inf],[1.]]),
    ([[0.,1.]],[[0.],[1.]]),([0.],[[0.],[1.]]),
    ([[]],[[]]),([[0.]],[]),
])
def test_malformed_coordinates_reject_without_fabricated_cluster(values,centers):
    with pytest.raises(ValueError):assign(values,centers)
