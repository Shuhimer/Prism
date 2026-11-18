"""Shared categorical dispatch and Fisher cohort/component cost contracts."""
import pandas as pd
import pytest
from pydantic import ValidationError
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics import aggregate_handlers as handlers
from app.features.analytics.adaptive import guard
from app.features.analytics.catalog import catalog
from app.features.analytics.preflight import check
from app.features.analytics.scope import policy,automatic_strategy

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def test_registry_imports_only_static_registered_modules(monkeypatch):
    assert handlers.AGGREGATE_METHODS=={'chi_square','mcnemar','fisher_exact','binomial_test','sign_test','chi_square_gof'}
    from typing import get_args
    assert handlers.AGGREGATE_METHODS<=set(get_args(AnalysisConfig.model_fields['method'].annotation))
    assert handlers.AGGREGATE_METHODS<=set(catalog()['execution_scopes'])
    assert all(policy(AnalysisConfig(method=method))['streamed'] for method in handlers.AGGREGATE_METHODS)
    calls=[]
    monkeypatch.setattr(handlers,'import_module',lambda name,package:calls.append((name,package)) or name)
    for method in ['regression','descriptive','os','../../outside','app.evil']:
        assert handlers.get_handler(method) is None
    assert not calls
    assert handlers.get_handler('fisher_exact')=='.fisher'
    assert calls==[('.fisher','app.features.analytics')]


def test_fisher_scope_confidence_and_other_aggregate_policies():
    config=AnalysisConfig(method='fisher_exact')
    assert config.confidence_level==.95
    assert automatic_strategy(config)=='full'
    limits=policy(config)
    assert limits['sample_limit']==8000 and limits['sampling'] and limits['streamed']
    assert limits['effect_support_width_limit']==4001 and limits['solver_wall_timeout_seconds']==5
    assert catalog()['parameter_controls']['methods']['fisher_exact']['settings']==['confidence_level']
    for value in [.49,1.,float('nan'),float('inf')]:
        with pytest.raises(ValidationError):AnalysisConfig(method='fisher_exact',confidence_level=value)
    from fastapi import HTTPException
    guard(config.model_copy(update={'execution_mode':'sample','sample_size':8000}),1_000_000)
    with pytest.raises(HTTPException):guard(config.model_copy(update={'execution_mode':'sample','sample_size':8001}),1_000_000)
    for method in ['chi_square','mcnemar']:
        assert not policy(AnalysisConfig(method=method))['sampling']
        with pytest.raises(HTTPException):guard(AnalysisConfig(method=method,execution_mode='sample'),100)


def test_fisher_preflight_never_launches_solver(monkeypatch):
    frame=pd.DataFrame({'a':['A']*8+['B']*5,'b':['X']*6+['Y']*2+['X']+['Y']*4})
    saved=storage.save('independent',frame)
    def forbidden(*args,**kwargs):raise AssertionError('Preflight must not start SciPy child')
    import subprocess
    monkeypatch.setattr(subprocess,'Popen',forbidden)
    config=AnalysisConfig(method='fisher_exact',features=['a','b'])
    result=check(saved['id'],config)
    assert result['valid'] and result['valid_rows']==13
    assert len(result['row_levels'])==len(result['column_levels'])==2
    assert result['scope']['sample_limit']==8000


def test_large_fisher_counts_bypass_generic_raw_frame_sampling(monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('raw input/sampling forbidden')
    monkeypatch.setattr(sql_analysis,'run_frame',forbidden)
    import app.features.analytics.adaptive as adaptive
    monkeypatch.setattr(adaptive,'prepare_sql',forbidden)
    profile={'rows':120004,'columns':[{'name':'a','numeric':True,'dtype':'INTEGER'},{'name':'b','numeric':True,'dtype':'INTEGER'}]}
    source='SELECT (i%2)::INTEGER a, ((i//2)%2)::INTEGER b FROM range(120004) t(i)'
    result=sql_analysis._run('unused',AnalysisConfig(method='fisher_exact',features=['a','b']),source_override=source,profile_override=profile)
    assert result['used_rows']==120004 and not result['sampled']
    assert result['automatic_selection']['eligible_rows']==120004
    assert sum(len(t['rows']) for t in result['tables'])<=10
    assert result['parameters']['confidence_level']==.95
    assert result['inference']['effect_status']=='unavailable_budget'
    assert result['inference']['p_value']==1.0


def test_fisher_sample_outer_scope_preserves_population_and_selected_cohort():
    saved=storage.save('sampled-independent',pd.DataFrame({'a':[0,0,1,1]*2500,'b':[0,1,0,1]*2500}))
    request=AnalysisConfig(method='fisher_exact',features=['a','b'],execution_mode='sample',sample_size=1000,confidence_level=.9)
    result=sql_analysis.run(saved['id'],request)
    assert result['source_rows']==10000 and result['used_rows']==1000 and result['sampled']
    receipt=result['automatic_selection']
    assert receipt['population_rows']==receipt['eligible_rows']==10000
    assert receipt['selected_rows']==1000 and receipt['unselected_eligible_rows']==9000
    assert receipt['seed']==42
    assert result['execution_scope']['sampled_rows']==1000
    assert result['execution_scope']['requested_sample_rows']==1000
    assert result['parameters']['confidence_level']==.9
    assert result['provenance']['snapshot']
