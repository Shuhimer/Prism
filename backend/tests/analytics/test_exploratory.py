import numpy as np
import pandas as pd
import pytest
from scipy import stats
from fastapi import HTTPException
from app.analysis import run, AnalysisConfig

def test_ecdf_ties_and_step():
    value=run(pd.DataFrame({'x':[1,1,2,4,np.nan]}),AnalysisConfig(method='ecdf',features=['x']))
    assert value['plot']['step']=='end'
    assert value['plot']['kind']=='ecdf' and value['plot']['distribution']['mode']=='exact'
    anchor,*observed=value['plot']['data']
    assert anchor['synthetic'] and anchor['value']==0 and anchor['count']==anchor['cumulative_count']==0 and anchor['x']==1
    assert [(row['x'],row['count'],row['cumulative_count'],row['value']) for row in observed]==[(1,2,2,.5),(2,1,3,.75),(4,1,4,1)]
    assert all(not row['synthetic'] and row['upper_inclusive'] for row in observed)
    assert sum(row['count'] for row in value['plot']['data'])==4
    assert value['used_rows']==4 and value['dropped_rows']==1
    assert value['distribution_diagnostic']['excluded_invalid_rows']==1 and not value['sampled']

@pytest.mark.parametrize('method',['mannwhitney','kruskal'])
def test_rank_tests_match_scipy(method):
    a=[1,2,3,4,5];b=[3,4,6,7,9]
    result=run(pd.DataFrame({'x':a+b,'group':['A']*5+['B']*5}),AnalysisConfig(method=method,features=['x'],group='group'))
    expected=stats.mannwhitneyu(a,b,alternative='two-sided',method='asymptotic') if method=='mannwhitney' else stats.kruskal(a,b)
    assert result['metrics'][1]['value']==pytest.approx(expected.pvalue)


def test_normality_and_qq():
    data=np.random.default_rng(42).normal(size=100)
    result=run(pd.DataFrame({'x':data}),AnalysisConfig(method='normality',features=['x']))
    assert result['metrics'][0]['value']==pytest.approx(stats.shapiro(data).statistic)
    result=run(pd.DataFrame({'x':data}),AnalysisConfig(method='qq',features=['x']))
    assert len(result['plot']['data'])==100


def test_lof_detects_isolated_point():
    data=np.random.default_rng(42).normal(scale=.1,size=(100,2));data=np.vstack([data,[20,20]])
    result=run(pd.DataFrame(data,columns=['x','y']),AnalysisConfig(method='lof',features=['x','y'],contamination=.05))
    assert result['tables'][0]['rows'][-1]['label']==-1
    assert result['used_rows']==101

@pytest.mark.parametrize('method,size',[('normality',10001),('ecdf',5001),('lof',10001)])
def test_bounds_are_explicit(method,size):
    frame=pd.DataFrame({'x':np.arange(size),'y':np.arange(size)})
    config=AnalysisConfig(method=method,features=['x','y'],execution_mode='exact')
    if method=='ecdf':
        result=run(frame,config)
        assert result['row_accounting']=='per_column' and not result['sampled']
        assert len(result['column_results'])==2
        for entry in result['column_results']:
            assert entry['status']=='succeeded'
            child=entry['result'];meta=child['plot']['distribution'];points=child['plot']['data']
            assert child['used_rows']==size and child['source_rows']==size and not child['sampled']
            assert meta['mode']=='binned' and meta['approximate'] and meta['valid_rows']==size
            assert len(points)<=62 and points[0]['synthetic'] and points[-1]['x']==size-1
            expected,_=np.histogram(np.arange(size),bins=np.array(meta['edges']))
            assert [point['count'] for point in points[1:]]==expected.tolist()
            assert [point['value'] for point in points[1:]]==pytest.approx(np.cumsum(expected)/size)
            assert points[-1]['value']==1 and sum(point['count'] for point in points)==size
    else:
        with pytest.raises(HTTPException):run(frame,config)

@pytest.mark.parametrize('method',['ecdf','qq','normality','mannwhitney','kruskal','lof'])
def test_api_saved_result_and_dataset_projection(tmp_path,monkeypatch,method):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'analysis.sqlite3')
    with TestClient(app) as client:
        body='x,y,g\n'+''.join(f'{i},{i*i},{"A" if i<10 else "B"}\n' for i in range(20))
        response=client.post('/api/datasets',files={'file':('data.csv',body.encode())})
        assert response.status_code==200,response.text
        response=client.post(f'/api/datasets/{response.json()["id"]}/analysis',json={'method':method,'features':['x','y'],'group':'g'})
        assert response.status_code==200,response.text
        assert response.json()['method']==method


def test_kruskal_excludes_small_groups_and_matches_scipy(tmp_path,monkeypatch):
    from app import storage,sql_analysis
    from app.features.analytics.preflight import check
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    # 11 groups: 3 eligible, 8 sparse (including all-null/nonfinite observations).
    a=list(range(5));b=list(range(10,16));c=list(range(20,27))
    frame=pd.DataFrame({'x':a+b+c+[1,2,3,4,1,np.nan,np.inf,2], 'g':['A']*5+['B']*6+['C']*7+[f'small{i}' for i in range(8)]})
    frame['unused']=np.nan
    spec=AnalysisConfig(method='kruskal',features=['x','unused'],group='g')
    # Every requested column is attempted; an invalid column cannot erase the valid result.
    batch=run(frame,spec);assert batch['column_results'][1]['status']=='failed'
    direct=batch['column_results'][0]['result'];expected=stats.kruskal(a,b,c)
    assert direct['metrics'][1]['value']==pytest.approx(expected.pvalue)
    assert direct['used_rows']==18 and direct['dropped_rows']==8
    assert len(direct['group_selection']['excluded_groups'])==8
    assert len(direct['tables'][1]['rows'])==8
    data=storage.save('sparse groups',frame)
    # Use a typed but unused numeric column for the metadata validation contract.
    spec=AnalysisConfig(method='kruskal',features=['x'],group='g')
    validation=check(data['id'],spec)
    assert validation['valid'],validation
    assert validation['valid_rows']==18
    assert any('small5 (0)' in message for message in validation['warnings'])
    result=sql_analysis.run(data['id'],spec)
    assert result['metrics'][1]['value']==pytest.approx(expected.pvalue)
    assert result['group_selection']['included_groups']==['A','B','C']

@pytest.mark.parametrize('values,groups',[
    ([1,2,3,4,5,6],['A']*5+['B']),
    ([1]*10+[99],['A']*5+['B']*5+['small']),
])
def test_kruskal_rejects_insufficient_or_constant_remaining_groups(tmp_path,monkeypatch,values,groups):
    from app import storage
    from app.features.analytics.preflight import check
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    frame=pd.DataFrame({'x':values,'g':groups});spec=AnalysisConfig(method='kruskal',features=['x'],group='g')
    assert not check(storage.save('invalid',frame)['id'],spec)['valid']
    with pytest.raises(HTTPException):run(frame,spec)


def test_mannwhitney_still_requires_both_groups():
    with pytest.raises(HTTPException):run(pd.DataFrame({'x':[1,2,3],'g':['A','A','B']}),AnalysisConfig(method='mannwhitney',features=['x'],group='g'))


@pytest.mark.parametrize('settings', [
    {'method': 'normality', 'features': ['x']},
    {'method': 'kruskal', 'features': ['x'], 'group': 'group_name'},
    {'method': 'regression', 'features': ['x'], 'target': 'y'},
])
def test_sparse_csv_validates_and_executes_using_only_required_columns(tmp_path, monkeypatch, settings):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app

    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'sparse.sqlite')
    data = pd.DataFrame({'x': np.arange(80, dtype=float), 'y': np.arange(80)**2,
                         'group_name': ['A', 'B'] * 40, 'unused': [None] * 80})
    data.loc[::8, 'x'] = np.nan
    data.loc[1::5, 'y'] = np.nan
    with TestClient(app) as client:
        upload = client.post('/api/datasets', files={'file': ('sparse.csv', data.to_csv(index=False).encode(), 'text/csv')})
        assert upload.status_code == 200, upload.text
        path = f'/api/datasets/{upload.json()["id"]}/analysis'
        checked = client.post(path + '/validate', json=settings)
        assert checked.status_code == 200 and checked.json()['valid'], checked.text
        result = client.post(path, json=settings)
        assert result.status_code == 200, result.text
        assert result.json()['method'] == settings['method']
