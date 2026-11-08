"""Settings-aware mixture allocation, projection and unsupported workflow gates."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from fastapi.testclient import TestClient
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.aggregate_handlers import get_handler
from app.features.analytics.gaussian_mixture_policy import budget
from app.features.analytics.preflight import check
from app.features.analytics.scope import policy
from app.main import app

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def request(**changes):
    values={'method':'gaussian_mixture','features':['x'],'hyperparameters':{'mixture_components':1}}
    values.update(changes)
    return AnalysisConfig(**values)


def test_budget_is_joint_and_does_not_change_existing_cluster_schema():
    spec=request(features=[f'x{i}' for i in range(10)],hyperparameters={'mixture_components':8,'covariance_type':'full','gmm_n_init':3,'max_iter':1000})
    assert budget(spec)['row_budget']==41
    assert policy(spec)['valid_limit']==policy(spec)['sample_limit']==41
    assert get_handler('gaussian_mixture') is None
    with pytest.raises(ValidationError):AnalysisConfig(method='kmeans',k=1)
    assert request().hyperparameters.gmm_n_init==1
    assert AnalysisConfig(method='kmeans').hyperparameters.n_init==10


def test_preflight_does_not_fit_and_constant_one_component_is_valid(monkeypatch):
    saved=storage.save('constant',pd.DataFrame({'x':[2.0]*5}))
    from sklearn.mixture import GaussianMixture
    monkeypatch.setattr(GaussianMixture,'fit',lambda *args,**kwargs:pytest.fail('preflight must not fit'))
    checked=check(saved['id'],request())
    assert checked['valid'] and checked['valid_rows']==5
    assert any('Constant features' in warning for warning in checked['warnings'])
    assert checked['resource_budget']['row_budget']==10000


def test_exact_uses_complete_projection_not_unrelated_missing_roles():
    frame=pd.DataFrame({'x':[1.,2.,3.,4.,np.nan],'stale':[np.nan]*5})
    saved=storage.save('complete-projection',frame)
    spec=request(execution_mode='exact',target='stale',group='stale',order_column='stale')
    sql=sql_analysis.run(saved['id'],spec)
    direct=run(frame,spec)
    assert sql['used_rows']==direct['used_rows']==4
    assert sql['source_rows']==5 and sql['automatic_selection']['excluded_invalid_rows']==1
    assert sql['mixture_model']['features']==['x']
    assert check(saved['id'],spec)['automatic_selection']==sql['automatic_selection']
    assert sql['mixture_model']['aic']==pytest.approx(direct['mixture_model']['aic'])


def test_auto_budget_preflight_execution_and_strict_exact_agree(monkeypatch):
    rng=np.random.default_rng(42)
    frame=pd.DataFrame({f'x{i}':rng.normal(size=300) for i in range(10)})
    saved=storage.save('joint-work-budget',frame)
    spec=request(features=list(frame.columns),hyperparameters={'mixture_components':8,'covariance_type':'full','gmm_n_init':3,'max_iter':1000})
    checked=check(saved['id'],spec)
    assert checked['valid'] and checked['automatic_selection']['selected_rows']==41
    result=sql_analysis.run(saved['id'],spec)
    assert result['used_rows']==result['sample_rows']==41 and result['source_rows']==300
    assert result['mixture_model']['resource_budget']['row_budget']==41
    assert result['automatic_selection']==checked['automatic_selection']
    exact=spec.model_copy(update={'execution_mode':'exact'})
    assert not check(saved['id'],exact)['valid']
    with pytest.raises(HTTPException,match='41'):sql_analysis.run(saved['id'],exact)


def test_public_scenario_storage_and_tuning_rejected_before_scenario_shortcut(monkeypatch):
    saved=storage.save('unsupported',pd.DataFrame({'x':[1.,2.,3.,4.]}))
    from app.features.analytics import scenarios
    monkeypatch.setattr(scenarios,'saved_result',lambda *a,**k:pytest.fail('must reject before saved scenario shortcut'))
    cases=[{'persist_model':True},{'tuning':{'enabled':True}},{'scenario_run_id':'old-run','scenario':{'values':{'x':1.}}}]
    with TestClient(app) as client:
        for changes in cases:
            body={**request().model_dump(),**changes}
            response=client.post(f"/api/datasets/{saved['id']}/analysis",json=body)
            assert response.status_code==422,response.text


@pytest.mark.parametrize('mode,complete_rows,selected_rows',[('auto',120000,10000),('exact',3,3)])
def test_large_sql_sources_are_projected_and_bounded_before_frame_loading(monkeypatch,mode,complete_rows,selected_rows):
    original=sql_analysis.run_frame
    received=[]
    def bounded(frame,spec):
        received.append((len(frame),list(frame.columns)))
        assert len(frame)<=budget(spec)['row_budget']
        assert list(frame.columns)==['x']
        return original(frame,spec)
    monkeypatch.setattr(sql_analysis,'run_frame',bounded)
    source=f'SELECT CASE WHEN i<{complete_rows} THEN i::DOUBLE END AS x,NULL::DOUBLE stale FROM range(120000) t(i)'
    profile={'rows':120000,'columns':[{'name':'x','numeric':True,'dtype':'DOUBLE'},{'name':'stale','numeric':True,'dtype':'DOUBLE'}]}
    result=sql_analysis._run('unused',request(execution_mode=mode,target='stale',group='stale'),source_override=source,profile_override=profile)
    assert received==[(selected_rows,['x'])]
    assert result['source_rows']==120000 and result['used_rows']==selected_rows
    assert result['automatic_selection']['eligible_rows']==complete_rows


def test_preflight_counts_distinct_model_coordinates_not_high_precision_source_keys():
    from decimal import Decimal
    saved=storage.save('precision-collapse',pd.DataFrame({'x':[Decimal('9007199254740992'),Decimal('9007199254740993')]*3}))
    spec=request(hyperparameters={'mixture_components':2})
    result=check(saved['id'],spec)
    assert not result['valid']
    assert any('distinct complete' in error for error in result['errors'])
