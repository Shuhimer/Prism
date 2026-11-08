from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from app.analysis import AnalysisConfig
from app.features.analytics.bootstrap_policy import budget,options,validate,family_scope
from app.features.analytics.column_batches import run_columns


def request(features=None):
    return AnalysisConfig.model_construct(method='bootstrap_mean_ci',features=features or ['x'],hyperparameters=SimpleNamespace(bootstrap_resamples=9999,bootstrap_method='percentile',seed=7))


def test_family_budget_copy_exception_reset_and_concurrent_isolation():
    spec=request()
    assert budget(spec)['family_size']==1 and budget(spec)['row_budget']==10000
    with pytest.raises(RuntimeError):
        with family_scope(30):
            child=spec.model_copy(update={'features':['only']})
            result=budget(child)
            assert result['family_size']==30 and result['row_budget']==333
            assert result['estimated_family_work_units']<=100000000
            assert result['estimated_block_bytes']<=16*1024*1024
            raise RuntimeError('reset')
    assert budget(spec)['family_size']==1
    barrier=Barrier(2)
    def execute(count):
        with family_scope(count):
            barrier.wait(timeout=5)
            return budget(spec)['family_size'],budget(spec)['row_budget']
    with ThreadPoolExecutor(2) as executor:
        first=executor.submit(execute,30);second=executor.submit(execute,1)
        assert first.result()==(30,333) and second.result()==(1,10000)
    assert budget(spec)['family_size']==1


def test_ci_only_family_preserves_failed_requested_child_and_never_holm():
    spec=request(['a','bad','b'])
    observed=[]
    def execute(child):
        observed.append(budget(child)['family_size'])
        if child.features==['bad']:raise HTTPException(422,'insufficient finite rows')
        return {'method':child.method,'parameters':{},'source_rows':5,'used_rows':5,'dropped_rows':0,'tables':[],
                'metrics':[],'notes':[],'bootstrap_interval':{'estimate':1.,'lower':0.,'upper':2.,'method':'percentile','confidence_level':.95}}
    result=run_columns(spec,execute)
    assert observed==[3,3,3] and budget(request())['family_size']==1
    assert result['interval_family']=={'requested_intervals':3,'successful_intervals':2,'failed_intervals':1,'coverage':'pointwise','simultaneous':False}
    assert result['column_results'][1]['status']=='failed'
    assert 'multiple_testing' not in result
    assert 'p-value' not in result['tables'][0]['columns']
    assert all('multiple_testing' not in entry.get('result',{}) for entry in result['column_results'])


def test_iid_settings_and_declared_design_gate():
    spec=request();validate(spec,['x'])
    assert options(spec)=={'resamples':9999,'method':'percentile','confidence_level':.95,'seed':7}
    for change in [{'observation_unit':'time'},{'observation_unit':'grouped'},{'persist_model':True},{'execution_mode':'latest'}]:
        with pytest.raises(HTTPException):validate(spec.model_copy(update=change),['x'])
