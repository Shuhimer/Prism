"""Binding family-budget and CI-only dispatch checks; scientific arithmetic is separate."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check
from app.features.analytics.bootstrap_policy import budget

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'bootstrap.sqlite')


def spec(**changes):
    values={'method':'bootstrap_mean_ci','features':['x'],'hyperparameters':{'bootstrap_resamples':199},'observation_unit':'independent'}
    values.update(changes)
    return AnalysisConfig(**values)


def test_thirty_column_preflight_and_dispatch_keep_parent_budget_including_failed_child(monkeypatch):
    from app.features.analytics import bootstrap_mean as module
    names=[f'x{i}' for i in range(30)]
    frame=pd.DataFrame({name:np.sin(np.arange(400)*.1)+i for i,name in enumerate(names)})
    frame[names[-1]]=np.nan;frame.loc[0,names[-1]]=1.
    saved=storage.save('family',frame)
    request=spec(features=names,hyperparameters={'bootstrap_resamples':9999})
    original_rng=module.np.random.default_rng
    monkeypatch.setattr(module.np.random,'default_rng',lambda *a,**k:pytest.fail('preflight must not draw replacement samples'))
    before=check(saved['id'],request)
    assert before['valid'] and len(before['column_checks'])==30
    assert all(child['resource_budget']['family_size']==30 and child['resource_budget']['row_budget']==333 for child in before['column_checks'])
    assert all(child['valid_rows']==333 for child in before['column_checks'][:-1])
    assert not before['column_checks'][-1]['valid']
    monkeypatch.setattr(module.np.random,'default_rng',original_rng)
    observed=[]
    def validate_boundary_only(selected,child,features,result):
        summary=module.validate_cohort(selected,child,features)
        observed.append((summary['resource_budget']['family_size'],len(selected)))
        # Isolate the resource adapter from expensive MC arithmetic, which has
        # independent science tests and actual full-budget cost probes.
        receipt={**summary,'estimate':0.,'estimate_status':'finite','estimate_text':'0','lower':0.,'lower_status':'finite','lower_text':'0',
                 'upper':0.,'upper_status':'finite','upper_text':'0','method':'percentile','confidence_level':.95,'resamples':9999,'resampling_seed':42,'cohort_sampling_seed':42}
        result.update(bootstrap_interval=receipt,metrics=[],tables=[],plot=None)
        return result
    monkeypatch.setattr(module,'run',validate_boundary_only)
    result=sql_analysis.run(saved['id'],request)
    assert observed==[(30,333)]*29
    assert result['interval_family']=={'requested_intervals':30,'successful_intervals':29,'failed_intervals':1,'coverage':'pointwise','simultaneous':False}
    assert result['column_results'][-1]['status']=='failed'
    assert 'multiple_testing' not in result and not any('p-value' in column for column in result['tables'][0]['columns'])
    assert all(entry['result']['interval_family']['requested_intervals']==30 for entry in result['column_results'][:-1])
    assert budget(spec())['family_size']==1 and budget(spec())['row_budget']==10000
    strict=check(saved['id'],request.model_copy(update={'execution_mode':'exact'}))
    assert not strict['valid'] and all(not child['valid'] for child in strict['column_checks'])


def test_actual_ci_batches_preserve_source_exclusions_methods_and_no_holm():
    frame=pd.DataFrame({'x':[np.nan,1.,2.,3.,4.,5.],'constant':[7.]*6,'short':[1.,np.nan,np.nan,np.nan,np.nan,np.nan]})
    saved=storage.save('real-bootstrap',frame)
    request=spec(features=['x','constant','short'],group='unused',target='unused',order_column='unused',hyperparameters={'bootstrap_resamples':199,'bootstrap_method':'basic','seed':9})
    for result in [sql_analysis.run(saved['id'],request),run(frame,request)]:
        assert result['interval_family']['requested_intervals']==3
        assert result['interval_family']['successful_intervals']==2 and result['interval_family']['failed_intervals']==1
        assert 'multiple_testing' not in result
        for entry in result['column_results'][:2]:
            child=entry['result'];receipt=child['bootstrap_interval']
            assert receipt['source_rows']==6 and receipt['resampling_seed']==9 and receipt['cohort_sampling_seed']==42
            assert receipt['resource_budget']['family_size']==3 and receipt['method']=='basic'
            assert receipt['constant']==(entry['column']=='constant')
            row=next(table['rows'][0] for table in child['tables'] if table['title']=='Bootstrap mean interval')
            assert row['source_rows']==6 and row['excluded_invalid_rows']==receipt['excluded_invalid_rows']
            assert all('p-value' not in metric['label'] for metric in child['metrics'])
        assert result['column_results'][0]['result']['bootstrap_interval']['excluded_invalid_rows']==1
        assert all('Distribution plots' not in note and 'Holm-adjusted' not in note for note in result['notes'])


def test_design_and_workflow_reject_before_saved_result(monkeypatch):
    from app.features.analytics import scenarios
    saved=storage.save('design',pd.DataFrame({'x':[1.,2.,3.]}))
    monkeypatch.setattr(scenarios,'saved_result',lambda *a,**k:pytest.fail('reject before saved scenario cache'))
    for changes in [{'observation_unit':'time'},{'observation_unit':'grouped'},{'persist_model':True},{'tuning':{'enabled':True}},{'scenario_run_id':'old','scenario':{'values':{'x':1.}}}]:
        with pytest.raises(HTTPException):sql_analysis.run(saved['id'],spec(**changes))
