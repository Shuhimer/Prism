"""Count GLM references, domain failures, and portable mean-count scenarios."""
import json
import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from fastapi import HTTPException
from sklearn.model_selection import train_test_split
from app import engine as e
from app.analysis import AnalysisConfig
from app.features.analytics.additional.handler import run_frame, run_sql, preflight
from app.features.analytics.additional.sampling import profile_frame
from app.features.analytics.additional.contracts import check_frame, parameters
from app.features.analytics.simulation import predict, simulate, ScenarioRequest


def cohort(n=160, mean=1., seed=214):
    rng=np.random.default_rng(seed)
    x=rng.normal(size=n);z=rng.normal(size=n)
    return pd.DataFrame({'x':x,'z':z,'count':rng.poisson(np.exp(mean+.35*x-.2*z))})


def request(**updates):
    return AnalysisConfig(method='poisson_regression',features=['x','z'],target='count',execution_mode='exact',observation_unit='independent',**updates)


def test_reference_coefficients_intervals_metrics_and_original_count_units():
    frame=cohort();req=request(confidence_level=.9);result=run_frame(frame,req)
    train,test=train_test_split(np.arange(len(frame)),test_size=.2,random_state=42)
    reference=sm.GLM(frame['count'].iloc[train],sm.add_constant(frame[['x','z']].iloc[train]),family=sm.families.Poisson()).fit(maxiter=100,tol=1e-8)
    table=result['tables'][0];rows=table['rows']
    assert [r['term'] for r in rows]==['Intercept','x','z']
    np.testing.assert_allclose([r['coefficient'] for r in rows],reference.params,rtol=1e-8,atol=1e-9)
    np.testing.assert_allclose([[r['ci_lower'],r['ci_upper']] for r in rows],reference.conf_int(alpha=.1),rtol=1e-8,atol=1e-9)
    np.testing.assert_allclose([r['mean_ratio'] for r in rows],np.exp(reference.params),rtol=1e-8)
    observed=[row['x'] for row in result['plot']['data']]
    np.testing.assert_array_equal(observed,frame['count'].iloc[test])
    assert all(v>=0 and int(v)==v for v in observed)
    from sklearn.metrics import mean_poisson_deviance
    expected=reference.predict(sm.add_constant(frame[['x','z']].iloc[test]))
    assert result['metrics'][0]['value']==pytest.approx(mean_poisson_deviance(frame['count'].iloc[test],expected))
    assert result['metrics'][-1]['value']==pytest.approx(reference.pearson_chi2/reference.df_resid)
    assert result['evaluation']['train_rows']==len(train)
    json.dumps(result,allow_nan=False)
    from app.features.analytics.approved_evidence import existing_tables
    public,receipt=existing_tables(result)
    assert public[0]['rows']==rows
    assert receipt['returned_tables']==1


@pytest.mark.parametrize('bad',[-1,.25,float('inf'),float('nan')])
def test_count_target_domain_rejected_by_frame_contract(bad):
    frame=cohort();frame['count']=frame['count'].astype(float);frame.loc[0,'count']=bad;req=request()
    with pytest.raises(HTTPException,match='nonnegative integer'):
        check_frame(frame,req,parameters(req))


def test_constant_positive_counts_valid_and_zero_boundary_rejected():
    frame=cohort();frame['count']=4
    result=run_frame(frame,request())
    assert result['metrics'][0]['value']==pytest.approx(0,abs=1e-12)
    assert predict(result['simulation'],[.2,-.4])['prediction']==pytest.approx(4)
    frame['count']=0
    with pytest.raises(HTTPException,match='all-zero'):
        run_frame(frame,request())


@pytest.mark.parametrize('kind',['constant','redundant'])
def test_training_rank_rejected(kind):
    frame=cohort();frame['z']=1. if kind=='constant' else 2*frame['x']
    with pytest.raises(HTTPException,match='rank deficient'):
        run_frame(frame,request())


@pytest.mark.parametrize('combination',[False,True])
def test_zero_count_separation_rejected_before_fitting(combination):
    frame=cohort();frame['count']=(frame['count']>2).astype(int)
    frame['x']=frame['count']+(frame['z'] if combination else 0)
    req=request()
    with pytest.raises(HTTPException,match='separation'):
        check_frame(frame,req,parameters(req))
    with e.session() as connection:
        profile=profile_frame(frame,connection)
        checked=preflight(connection,'SELECT * FROM additional_analysis_input',req,profile)
        assert not checked['valid'] and 'separation' in checked['errors'][0]


def test_recommendation_avoids_count_alias_and_executes(tmp_path,monkeypatch):
    from app import storage,sql_analysis
    from app.features.analytics.feature_candidates import recommend
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'count_alias.sqlite')
    frame=cohort();frame['count']=(frame['count']>2).astype(int)
    frame['count_alias']=frame['count']
    identifier=storage.save('count alias',frame)['id']
    req=request()
    recommended=recommend(identifier,req)
    assert recommended['selected'] and 'count_alias' not in recommended['selected']
    assert 'count_alias' in recommended['joint_screening']['skipped_columns']
    result=sql_analysis.run(identifier,req.model_copy(update={'features':recommended['selected']}))
    assert result['method']=='poisson_regression'


def test_positive_row_rank_loss_alone_does_not_imply_separation():
    frame=cohort();frame['x']=np.resize([0.,-1.,1.],len(frame))
    frame['count']=(frame['x']==0).astype(int)
    result=run_frame(frame,request())
    assert all(np.isfinite(metric['value']) for metric in result['metrics'])


def test_nonconvergence_rejected():
    with pytest.raises(HTTPException,match='did not converge'):
        run_frame(cohort(),request(algorithm_parameters={'max_iter':1,'tolerance':1e-12}))


@pytest.mark.parametrize('mean',[-2.,14.])
def test_sparse_and_large_counts_have_finite_means(mean):
    result=run_frame(cohort(n=500,mean=mean),request())
    assert all(np.isfinite(m['value']) for m in result['metrics'])
    assert predict(result['simulation'],[.4,-.6])['prediction']>0


def test_multi_predictor_scenario_matches_glm_and_surface():
    frame=cohort();result=run_frame(frame,request());state=result['simulation']
    assert state['kind']=='preconditioned_v2' and state['model_kind']=='poisson'
    train,_=train_test_split(np.arange(len(frame)),test_size=.2,random_state=42)
    fit=sm.GLM(frame['count'].iloc[train],sm.add_constant(frame[['x','z']].iloc[train]),family=sm.families.Poisson()).fit()
    expected=float(fit.predict([[1.,.7,-.6]])[0])
    assert predict(state,[.7,-.6])['prediction']==pytest.approx(expected)
    simulation=simulate(state,ScenarioRequest(values={'x':.7,'z':-.6},surface={'x':'x','y':'z','x_lower':-1,'x_upper':1,'y_lower':-1,'y_upper':1,'points':3}))
    assert simulation['scenario']['prediction']==pytest.approx(expected)
    assert simulation['surface']
    # A log-link must never silently return a clipped or linear-scale count.
    with pytest.raises(HTTPException,match='positive finite numerical range'):
        predict(state,[1e6,-1e6])


def test_sql_entry_preflight_and_observation_policy():
    frame=cohort();req=request()
    with e.session() as connection:
        profile=profile_frame(frame,connection)
        check=preflight(connection,'SELECT * FROM additional_analysis_input',req,profile)
        assert check['valid']
        result=run_sql(connection,'SELECT * FROM additional_analysis_input',req,profile)
        assert result['method']=='poisson_regression'
        assert result['simulation']['target']=='count'
        invalid=preflight(connection,'SELECT * FROM additional_analysis_input',req.model_copy(update={'observation_unit':'time'}),profile)
        assert not invalid['valid']


def test_all_zero_training_rejected_even_with_positive_holdout():
    frame=cohort();_,test=train_test_split(np.arange(len(frame)),test_size=.2,random_state=42)
    frame['count']=0;frame.loc[test,'count']=3
    with pytest.raises(HTTPException,match='all-zero'):
        run_frame(frame,request())


def test_holdout_changes_do_not_fit_scaling_or_coefficients():
    frame=cohort();first=run_frame(frame,request())
    _,test=train_test_split(np.arange(len(frame)),test_size=.2,random_state=42)
    frame.loc[test,'x']+=1
    frame.loc[test,'count']+=7
    second=run_frame(frame,request())
    assert first['tables']==second['tables']
    assert first['simulation']==second['simulation']
    assert first['metrics']!=second['metrics']


def test_positive_varying_counts_with_exact_fitted_means_are_valid():
    frame=cohort();frame['count']=np.resize([1,2,3,4],len(frame))
    frame['x']=np.log(frame['count'])
    result=run_frame(frame,request())
    assert result['metrics'][0]['value']==pytest.approx(0,abs=1e-12)
    assert result['tables'][0]['rows'][1]['coefficient']==pytest.approx(1)


@pytest.mark.parametrize('literal,expected_error',[
    ('9007199254740992.5::DECIMAL(20,1)','nonnegative integer'),
    ('9007199254740993::HUGEINT','precision would be lost'),
    ('9007199254740993::DECIMAL(20,0)','precision would be lost'),
])
def test_sql_native_count_identity_rejected_before_double_conversion(literal,expected_error):
    req=request()
    source=f'SELECT i::DOUBLE AS x, sin(i)::DOUBLE AS z, CASE WHEN i=0 THEN {literal} ELSE 3 END AS count FROM range(40)t(i)'
    with e.session() as connection:
        profile={'rows':40,'columns':[{'name':'x','dtype':'DOUBLE','numeric':True},{'name':'z','dtype':'DOUBLE','numeric':True},{'name':'count','dtype':'DECIMAL(20,1)' if 'DECIMAL' in literal else 'HUGEINT','numeric':True}]}
        check=preflight(connection,source,req,profile)
        assert not check['valid'] and expected_error in check['errors'][0]
        with pytest.raises(HTTPException,match=expected_error):
            run_sql(connection,source,req,profile)


def test_count_contract_accepts_exact_large_integers_and_rejects_lossy_native_values():
    from decimal import Decimal
    frame=cohort();req=request();p=parameters(req)
    frame['count']=pd.Series([Decimal('9007199254740994')]*len(frame),dtype=object)
    check_frame(frame,req,p)
    frame.loc[0,'count']=Decimal('9007199254740992.5')
    with pytest.raises(HTTPException,match='nonnegative integer'):
        check_frame(frame,req,p)
    frame.loc[0,'count']=9007199254740993
    with pytest.raises(HTTPException,match='precision would be lost'):
        check_frame(frame,req,p)
