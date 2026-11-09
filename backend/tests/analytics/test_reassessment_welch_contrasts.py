import duckdb
import numpy as np
import pandas as pd
import pytest
from scipy import stats
from app import analysis
from app.analysis import AnalysisConfig
from app.features.analytics import welch_anova
from app.features.analytics.welch_contrasts import rows_of


def request(features=['x'],**kwargs):return AnalysisConfig(method='welch_anova',features=features,group='g',execution_mode='exact',welch_contrasts='all_pairs',**kwargs)


def test_exact_raw_mean_cancellation_frame_and_sql():
    frame=pd.DataFrame({'x':[-1e308,1.,1e308,-1e308,2.,1e308],'g':['A']*3+['B']*3})
    con=duckdb.connect();con.register('input',frame)
    profile={'rows':6,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True},{'name':'g','dtype':'VARCHAR','numeric':False}]}
    for result in [welch_anova.run_frame(frame,request()),welch_anova.run_sql(con,'SELECT * FROM input',request(),profile)]:
        assert [row['mean'] for row in result['welch_test']['groups']]==pytest.approx([1/3,2/3])
        assert rows_of(result)[0]['estimate']==pytest.approx(-1/3)


def test_valid_pair_not_blocked_by_invalid_third_group_and_one_zero_variance():
    frame=pd.DataFrame({'x':[1.,1.,1.,2.,3.,5.,8.],'g':['A']*3+['B']*3+['C']})
    result=welch_anova.run_frame(frame,request(confidence_level=.9))
    assert result['welch_test']['test_status']=='unavailable_group_size'
    rows=rows_of(result);valid=rows[0]
    with pytest.warns(RuntimeWarning,match='Precision loss'):
        expected=stats.ttest_ind([1.,1.,1.],[2.,3.,5.],equal_var=False)
    assert valid['test_status']=='computed' and valid['statistic']==pytest.approx(expected.statistic)
    assert valid['p_value']==pytest.approx(expected.pvalue)
    assert valid['ci_lower']==pytest.approx(expected.confidence_interval(.9).low)
    assert valid['p_value_holm']==pytest.approx(min(1,3*expected.pvalue))
    assert result['welch_contrasts']['requested_comparisons']==3
    assert result['welch_contrasts']['unavailable_comparisons']==2


def test_global_feature_pair_holm_includes_unavailable_and_separate_omnibus():
    rng=np.random.default_rng(45)
    frame=pd.DataFrame({'x':np.r_[rng.normal(0,1,8),rng.normal(2,1,8),rng.normal(4,1,8)],'missing':np.nan,'g':np.repeat(['A','B','C'],8)})
    result=analysis.run(frame,request(['x','missing']))
    family=result['welch_contrasts'];assert family['requested_comparisons']==6 and family['feature_count']==2
    table=next(t for t in result['tables'] if t['title']=='Welch pairwise contrasts')
    assert len(table['rows'])==6 and family['available_p_values']==3
    expected=0
    for i,row in enumerate(sorted((r for r in table['rows'] if r['p_value'] is not None),key=lambda r:r['p_value'])):
        expected=max(expected,min(1,row['p_value']*(6-i)))
        assert row['p_value_holm']==pytest.approx(expected)
        assert row['coverage']=='pointwise'
    assert result['multiple_testing']['family_size']==2
    assert all(child['result']['welch_contrasts']['requested_comparisons']==6 for child in result['column_results'])


def test_root_three_feature_family_nine_contrasts_four_valid():
    frame=pd.DataFrame({'x':[1.,2.,4.,6.,5.,7.,8.,10.,np.nan,np.nan,np.nan,np.nan],
                        'z':[1.,3.,4.,7.,5.,8.,10.,13.,6.,9.,11.,15.],
                        'constant':7.,'g':np.repeat(['A','B','C'],4)})
    result=analysis.run(frame,request(['x','z','constant']))
    receipt=result['welch_contrasts']
    assert receipt['requested_comparisons']==9 and receipt['available_p_values']==4 and receipt['unavailable_comparisons']==5
    rows=next(table['rows'] for table in result['tables'] if table['title']=='Welch pairwise contrasts')
    assert len(rows)==9
    assert [(row['first_group'],row['second_group']) for row in rows[:3]]==[('A','B'),('A','C'),('B','C')]
    assert rows[0]['test_status']=='computed' and all(row['test_status']=='unavailable_group_size' for row in rows[1:3])
    assert all(row['test_status']=='unavailable_zero_variance' and row['interval_status']=='degenerate_empirical' for row in rows[-3:])


def test_actual_api_full_family_preflight_and_distribution_parity(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app
    from ..support.analysis_jobs import complete
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'contrast-api.sqlite')
    frame=pd.DataFrame({'x':[1.,2.,4.,6.,5.,7.,8.,10.,np.nan,np.nan,np.nan,np.nan],
                        'z':[1.,3.,4.,7.,5.,8.,10.,13.,6.,9.,11.,15.],
                        'constant':7.,'g':np.repeat(['A','B','C'],4)})
    with TestClient(app) as client:
        dataset=storage.save('full requested family',frame)['id']
        config=request(['x','z','constant']).model_dump()
        checked=client.post(f'/api/datasets/{dataset}/analysis/validate',json=config)
        assert checked.status_code==200 and checked.json()['valid'],checked.text
        assert checked.json()['contrast_family']['requested_comparisons']==9
        assert checked.json()['contrast_family']['eligible_comparisons']==4
        result=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))['result']['analysis']
        assert result['welch_contrasts']['available_p_values']==4
        for method in ['ecdf','qq']:
            config={'method':method,'features':['constant'],'execution_mode':'exact'}
            assert client.post(f'/api/datasets/{dataset}/analysis/validate',json=config).json()['valid']
            result=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))['result']['analysis']
            assert result['used_rows']==12 and result['distribution_diagnostic']['constant_or_singleton']


def test_invalid_feature_stays_in_family_without_borrowing_other_features_sample_n():
    frame=pd.DataFrame({'x':[1.,2.,4.,7.,8.,10.],'text':['word']*6,'g':['A']*3+['B']*3})
    result=analysis.run(frame,request(['x','text']))
    assert result['welch_contrasts']['requested_comparisons']==2
    assert result['welch_contrasts']['available_p_values']==1
    rows=next(table['rows'] for table in result['tables'] if table['title']=='Welch pairwise contrasts')
    failed=next(row for row in rows if row['feature']=='text')
    assert failed['test_status']=='unavailable_feature' and failed['n_first'] is None and failed['n_second'] is None
    assert failed['first_group']=='A' and failed['second_group']=='B'
    assert failed['first_group_type']==rows[0]['first_group_type']
