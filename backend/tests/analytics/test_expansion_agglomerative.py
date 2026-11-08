"""Scientific and cohort checks independent of hierarchy label numbering."""
from types import SimpleNamespace
from decimal import Decimal, localcontext
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from scipy.cluster.hierarchy import linkage, fcluster
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import StandardScaler
from app.features.analytics import agglomerative as module


def request(k=2, linkage='ward', metric='euclidean', **updates):
    args = dict(execution_mode='exact', persist_model=False, scenario_run_id=None, scenario=None,
                tuning=SimpleNamespace(enabled=False), hyperparameters=SimpleNamespace(
                    agglomerative_clusters=k, agglomerative_linkage=linkage, agglomerative_metric=metric))
    args.update(updates)
    return SimpleNamespace(**args)


def run(values, req=None):
    frame = pd.DataFrame(values)
    return module.run(frame, req or request(), list(frame), {})


@pytest.mark.parametrize('method,metric', [('ward','euclidean'),('average','euclidean'),('complete','manhattan'),('single','cosine')])
def test_partition_and_merge_distances_independent_scipy(method,metric):
    values = np.random.default_rng(8).normal(size=(35,3)) * [100,.01,7] + [1000,2,-10]
    output = run(values,request(3,method,metric))
    expected = linkage(StandardScaler().fit_transform(values), method=method, metric='cityblock' if metric=='manhattan' else metric)
    labels = [row['group'] for row in output['plot']['data']]
    assert adjusted_rand_score(fcluster(expected,3,criterion='maxclust'),labels) == 1
    assert [row['distance'] for row in output['tables'][2]['rows']] == pytest.approx(expected[:,2])
    assert [row['merged_size'] for row in output['tables'][2]['rows']] == list(expected[:,3])


def test_one_cluster_constant_and_original_units():
    result = run([[7],[7],[7]],request(1))
    assert result['tables'][0]['rows'] == [{'cluster':1,'count':3,'fraction':1.}]
    assert result['tables'][1]['rows'][0]['mean'] == 7
    assert all(p['x']==0 and p['y']==0 for p in result['plot']['data'])
    assert result['agglomerative_model']['constant_features'] == [0]


def test_cosine_centered_zero_rejected_without_drop():
    with pytest.raises(HTTPException) as caught:
        run([[-1],[0],[1]], request(2,'average','cosine'))
    assert 'zero vector' in caught.value.detail


def test_extreme_coordinates_and_cluster_means_are_finite():
    result = run([[-1.7e308],[-1.6e308],[1.6e308],[1.7e308]])
    assert all(np.isfinite(row['x']) for row in result['plot']['data'])
    assert sorted(row['mean'] for row in result['tables'][1]['rows']) == pytest.approx([-1.65e308,1.65e308])


def test_complete_rows_and_bounded_anonymous_merge_profile():
    values=np.arange(105,dtype=float).reshape(-1,1)
    values[3]=np.nan
    result=run(values)
    assert result['used_rows']==104 and result['dropped_rows']==1
    receipt=result['agglomerative_model']
    assert receipt['displayed_merges']==40 and receipt['omitted_merges']==63
    assert result['tables'][2]['rows'][-1]['merged_size']==104
    assert set(result['tables'][2]['rows'][0])=={'step','distance','merged_size'}
    assert 'labels' not in receipt and 'children' not in receipt


def test_preflight_validation_does_not_fit(monkeypatch):
    monkeypatch.setattr(module.AgglomerativeClustering,'fit',lambda *a:pytest.fail('preflight fitted model'))
    cohort=module.validate_cohort(pd.DataFrame({'x':[1,2,3]}),request(),['x'])
    assert cohort.summary['fitted_rows']==3
    assert not any(isinstance(v,np.ndarray) for v in cohort.summary.values())


@pytest.mark.parametrize('values,req,detail', [([[0],[1]],request(3),'complete observations'),
    ([[0],[1]],request(1,'ward','cosine'),'Ward'),
    (np.arange(2001).reshape(-1,1),request(),'budget'),
    ([[0],[1]],request(execution_mode='latest'),'supports auto'),
    ([[0],[1]],request(persist_model=True),'storage')])
def test_invalid_contracts(values,req,detail):
    with pytest.raises(HTTPException) as caught:run(values,req)
    assert detail in caught.value.detail


def test_affine_scale_invariance_and_permutation():
    values=np.random.default_rng(12).normal(size=(40,2))
    first=run(values)
    order=np.random.default_rng(13).permutation(40)
    second=run((values*[1e6,.001]+[4e6,7])[order])
    labels=[p['group'] for p in first['plot']['data']]
    other=np.array([p['group'] for p in second['plot']['data']])[np.argsort(order)]
    assert adjusted_rand_score(labels,other)==1


def test_reported_cluster_means_match_original_cohort():
    values=np.r_[np.random.default_rng(4).normal(-3,.1,(15,2)),np.random.default_rng(5).normal(3,.1,(15,2))]*[100,.001]+[500,7]
    result=run(values)
    labels=np.array([int(row['group'].split()[-1]) for row in result['plot']['data']])
    for row in result['tables'][1]['rows']:
        assert row['mean']==pytest.approx(values[labels==row['cluster'],row['feature']].mean(),rel=1e-12)


@pytest.mark.parametrize('engine',['duckdb','polars'])
def test_public_frame_sql_filtered_cohort_and_prefit_validation(tmp_path,monkeypatch,engine):
    from app import analysis,sql_analysis,storage
    from app.features.analytics.preflight import check
    from app.query_models import CrossFilter
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'agglo.sqlite')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.delenv('DATA_VIZ_MODE',raising=False)
    frame=pd.DataFrame({'x':np.r_[np.linspace(-5,-3,20),np.linspace(3,5,20)],'cohort':['first']*20+['second']*20})
    frame.loc[0,'x']=np.nan
    dataset=storage.save('hierarchical',frame)
    req=analysis.AnalysisConfig(method='agglomerative_clustering',features=['x'],execution_mode='auto',hyperparameters={'agglomerative_clusters':2})
    with monkeypatch.context() as context:
        context.setattr(module.AgglomerativeClustering,'fit',lambda *a:pytest.fail('preflight must not fit'))
        assert check(dataset['id'],req)['valid']
    sql=sql_analysis.run(dataset['id'],req)
    direct=analysis.run(frame,req)
    assert sql['used_rows']==direct['used_rows']==39
    assert sql['agglomerative_model']['clusters']==2
    assert sql['automatic_selection']['excluded_invalid_rows']==1
    assert sorted(row['count'] for row in sql['tables'][0]['rows'])==[19,20]
    filtered=sql_analysis.run(dataset['id'],req,[CrossFilter(column='cohort',operator='in',values=['second'])])
    assert filtered['source_rows']==filtered['used_rows']==20


def test_exact_large_translation_preserves_standardized_geometry():
    values=np.array([[0.,0.],[2.,1.],[4.,0.],[6.,1.]])
    translated=values+np.array([1e16,0.])
    frame=pd.DataFrame(translated)
    cohort=module.validate_cohort(frame,request(),list(frame))
    expected=StandardScaler().fit_transform(values)
    assert cohort.scaled==pytest.approx(expected,abs=1e-14)
    with localcontext() as context:
        context.prec=80
        reconstructed=np.array([[float(cohort.scales[j].fma(Decimal.from_float(float(z)),cohort.centers[j])) for j,z in enumerate(row)] for row in cohort.scaled])
    np.testing.assert_array_equal(reconstructed, translated)
    first=run(values)
    second=run(translated)
    assert adjusted_rand_score([p['group'] for p in first['plot']['data']],[p['group'] for p in second['plot']['data']])==1


def test_cluster_descriptive_means_accumulate_raw_members_not_inverse_coordinates():
    output=run([[1e16],[1.],[1.]])
    small=[row for row in output['tables'][0]['rows'] if row['count']==2][0]['cluster']
    mean=next(row for row in output['tables'][1]['rows'] if row['cluster']==small)
    assert mean['mean']==1 and mean['status']=='finite'
