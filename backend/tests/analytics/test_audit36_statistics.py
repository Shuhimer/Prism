"""Statistical edge cases found in whole-feature repeat reviews."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from scipy import stats
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check

@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'audit-statistics.sqlite')

@pytest.mark.parametrize('shift',[1.,-2.])
def test_wilcoxon_accepts_a_nonzero_constant_paired_shift(shift):
    x=np.arange(30,dtype=float);frame=pd.DataFrame({'a':x,'b':x-shift});spec=AnalysisConfig(method='wilcoxon',features=['a','b'])
    source=storage.save('paired shift',frame);validation=check(source['id'],spec)
    assert validation['valid'],validation
    for result in [run(frame,spec),sql_analysis.run(source['id'],spec)]:
        expected=stats.wilcoxon(x,x-shift,zero_method='wilcox',correction=True,method='approx')
        assert next(m['value'] for m in result['metrics'] if m['label']=='p-value')==pytest.approx(expected.pvalue)
        assert result['used_rows']==30


def test_wilcoxon_all_zero_differences_remain_rejected():
    frame=pd.DataFrame({'a':np.arange(30,dtype=float),'b':np.arange(30,dtype=float)})
    spec=AnalysisConfig(method='wilcoxon',features=['a','b']);source=storage.save('zero shift',frame)
    assert not check(source['id'],spec)['valid']
    with pytest.raises(HTTPException):run(frame,spec)


def test_wilcoxon_constant_levels_are_valid_when_their_difference_is_nonzero():
    frame=pd.DataFrame({'a':np.full(12,4.),'b':np.full(12,2.)});spec=AnalysisConfig(method='wilcoxon',features=['a','b'])
    source=storage.save('constant levels',frame);assert check(source['id'],spec)['valid']
    assert next(m['value'] for m in run(frame,spec)['metrics'] if m['label']=='p-value')==pytest.approx(stats.wilcoxon(frame.a,frame.b,correction=True,method='approx').pvalue)
    assert sql_analysis.run(source['id'],spec)['used_rows']==12


def test_wilcoxon_recommendations_do_not_discard_constant_levels():
    from app.features.analytics.feature_candidates import recommend
    source=storage.save('paired constants',pd.DataFrame({'a':np.full(20,4.),'b':np.full(20,2.)}))
    result=recommend(source['id'],AnalysisConfig(method='wilcoxon'))
    assert set(result['selected'])=={'a','b'}
    assert all(row['eligible'] for row in result['candidates'])


def test_kendall_requires_both_measured_columns_to_vary():
    frame=pd.DataFrame({'a':np.arange(30,dtype=float),'b':np.full(30,7.)});spec=AnalysisConfig(method='kendall',features=['a','b'])
    source=storage.save('constant Kendall dimension',frame);validation=check(source['id'],spec)
    assert not validation['valid'] and any('Kendall' in text for text in validation['errors']),validation
    for execute in [lambda:run(frame,spec),lambda:sql_analysis.run(source['id'],spec)]:
        with pytest.raises(HTTPException) as error:execute()
        assert error.value.status_code==422


@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_pearson_pairwise_observation_counts_match_dataframe_path(engine,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    frame=pd.DataFrame({'a':[1.,2.,3.,4.,np.nan,6.],'b':[1.,np.nan,3.,4.,5.,6.]})
    request=AnalysisConfig(method='correlation',features=['a','b']);source=storage.save('pair counts',frame)
    for result in [run(frame,request),sql_analysis.run(source['id'],request)]:
        table=next((table for table in result['tables'] if table['title']=='Pairwise observation counts'),None)
        assert table is not None,result['tables']
        counts={row['column']:row for row in table['rows']}
        assert counts['a']['a']==5 and counts['b']['b']==5
        assert counts['a']['b']==counts['b']['a']==4
        coefficient={row['column']:row for row in result['tables'][0]['rows']}
        assert coefficient['a']['b']==pytest.approx(1.)
        cells={(cell[0],cell[1]):cell for cell in result['plot']['data']}
        assert result['plot']['correlation_matrix'] is True
        assert cells[(0,1)][2]==pytest.approx(1.) and cells[(0,1)][3]==4
        assert cells[(1,0)][2]==pytest.approx(1.) and cells[(1,0)][3]==4


def test_pearson_constant_pairs_remain_unavailable_with_positive_counts():
    source=storage.save('constant Pearson dimension',pd.DataFrame({'a':np.arange(10,dtype=float),'b':np.full(10,7.)}))
    result=sql_analysis.run(source['id'],AnalysisConfig(method='correlation',features=['a','b']))
    correlations={row['column']:row for row in result['tables'][0]['rows']}
    counts={row['column']:row for row in result['tables'][1]['rows']}
    assert correlations['a']['b'] is None and correlations['b']['b'] is None
    assert counts['a']['b']==counts['b']['b']==10


def test_kendall_ties_still_match_tau_b_reference():
    frame=pd.DataFrame({'a':np.repeat([1,2,3,4],8),'b':np.tile([1,1,2,2,3,3,4,4],4)})
    spec=AnalysisConfig(method='kendall',features=['a','b']);source=storage.save('ties',frame)
    assert check(source['id'],spec)['valid']
    expected=stats.kendalltau(frame.a,frame.b)
    for result in [run(frame,spec),sql_analysis.run(source['id'],spec)]:
        assert next(m['value'] for m in result['metrics'] if m['label']=='Kendall tau-b')==pytest.approx(expected.statistic)
        assert next(m['value'] for m in result['metrics'] if m['label']=='p-value')==pytest.approx(expected.pvalue)


@pytest.mark.parametrize('zone',[None,'Asia/Seoul','America/New_York'])
def test_forecast_preserves_temporal_units_and_timezone(zone):
    order=pd.date_range('2026-03-06',periods=60,freq='h',tz=zone)
    frame=pd.DataFrame({'order':order,'y':np.sin(np.arange(60)/3)})
    spec=AnalysisConfig(method='autoregression',features=['y'],order_column='order',hyperparameters={'lags':3,'horizon':2})
    source=storage.save('timezone forecast',frame)
    assert check(source['id'],spec)['valid']
    for result in [run(frame,spec),sql_analysis.run(source['id'],spec)]:
        rows=next(t['rows'] for t in result['tables'] if t['title']=='Recursive forecast')
        assert pd.Timestamp(rows[0]['order'])==order[-1]+pd.Timedelta(hours=1)
        assert result['plot']['x_axis_type']=='time'
        assert result['plot']['data'][0]['x']==pytest.approx((order[-1]+pd.Timedelta(hours=1)).value/1e6)


def test_numeric_forecast_horizon_uses_an_opt_in_fitted_continuous_axis():
    frame=pd.DataFrame({'step':np.arange(1000,1060),'y':np.sin(np.arange(60)/3)})
    spec=AnalysisConfig(method='autoregression',features=['y'],order_column='step',hyperparameters={'lags':3,'horizon':2})
    result=run(frame,spec)
    assert result['plot']['x_axis_type']=='value' and result['plot']['x_axis_scale'] is True
    assert [point['x'] for point in result['plot']['data']]==[1060,1061]
