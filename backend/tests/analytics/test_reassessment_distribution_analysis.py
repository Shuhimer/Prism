import duckdb
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm
from app.analysis import AnalysisConfig
from app.features.analytics.descriptive_distribution import run_frame,run_sql,preflight


@pytest.mark.parametrize('method',['ecdf','qq'])
@pytest.mark.parametrize('values',[[7.],[7.,7.,7.],[np.nan,7.,np.inf]])
def test_descriptive_singleton_constant_and_finite_cohort(method,values):
    frame=pd.DataFrame({'x':values})
    spec=AnalysisConfig(method=method,features=['x'],execution_mode='exact')
    result=run_frame(frame,spec)
    assert result['used_rows']==int(np.isfinite(values).sum())
    assert result['distribution_diagnostic']['constant_or_singleton']
    assert result['plot']['selections']==[]
    if method=='ecdf':assert result['plot']['data'][-1]['value']==1
    else:
        assert all(row['y']==7 for row in result['plot']['data'])
        if result['used_rows']==1:assert result['plot']['qq']['reference_segments']==[]


def test_ecdf_high_distinct_counts_all_observations_not_sample():
    con=duckdb.connect();source='SELECT i::DOUBLE x FROM range(1000000) t(i)'
    spec=AnalysisConfig(method='ecdf',features=['x'])
    result=run_sql(con,source,spec,{'rows':1000000,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True}]})
    assert result['source_rows']==result['used_rows']==1000000 and not result['sampled']
    assert result['distribution_diagnostic']['display_mode']=='binned'
    points=result['plot']['data']
    assert len(points)<=62 and points[-1]['value']==1
    assert sum(point['count'] for point in points)==1000000


def test_qq_hazen_type7_reference_full_ranks_before_display():
    frame=pd.DataFrame({'x':np.arange(6001,dtype=float)})
    result=run_frame(frame,AnalysisConfig(method='qq',features=['x']))
    plot=result['plot']
    assert result['used_rows']==6001 and len(plot['data'])==5000
    assert plot['data'][0]['rank']==1 and plot['data'][-1]['rank']==6001
    assert plot['data'][0]['x']==pytest.approx(norm.ppf(.5/6001))
    line=plot['qq']['reference_segments'][0]
    assert line['q1']==1500 and line['q3']==4500
    assert result['distribution_diagnostic']['display_mode']=='rank_thinned'


def test_explicit_sample_is_separate_from_full_rank_display_and_preflight():
    frame=pd.DataFrame({'x':np.r_[np.arange(1000,dtype=float),[np.nan,np.inf]]})
    spec=AnalysisConfig(method='qq',features=['x'],execution_mode='sample',sample_size=17)
    result=run_frame(frame,spec)
    assert result['source_rows']==1002 and result['used_rows']==17 and result['sampled']
    assert result['automatic_selection']['eligible_rows']==1000 and result['automatic_selection']['seed']==42
    assert result['distribution_diagnostic']['cohort_scope']=='explicit_uniform_sample'
    con=duckdb.connect();con.register('input',frame)
    checked=preflight(con,'SELECT * FROM input',spec,{})
    assert checked['valid'] and checked['distribution_scope']['selected_rows']==17
    assert checked['automatic_selection']==result['automatic_selection']
    assert checked['automatic_selection']['population_rows']==1002
    assert checked['automatic_selection']['eligible_rows']==1000
    assert checked['automatic_selection']['excluded_invalid_rows']==2


@pytest.mark.parametrize('method',['qq','normality'])
def test_wide_csv_qq_plots_fit_cluster_job_and_preserve_full_ranks(tmp_path,monkeypatch,method):
    import json
    from app import imports, storage, sql_analysis

    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    columns=[f'feature_{i}' for i in range(132)]
    frame=pd.DataFrame(np.random.default_rng(12).normal(size=(1455,132)),columns=columns)
    csv_path=tmp_path/'measurements.csv'
    frame.to_csv(csv_path,index=False)
    saved=imports.ingest(csv_path.name,csv_path)
    result=sql_analysis.run(saved['id'],AnalysisConfig(method=method,features=columns[:28]))
    assert len(json.dumps(result,allow_nan=False).encode()) < 8*1024*1024
    assert [entry['column'] for entry in result['column_results']] == columns[:28]
    for entry in result['column_results']:
        child=entry['result']
        assert child['used_rows']==1455 and not child['sampled']
        plot=child['plot']
        assert 2 <= len(plot['data']) <= 5000//28
        assert [plot['data'][i]['rank'] for i in (0,-1)] == [1,1455]
        line=plot['qq']['reference_segments'][0]
        assert [line['q1'],line['q3']]==pytest.approx(frame[entry['column']].quantile([.25,.75]).values)
