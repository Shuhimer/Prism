from decimal import Decimal
import numpy as np
import pytest
from scipy import stats
from app.features.analytics.mean_inference import summarize,one_sample,welch,paired


@pytest.mark.parametrize('level',[.9,.95,.99,.93])
def test_independent_scipy_one_sample_and_welch(level):
    a=np.array([1.,3.,4.,8.,11.]);b=np.array([2.,4.,6.,7.,9.,15.])
    for receipt,test in [(one_sample(summarize(a),2,level),stats.ttest_1samp(a,2)),(welch(summarize(a),summarize(b),level),stats.ttest_ind(a,b,equal_var=False))]:
        ci=test.confidence_interval(level)
        assert [receipt['ci_lower'],receipt['ci_upper']]==pytest.approx([ci.low,ci.high])
        assert receipt['statistic']==pytest.approx(test.statistic)
        assert receipt['p_value']==pytest.approx(test.pvalue)
        assert receipt['confidence_level']==level and receipt['coverage']=='pointwise'


def test_paired_complete_direction_reverse_and_reference():
    a=np.array([1.,4.,8.,10.,np.nan]);b=np.array([0.,2.,3.,8.,2.])
    receipt=paired(a,b,.99);reverse=paired(b,a,.99)
    expected=stats.ttest_rel(a[:4],b[:4]).confidence_interval(.99)
    assert receipt['n_first']==4
    assert [receipt['ci_lower'],receipt['ci_upper']]==pytest.approx([expected.low,expected.high])
    assert reverse['ci_lower']==pytest.approx(-receipt['ci_upper'])
    assert reverse['estimate']==-receipt['estimate']


def test_constants_extreme_bounds_and_exact_offset():
    r=one_sample(summarize([7.,7.]),7)
    assert r['test_status']=='unavailable_zero_variance' and r['ci_lower']==r['ci_upper']==7
    summary=summarize(np.array([0.,2.,4.,6.])+1e16)
    assert summary['mean']==Decimal(10000000000000003)
    assert summary['variance']==Decimal(20)/3 or float(summary['variance'])==pytest.approx(20/3)
    r=paired([1.7e308,1.6e308],[-1.7e308,-1.6e308])
    assert r['estimate'] is None and r['estimate_status']=='overflow'
    tiny=np.nextafter(0.,1.)
    r=one_sample(summarize([0.,tiny]),0)
    assert r['estimate'] is None and r['estimate_status']=='underflow'


def test_single_zero_variance_welch_and_extreme_statistic_status():
    a=summarize([1.,1.,1.]);b=summarize([2.,3.,5.])
    r=welch(a,b,.9)
    with pytest.warns(RuntimeWarning,match='Precision loss'):
        expected=stats.ttest_ind([1.,1.,1.],[2.,3.,5.],equal_var=False)
    assert r['statistic']==pytest.approx(expected.statistic)
    assert r['p_value']==pytest.approx(expected.pvalue)
    r=one_sample({'n':3,'mean':Decimal('1e308'),'variance':Decimal('1e-600')})
    assert r['statistic_status']=='overflow' and r['p_value']==0 and r['p_value_status']=='underflow'
