"""Existing entrypoint integration, full-population evidence and catalog roles."""
import json
from decimal import Decimal
import duckdb
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,analysis,sql_analysis,charts
from app.analysis import AnalysisConfig
from app.features.analytics import mean_inference
from app.features.analytics.preflight import check
from app.features.analytics.catalog import catalog
from app.features.visualization.contracts import catalog as chart_catalog,selection_roles
from app.features.analytics.streamed_residual_diagnostics import build

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'followup.sqlite')

@pytest.mark.parametrize('method',['onesample_t','paired_t','ttest'])
def test_requested_interval_primary_test_and_complete_rows(method):
    frame=pd.DataFrame({'a':[1e16+v for v in [0,2,4,6,8,10,12,14]],'b':[1e16+v for v in [0,0,2,2,4,4,6,6]],'g':['A']*4+['B']*4})
    request=AnalysisConfig(method=method,features=['a','b'] if method=='paired_t' else ['a'],group='g',confidence_level=.9,execution_mode='exact')
    saved=storage.save('Mean cohort',frame)
    for result in [analysis.run(frame,request),sql_analysis.run(saved['id'],request)]:
        receipt=result['mean_inference']
        expected_order=['Mean effect','CI lower','CI upper','t','p-value'] if method=='onesample_t' else ['t','p-value','Mean effect','CI lower','CI upper']
        assert [metric['label'] for metric in result['metrics'][:5]]==expected_order
        assert next(metric['value'] for metric in result['metrics'] if metric['label']=='CI lower')==receipt['ci_lower']
        assert next(metric['value'] for metric in result['metrics'] if metric['label']=='CI upper')==receipt['ci_upper']
        assert receipt['confidence_level']==.9
        expected=mean_inference.paired(frame.a,frame.b,.9) if method=='paired_t' else mean_inference.welch(mean_inference.summarize(frame.a[:4]),mean_inference.summarize(frame.a[4:]),.9) if method=='ttest' else mean_inference.one_sample(mean_inference.summarize(frame.a),confidence_level=.9)
        for name in ['statistic','p_value','ci_lower','ci_upper']:
            assert receipt[name]==pytest.approx(expected[name])
        assert next(m for m in result['metrics'] if m['label']=='t')['value']==receipt['statistic']
        assert next(m for m in result['metrics'] if m['label']=='p-value')['value']==receipt['p_value']
        assert not any('95%' in m['label'] for m in result['metrics'])
        if method=='ttest':
            effect=next(table['rows'][0] for table in result['tables'] if table['title']=='Mean inference')
            assert effect['difference']==receipt['estimate']
            assert effect['degrees_of_freedom']==receipt['df']


def test_degenerate_mean_and_mathematical_minimum_preflight():
    frame=pd.DataFrame({'a':[7.,7.],'b':[3.,3.]});saved=storage.save('Constants',frame)
    for method,features in [('onesample_t',['a']),('paired_t',['a','b'])]:
        request=AnalysisConfig(method=method,features=features,execution_mode='exact')
        assert check(saved['id'],request)['valid']
        result=analysis.run(frame,request)
        assert result['mean_inference']['interval_status']=='degenerate_empirical'
        assert result['mean_inference']['statistic'] is None


def test_hotelling_exact_mapping_and_n_equal_p_plus_one():
    frame=pd.DataFrame({'a':[0.,1.,3.],'b':[2.,4.,1.]});saved=storage.save('Hotelling',frame)
    request=AnalysisConfig(method='hotelling',features=['a','b'],null_mean_by_feature={'b':2.,'a':1.},execution_mode='exact')
    assert check(saved['id'],request)['valid']
    value=analysis.run(frame,request)['hotelling']
    assert value['n']==3 and value['p']==2 and value['null_source']=='feature_mapping'
    for invalid in [{},{'a':1.},{'a':1.,'b':2.,'extra':0.}]:
        bad=request.model_copy(update={'null_mean_by_feature':invalid})
        assert not check(saved['id'],bad)['valid']
        with pytest.raises(HTTPException):analysis.run(frame,bad)


def test_streamed_residual_full_population_and_bounded_output():
    with duckdb.connect() as connection:
        source='SELECT i::DOUBLE AS a,(i+CASE WHEN i<5000 THEN 0 ELSE 10 END)::DOUBLE AS p FROM range(120004)t(i)'
        value=build(connection,source,'a','p',max_points=200,evaluation={'evaluation_id':'same-evaluation','test_rows':120004})
        for component in value.values():
            assert component['status']=='available'
            assert component['receipt']['evaluation_rows']==120004
            assert component['receipt']['valid_rows']==120004
            assert component['evaluation']['evaluation_id']=='same-evaluation'
            assert len(component['plot']['data'])<=200
        summary=value['residual_distribution']['tables'][0]
        assert summary
        # The first display-cap rows have zero residual; full mean must include the rest.
        metrics=value['residual_distribution']['metrics']
        assert any(m.get('value')==pytest.approx(-10*115004/120004) for m in metrics if isinstance(m.get('value'),(int,float)))


def test_streamed_signed_mean_preserves_cancellation():
    with duckdb.connect() as connection:
        value=build(connection,"SELECT * FROM(values(1e308::DOUBLE,0::DOUBLE),(1::DOUBLE,0::DOUBLE),(-1e308::DOUBLE,0::DOUBLE))t(a,p)",'a','p')
        assert value['residual_distribution']['status']=='available'
        assert any(m.get('value')==pytest.approx(1/3) for m in value['residual_distribution']['metrics'] if isinstance(m.get('value'),(int,float)))


def test_catalog_policies_and_no_derived_selections():
    value=catalog()
    registered={method for category in value['categories'] for method in category['methods']}
    assert set(value['feature_policies'])==registered
    assert all(method in value['input_roles'] for method in ['onesample_t','paired_t','ttest','hotelling','regression','ridge','logistic_classification'])
    # Measure the HTTP serialization. The compatibility response includes all
    # controls; navigation and input setup fetch only their own projections.
    from starlette.responses import JSONResponse
    from app.analysis_runs import analysis_catalog
    assert len(JSONResponse(value).body) < 240 * 1024
    for view, key, limit in [('navigation', 'categories', 4096), ('inputs', 'feature_policies', 24000)]:
        projection = analysis_catalog(view)
        assert projection == {key: value[key]}
        assert len(JSONResponse(projection).body) < limit
    from app.features.analytics.agent_catalog import discover
    default_discovery=discover()
    assert default_discovery['method_count']==len(registered)
    assert len(json.dumps(default_discovery,ensure_ascii=False).encode())<64000
    detailed_discovery=discover(['hdbscan','bootstrap_mean_ci','seasonal_decompose','agglomerative_clustering','sarima','random_forest_classification','gradient_boosting_classification','gaussian_mixture'])
    assert len(detailed_discovery['details'])==8
    assert len(json.dumps(detailed_discovery,ensure_ascii=False).encode())<64000
    kinds=chart_catalog()['charts'];assert len(kinds)==47
    missing=next(item for item in kinds if item['kind']=='missingness')
    assert missing['required_extra']==['dimensions'] and missing['dimension_limit']==20
    assert not missing['missingness_contract']['numeric_y_required']
    for kind in ['pacf','missingness']:
        assert selection_roles(charts.ChartConfig(kind=kind),{})==[]
    assert len(json.dumps(chart_catalog(),ensure_ascii=False).encode())<64000


def test_streamed_bin_means_are_not_cancellation_zeros():
    with duckdb.connect() as connection:
        result=build(connection,"SELECT * FROM(values(1e308::DOUBLE,0::DOUBLE),(1::DOUBLE,0::DOUBLE),(-1e308::DOUBLE,0::DOUBLE))t(a,p)",'a','p')
        rows=next(table['rows'] for table in result['residual_vs_fitted']['tables'] if table['title']=='Prediction-bin residual summary')
        assert len(rows)==1 and rows[0]['count']==3
        assert rows[0]['mean_residual']==pytest.approx(1/3)


def test_streamed_exact_difference_rank_prevents_negative_qq_line():
    with duckdb.connect() as connection:
        result=build(connection,'SELECT * FROM(values(1e16::DOUBLE,0::DOUBLE),(1e16::DOUBLE,1::DOUBLE))t(a,p)','a','p')['residual_qq']
        assert result['status']=='available'
        assert [Decimal(point['observed_text']) for point in result['plot']['data']]==[Decimal('9999999999999999'),Decimal('10000000000000000')]
        segment=result['plot']['qq']['reference_segments'][0]
        assert Decimal(segment['q1_text'])==Decimal('9999999999999999.25')
        assert Decimal(segment['q3_text'])==Decimal('9999999999999999.75')
        assert segment['slope']>0


def test_hotelling_sample_preflight_validates_actual_selected_matrix(monkeypatch):
    import app.features.analytics.hotelling as hotelling
    frame=pd.DataFrame({'a':np.arange(60,dtype=float),'b':np.sin(np.arange(60))})
    saved=storage.save('Sample rank',frame)
    request=AnalysisConfig(method='hotelling',features=['a','b'],execution_mode='sample',sample_size=13)
    original=hotelling.validate;observed=[]
    def spy(values,*args,**kwargs):
        observed.append(np.array(values,copy=True))
        return original(values,*args,**kwargs)
    monkeypatch.setattr(hotelling,'validate',spy)
    value=check(saved['id'],request)
    assert value['valid'],value
    assert observed[0].shape==(13,2)
    assert value['automatic_selection']['selected_rows']==13


def test_streamed_bin_local_scale_keeps_tiny_error_visible():
    with duckdb.connect() as connection:
        # Different fitted bins: huge errors must not set the tiny bin's moments.
        result=build(connection,"SELECT * FROM(values(2e-300::DOUBLE,1e-300::DOUBLE),(0::DOUBLE,1e308::DOUBLE))t(a,p)",'a','p')
        rows=next(table['rows'] for table in result['residual_vs_fitted']['tables'] if table['title']=='Prediction-bin residual summary')
        assert rows[0]['count']==1
        assert Decimal(rows[0]['mae_text'])>0 and Decimal(rows[0]['rmse_text'])>0
        assert rows[0]['mae']==pytest.approx(1e-300,abs=0)
