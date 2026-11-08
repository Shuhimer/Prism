"""Rare fitted clusters must not make a bounded diagnostic crash the analysis."""
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import silhouette_score
from app import storage,sql_analysis
from app.analysis import AnalysisConfig
from app.features.analytics.clustering_metrics import bounded_silhouette
from app.features.analytics.preflight import check


def test_rare_cluster_missing_from_diagnostic_sample_is_explicitly_unavailable():
    points=np.zeros((2000,2));points[0]=100;labels=np.zeros(2000,dtype=int);labels[0]=1
    score,note=bounded_silhouette(points,labels)
    assert score is None and 'bounded evaluation sample' in note and 'retained' in note


def test_bounded_score_matches_uniform_sampling_and_identifies_its_scope():
    rng=np.random.default_rng(52);points=np.r_[rng.normal(-3,.5,(1200,2)),rng.normal(3,.5,(1200,2))];labels=np.repeat([0,1],1200)
    score,note=bounded_silhouette(points,labels)
    assert score==pytest.approx(silhouette_score(points,labels,sample_size=1000,random_state=42))
    assert 'not a whole-population score' in note
    score,note=bounded_silhouette(points[:100],np.repeat([0,1],50))
    assert score==pytest.approx(silhouette_score(points[:100],np.repeat([0,1],50))) and not note


@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_valid_rare_cluster_fit_keeps_results_when_silhouette_sample_degenerates(tmp_path,monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine);monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db')
    x=np.zeros(2000);x[0]=100;source=storage.save('Rare cluster',pd.DataFrame({'x':x,'z':x*2}))
    spec=AnalysisConfig(method='kmeans',features=['x','z'],k=2)
    assert check(source['id'],spec)['valid']
    result=sql_analysis.run(source['id'],spec)
    assert result['used_rows']==2000 and result['metrics'][0]['value']==2
    assert 'Silhouette' not in [item['label'] for item in result['metrics']]
    assert any('Silhouette is unavailable' in note for note in result['notes'])


def test_custom_model_seed_is_not_misreported_as_the_diagnostic_seed(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db')
    rng=np.random.default_rng(7);source=storage.save('Custom seed',pd.DataFrame(rng.normal(size=(40,2)),columns=['x','z']))
    result=sql_analysis.run(source['id'],AnalysisConfig(method='kmeans',features=['x','z'],k=2,hyperparameters={'seed':7}))
    assert not any('random_state=42' in note for note in result['notes'])
    assert result['applied_parameters']['parameters']['random_state']==7
