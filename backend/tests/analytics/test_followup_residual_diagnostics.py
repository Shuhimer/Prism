"""Independent full-evaluation residual references; no estimator/split involved."""
from decimal import Decimal
import json
import math

import numpy as np
import pytest
from scipy.stats import norm
from app.features.analytics.residual_diagnostics import evaluate,build_from_aggregates


def summary_rows(component):
    return {r['statistic']:r for r in component['tables'][0]['rows']}


def test_full_population_statistics_precede_display_reduction():
    actual=[1.,3.,2.,8.];predicted=[1.,2.,3.,4.]
    full=evaluate(actual,predicted,evaluation={'evaluation_kind':'holdout','test_rows':4,'secret':'no'})
    tiny=evaluate(actual,predicted,max_points=2)
    assert set(full)=={'residual_vs_fitted','residual_distribution','residual_qq'}
    stats=summary_rows(full['residual_vs_fitted'])
    assert Decimal(stats['Mean residual']['value_text'])==1
    assert Decimal(stats['MAE']['value_text'])==Decimal('1.5')
    assert stats['RMSE']['value']==pytest.approx(math.sqrt(4.5))
    assert tiny['residual_vs_fitted']['metrics']==full['residual_vs_fitted']['metrics']
    assert full['residual_vs_fitted']['receipt']['valid_rows']==4
    assert full['residual_vs_fitted']['evaluation']=={'evaluation_kind':'holdout','test_rows':4}
    assert len(tiny['residual_vs_fitted']['plot']['data'])<=2
    hist=full['residual_distribution']['tables'][1]
    assert sum(row['count'] for row in hist['rows'])==4
    qq=full['residual_qq']['plot']
    assert [row['observed'] for row in qq['data']]==[-1,0,1,4]
    assert [row['x'] for row in qq['data']]==pytest.approx(norm.ppf((np.arange(4)+.5)/4))
    json.dumps(full,allow_nan=False)


def test_extreme_difference_uses_finite_coordinates_and_honest_raw_status():
    result=evaluate([1.7e308,-1.7e308],[-1.7e308,1.7e308])
    for component in result.values():
        assert component['status']=='available'
    scatter=result['residual_vs_fitted']['plot']['data']
    assert all(math.isfinite(row['x']) and math.isfinite(row['y']) for row in scatter)
    assert all(row['residual'] is None and row['residual_status']=='overflow' for row in scatter)
    assert all(abs(Decimal(row['residual_text']))>Decimal('3e308') for row in scatter)
    stats=summary_rows(result['residual_distribution'])
    assert stats['RMSE']['value'] is None and stats['RMSE']['value_status']=='overflow'
    json.dumps(result,allow_nan=False)


def test_cancellation_retains_tiny_mean_and_input_reversal():
    for values in [[1e308,-1e308,1e-300],[1e308,1e-300,-1e308]]:
        r=evaluate(values,[0.,0.,0.])
        mean=Decimal(summary_rows(r['residual_vs_fitted'])['Mean residual']['value_text'])
        assert float(mean/Decimal('1e-300'))==pytest.approx(1/3)
        flipped=evaluate([0.,0.,0.],values)
        other=Decimal(summary_rows(flipped['residual_vs_fitted'])['Mean residual']['value_text'])
        assert float((mean+other)/Decimal('1e-300'))==0


@pytest.mark.parametrize('actual,predicted',[([2.],[0.]),([2.,2.,2.],[2.,2.,2.]),([-0.,0.],[0.,0.]),([1e-320,2e-320],[0.,0.])])
def test_singleton_constants_and_subnormals(actual,predicted):
    r=evaluate(actual,predicted)
    assert all(c['status']=='available' for c in r.values())
    assert sum(row['count'] for row in r['residual_distribution']['tables'][1]['rows'])==len(actual)
    assert len(r['residual_qq']['plot']['qq']['reference_segments'])==(0 if len(actual)==1 else 1)
    if max(actual)==min(actual) and max(predicted)==min(predicted) and len(actual)>1:
        assert r['residual_qq']['plot']['qq']['groups'][0]['status']=='constant'
    json.dumps(r,allow_nan=False)


def test_invalid_pairs_and_unavailable_input_are_explicit():
    r=evaluate([1.,float('nan'),2.,3.],[0.,1.,float('inf'),2.])
    assert r['residual_vs_fitted']['receipt']['evaluation_rows']==4
    assert r['residual_vs_fitted']['receipt']['valid_rows']==2
    assert r['residual_vs_fitted']['receipt']['excluded_rows']==2
    assert all(c['status']=='unavailable' for c in evaluate([],[]).values())
    assert all(c['status']=='unavailable' for c in evaluate([1.],[1.,2.]).values())


def test_streamed_population_cannot_be_inferred_from_scatter_sample():
    s={'evaluation_rows':1000000,'valid_rows':1000000,'excluded_rows':0,'mean_residual_text':'1','mae_text':'2','rmse_text':'3',
       'min_residual_text':'-4','max_residual_text':'5','fitted_coordinate_scale':1.,'residual_coordinate_scale':1.,'numeric_policy':'Full SQL summaries'}
    r=build_from_aggregates(s,scatter_points=[{'x':1.,'y':1.,'actual_text':'2','predicted_text':'1','residual_text':'1'}])
    assert r['residual_vs_fitted']['receipt']['valid_rows']==1000000
    assert len(r['residual_vs_fitted']['plot']['data'])==1
    assert summary_rows(r['residual_vs_fitted'])['RMSE']['value']==3
    assert r['residual_distribution']['status']==r['residual_qq']['status']=='unavailable'
    assert 'full' in r['residual_qq']['reason'].lower()
    malformed=build_from_aggregates(s,residual_hist=[{'lower':-4.,'upper':5.,'count':1}],
                                    qq_points=[{'rank':2,'residual_text':'1','x':0.,'y':1.}])
    assert malformed['residual_distribution']['status']=='unavailable'
    assert 'cohort' in malformed['residual_distribution']['reason']
    assert malformed['residual_qq']['status']=='unavailable'
    assert 'tails' in malformed['residual_qq']['reason']


def test_qq_rejects_inverted_raw_values_or_impossible_quartiles():
    summary={'evaluation_rows':2,'valid_rows':2,'excluded_rows':0,'mean_residual_text':'9999999999999999.5',
             'mae_text':'9999999999999999.5','rmse_text':'10000000000000000','min_residual_text':'9999999999999999',
             'max_residual_text':'10000000000000000','residual_q1_text':'9999999999999999.25','residual_q3_text':'9999999999999999.75',
             'fitted_coordinate_scale':1.,'residual_coordinate_scale':1e16}
    decreasing=[{'rank':1,'residual_text':'10000000000000000'},{'rank':2,'residual_text':'9999999999999999'}]
    result=build_from_aggregates(summary,qq_points=decreasing)
    assert result['residual_qq']['status']=='unavailable'
    assert 'order' in result['residual_qq']['reason'].lower()
    impossible={**summary,'residual_q1_text':'10000000000000000','residual_q3_text':'9999999999999999'}
    increasing=[{'rank':1,'residual_text':'9999999999999999'},{'rank':2,'residual_text':'10000000000000000'}]
    result=build_from_aggregates(impossible,qq_points=increasing)
    assert result['residual_qq']['status']=='unavailable'
