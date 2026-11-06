"""Profiles are generated once per physical version and reused by AI and analysis."""
import json
import sqlite3
import numpy as np
import pandas as pd
import pytest
from app import agent, storage, execution, engine, managed_sources
from app.analysis import AnalysisConfig
from app.features.analytics.feature_candidates import recommend
from app.features.datasets.statistics import ensure, complete
from ..support.managed_sources import source, create, refresh


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path/'stats.sqlite3')


@pytest.mark.parametrize('backend', ['polars', 'duckdb'])
def test_registration_statistics_are_finite_and_reused(local, monkeypatch, backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', backend)
    data = storage.save('statistics', pd.DataFrame({'value': [1., 2., 3., np.inf, -np.inf, np.nan], 'binary': [0., 1., 1., 0., np.nan, 1.], 'text': ['a', 'b', None, None, 'a', 'b']}))
    assert complete(data)
    stat = next(s for s in data['summary'] if s['column']=='value')
    assert stat['count']==3 and stat['mean']==2 and stat['std']==1 and stat['median']==2
    assert stat['unique_finite']==3 and stat['non_binary']==2 and not stat['median_approximate']
    def forbidden(*args, **kwargs):pytest.fail('Cached marginal statistics must not scan the source')
    monkeypatch.setattr(engine, 'session', forbidden)
    monkeypatch.setattr(execution, 'profile', forbidden)
    for method in ['normality', 'pca', 'descriptive', 'association_rules']:
        result = recommend(data['id'], AnalysisConfig(method=method))
        assert result['statistics_source']=='persisted_dataset_version'
    meta = agent.metadata(data['id'], {'columns':['value','text']})
    assert meta['columns'][0]['median']==2 and meta['statistics_source']=='persisted_dataset_version'


@pytest.mark.parametrize('backend', ['polars', 'duckdb'])
def test_large_profile_marks_bounded_median_approximation(local, monkeypatch, backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', backend)
    values=np.arange(100001,dtype=float)
    data=storage.save('large',pd.DataFrame({'value':values}))
    stats=data['summary'][0]
    assert stats['median_approximate'] and stats['unique_approximate']
    assert stats['std']==pytest.approx(values.std(ddof=1))
    assert abs(stats['median']-50000)<5000
    assert agent.metadata(data['id'],{'columns':['value']})['columns'][0]['median']==stats['median']


def test_legacy_profile_upgrade_persists_once(local, monkeypatch):
    data=storage.save('legacy',pd.DataFrame({'x':range(12),'y':range(12)}))
    with storage.connect() as conn:
        old=json.loads(conn.execute('SELECT profile_json FROM datasets WHERE id=?',(data['id'],)).fetchone()[0])
        old.pop('statistics_version')
        for s in old['summary']:
            for key in ['median','std','non_binary','unique_finite']:s.pop(key)
        conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(old),data['id']))
    original=execution.profile;calls=[]
    def profile(identifier):calls.append(identifier);return original(identifier)
    monkeypatch.setattr(execution,'profile',profile)
    assert complete(ensure(data['id']))
    assert complete(ensure(data['id']))
    recommend(data['id'],AnalysisConfig(method='normality'))
    agent.metadata(data['id'],{'columns':['x']})
    assert calls==[data['id']]


def test_role_joint_missingness_is_not_inferred_from_marginal_cache(local):
    data=storage.save('disjoint',pd.DataFrame({'x':[1.,2.,3.]+[None]*3,'target':[None]*3+[1.,2.,3.]}))
    result=recommend(data['id'],AnalysisConfig(method='ridge',target='target'))
    x=next(c for c in result['candidates'] if c['column']=='x')
    assert x['count']==3 and x['joint_count']==0 and not x['eligible']


def test_online_refresh_publishes_new_statistics_and_keeps_pinned_old_version(source):
    identifier=create()['id'];assert refresh(identifier)['status']=='succeeded'
    old=ensure(identifier);physical=old['version_id']
    old_mean=next(s['mean'] for s in old['summary'] if s['column']=='value')
    with storage.pin_scope({identifier:physical}):
        with sqlite3.connect(source) as conn:conn.execute('UPDATE facts SET value=50')
        assert refresh(identifier)['status']=='succeeded'
        assert ensure(identifier)['version_id']==physical
        assert agent.metadata(identifier,{'columns':['value']})['columns'][0]['mean']==old_mean
    current=ensure(identifier)
    assert current['version_id']!=physical and complete(current)
    assert agent.metadata(identifier,{'columns':['value']})['columns'][0]['mean']==50
    assert recommend(identifier,AnalysisConfig(method='normality'))['physical_version_id']==current['version_id']


@pytest.mark.parametrize('missing_all', [False, True])
def test_simultaneous_first_requests_build_once(local, monkeypatch, missing_all):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    import time
    data=storage.save('legacy',pd.DataFrame({'x':range(20)}))
    with storage.connect() as conn:
        if missing_all:
            conn.execute('UPDATE datasets SET profile_json=NULL WHERE id=?',(data['id'],))
        else:
            profile=json.loads(conn.execute('SELECT profile_json FROM datasets WHERE id=?',(data['id'],)).fetchone()[0])
            profile['summary'][0].pop('std')  # Same version but incomplete also upgrades.
            conn.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(profile),data['id']))
    original=execution.profile;calls=[];lock=Lock()
    def build(identifier):
        with lock:calls.append(identifier)
        time.sleep(.03)
        return original(identifier)
    monkeypatch.setattr(execution,'profile',build)
    with ThreadPoolExecutor(max_workers=6) as pool:
        profiles=list(pool.map(lambda _:ensure(data['id']),range(6)))
    assert all(complete(profile) for profile in profiles)
    assert calls==[data['id']]


def test_cluster_advisory_lock_has_its_own_session_and_releases_on_error(monkeypatch):
    from app.cluster import db
    import psycopg
    from contextlib import contextmanager
    events=[]
    class Connection:
        def execute(self,sql,args=None):events.append((sql,args))
    @contextmanager
    def connect(*args,**kwargs):
        assert kwargs['autocommit']
        events.append('opened')
        try:yield Connection()
        finally:events.append('closed')
    monkeypatch.setenv('PRISM_DATABASE_URL','postgresql://test')
    monkeypatch.setattr(psycopg,'connect',connect)
    with pytest.raises(RuntimeError):
        with db.dataset_statistics_lock('workspace:version'):
            raise RuntimeError('worker failed')
    assert events[0]=='opened' and events[-1]=='closed'
    assert any(isinstance(event,tuple) and 'pg_advisory_lock' in event[0] for event in events)


@pytest.mark.parametrize('repetitions', [1, 10001])
def test_polars_streaming_binary_statistics_preserve_null_and_finite_semantics(local, monkeypatch, repetitions):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE', 'polars')
    values=[None, np.nan, np.inf, -np.inf, -0., 0., 1., 1., -2., 2.]*repetitions
    profile=storage.save('binary edge cases', pd.DataFrame({'value':values,'empty':np.full(len(values),np.nan)}))
    stats={item['column']:item for item in profile['summary']}
    finite=np.array([0.,0.,1.,1.,-2.,2.]*repetitions)
    assert stats['value']['count']==6*repetitions
    assert stats['value']['non_binary']==2*repetitions
    assert stats['value']['unique_finite']==4
    assert stats['value']['mean']==pytest.approx(finite.mean())
    assert stats['value']['std']==pytest.approx(finite.std(ddof=1))
    assert stats['empty']['count']==0 and stats['empty']['non_binary']==0
    assert stats['empty']['mean'] is None and stats['empty']['median'] is None
    assert stats['value']['median_approximate']==(repetitions>1)
