import copy

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from sklearn.model_selection import train_test_split

from app import engine, execution, models, sql_analysis, storage
from app.analysis import AnalysisConfig
from app.features.analytics.preflight import check
from app.features.analytics.simulation import ScenarioRequest, simulate
from app.features.analytics.streamed_ols import run_frame, training_design
from app.query_models import TableQuery


def interaction_data():
    frame=pd.DataFrame(np.random.default_rng(219).normal(size=(160,3)),columns=['x','z','noise'])
    frame['x']+=4
    frame['z']-=2
    frame['y']=18+2*frame.x-4*frame.z+5*frame.x*frame.z
    return frame


@pytest.mark.parametrize('method',['forward','backward','stepwise'])
def test_hierarchical_selection_recovers_original_unit_coefficients_and_scenario(method):
    request=AnalysisConfig(method='regression',features=['x','z','noise'],target='y',
                           hyperparameters={'regression_selection':method,'regression_interactions':True})
    result=run_frame(interaction_data(),request)
    selection=result['ols']['term_selection']
    assert selection['criterion']=='BIC'
    assert selection['selected_terms']==['x','z','x × z']
    assert selection['candidate_models']>0
    assert all(step['delta_bic']<0 for step in selection['path'])
    assert result['tables'][1]['title']=='Stepwise selection path'
    assert result['evaluation']['split']=='random_holdout'
    assert result['metrics'][1]['value']<1e-10
    coefficients={row['feature']:row['coefficient'] for row in result['tables'][0]['rows']}
    assert coefficients==pytest.approx({'절편':18,'x':2,'z':-4,'x × z':5})
    values={'x':3,'z':-1,'noise':1}
    outcome=simulate(result['simulation'],ScenarioRequest(values=values,vary='noise',lower=-1,upper=1))
    assert outcome['scenario']['prediction']==pytest.approx(13)
    assert all(row['prediction']==pytest.approx(13) for row in outcome['curve'])


def test_selection_ignores_holdout_outcomes():
    frame=interaction_data()
    train,test=train_test_split(np.arange(len(frame)),random_state=42,test_size=.25)
    frame.loc[train,'y']=2+5*frame.loc[train,'x']
    frame.loc[test,'y']=1e4*frame.loc[test,'noise']
    request=AnalysisConfig(method='regression',features=['x','z','noise'],target='y',
                           hyperparameters={'regression_selection':'stepwise'})
    result=run_frame(frame,request)
    assert result['ols']['term_selection']['selected_terms']==['x']
    assert result['metrics'][1]['value']>100


def test_holdout_target_scale_can_be_much_larger_than_training_scale():
    frame=interaction_data()
    train,test=train_test_split(np.arange(len(frame)),random_state=42,test_size=.25)
    frame.loc[train,'y']=frame.loc[train,'x']*1e-200
    frame.loc[test,'y']=frame.loc[test,'z']*1e200
    request=AnalysisConfig(method='regression',features=['x','z'],target='y',
                           hyperparameters={'regression_selection':'forward'})
    result=run_frame(frame,request)
    assert result['ols']['term_selection']['selected_terms']==['x']
    assert result['metrics'][1]['value']==pytest.approx(np.sqrt(np.mean((frame.loc[test,'z'])**2))*1e200)


def test_interaction_block_can_enter_with_both_parents():
    grid=np.array([(x,z) for x in range(-5,6) for z in range(-5,6)],dtype=float)
    frame=pd.DataFrame(grid,columns=['x','z'])
    frame['y']=frame.x*frame.z
    request=AnalysisConfig(method='regression',features=['x','z'],target='y',
                           hyperparameters={'regression_selection':'forward','regression_interactions':True})
    result=run_frame(frame,request)
    selection=result['ols']['term_selection']
    assert selection['selected_terms']==['x','z','x × z']
    assert selection['path'][0]['added']==['x','z','x × z']


@pytest.mark.parametrize('mode',['exact','sample'])
@pytest.mark.parametrize('center',[False,True])
def test_interactions_round_trip_in_signed_model_and_inference_dataset(tmp_path,monkeypatch,mode,center):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'regression-terms.sqlite')
    monkeypatch.delenv('PRISM_MODEL_SIGNING_KEY',raising=False)
    frame=interaction_data()
    identifier=storage.save('Regression terms',frame)['id']
    request=AnalysisConfig(method='regression',features=['x','z','noise'],target='y',
                           execution_mode=mode,sample_size=100,persist_model=True,
                           hyperparameters={'regression_interactions':True,'regression_center_interactions':center})
    checked=check(identifier,request)
    assert checked['valid']
    result=sql_analysis.run(identifier,request)
    assert checked['ols_design']['complete_training_rows']==result['ols']['training_rows']
    assert result['ols']['term_selection']['selected_terms']==['x','z','noise','x × z','x × noise','z × noise']
    artifact=models.get(result['model_id'])['artifact']
    coordinates=artifact['parameters']['normalized_ols']
    assert coordinates['pairs']==[[0,1],[0,2],[1,2]]
    assert ('centers' in coordinates)==center
    assert artifact['training']['used_rows']==(100 if mode=='sample' else len(frame))
    prediction_dataset=models.predict(result['model_id'],identifier)['id']
    for dataset in (result['output_dataset_id'],prediction_dataset):
        rows=execution.query(dataset,TableQuery(limit=200))['rows']
        assert len(rows)==len(frame)
        assert [row['analysis_prediction'] for row in rows]==pytest.approx([row['y'] for row in rows],abs=1e-10)
    if center:
        forged=copy.deepcopy(artifact)
        forged['parameters']['normalized_ols']['centers']=[0.,2.,0.]
        with pytest.raises(HTTPException,match='Invalid portable normalized OLS coordinates'):
            models.checked_artifact(forged)
    forged=copy.deepcopy(artifact)
    forged['parameters']['normalized_ols']['pairs']=[[0,0],[0,2],[1,2]]
    with pytest.raises(HTTPException,match='Invalid portable normalized OLS coordinates'):
        models.checked_artifact(forged)


def test_centered_selection_uses_training_means_for_coefficients_and_scenarios():
    frame=interaction_data()
    train,test=train_test_split(np.arange(len(frame)),random_state=42,test_size=.25)
    frame.loc[test,'x']+=1000
    frame.loc[test,'y']=18+2*frame.loc[test,'x']-4*frame.loc[test,'z']+5*frame.loc[test,'x']*frame.loc[test,'z']
    request=AnalysisConfig(method='regression',features=['x','z','noise'],target='y',hyperparameters={
        'regression_selection':'stepwise','regression_interactions':True,'regression_center_interactions':True,
    })
    result=run_frame(frame,request)
    centering=result['ols']['interaction_centering']
    training_means=frame.loc[train,request.features].mean()
    assert centering['method']=='training_mean'
    assert centering['means']==pytest.approx(training_means.to_dict())
    x,z=training_means[['x','z']]
    coefficients={row['feature']:row['coefficient'] for row in result['tables'][0]['rows']}
    assert coefficients==pytest.approx({'절편':18+2*x-4*z+5*x*z,'x':2+5*z,'z':-4+5*x,'x × z':5})
    assert result['metrics'][1]['value']<1e-9
    outcome=simulate(result['simulation'],ScenarioRequest(values={'x':3,'z':-1,'noise':1},vary='x',lower=1,upper=5))
    assert outcome['scenario']['prediction']==pytest.approx(13)
    assert all(row['prediction']==pytest.approx(22-3*row['input']) for row in outcome['curve'])


def test_regression_preflight_reports_training_design_dependencies(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'regression-rank.sqlite')
    frame=interaction_data()
    frame['duplicate']=frame.x
    frame['near_duplicate']=frame.x+0.001*frame.noise
    frame.loc[5,'y']=np.nan
    identifier=storage.save('Regression collinearity',frame)['id']
    request=AnalysisConfig(method='regression',features=['x','duplicate'],target='y',execution_mode='exact',
        hyperparameters={'regression_interactions':True,'regression_center_interactions':True})
    result=check(identifier,request)
    design=result['ols_design']
    assert result['valid'] and result['valid_rows']==len(frame)-1
    assert design['complete_training_rows']==result['ols_partition']['train_rows']
    assert design['rank']==2 and design['candidate_terms']==3 and design['condition_number'] is None
    assert design['interaction_centering']=='training_mean'
    assert any('rank deficient' in warning for warning in result['warnings'])
    result=check(identifier,request.model_copy(update={'features':['x','near_duplicate']}))
    assert result['valid'] and result['ols_design']['rank']==3
    assert result['ols_design']['condition_number']>30
    assert any('strong collinearity' in warning for warning in result['warnings'])


def test_interaction_preflight_validates_predictor_and_training_count(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'regression-preflight.sqlite')
    features=[f'x{i}' for i in range(9)]
    frame=pd.DataFrame(np.random.default_rng(12).normal(size=(20,9)),columns=features)
    frame['y']=frame.x0+frame.x1
    identifier=storage.save('Insufficient interaction training rows',frame)['id']
    request=AnalysisConfig(method='regression',features=features[:5],target='y',execution_mode='sample',sample_size=20,
                           hyperparameters={'regression_interactions':True,'test_size':.4})
    result=check(identifier,request)
    assert not result['valid']
    assert any('at least 17 complete training rows; 12 are available' in error for error in result['errors'])
    for count in (1,9):
        result=check(identifier,request.model_copy(update={'features':features[:count]}))
        assert not result['valid']
        assert any('2–8 numeric predictors' in error for error in result['errors'])


def test_configured_frame_preflight_and_runtime_reject_constant_training_outcome():
    frame=pd.DataFrame({'x':np.arange(20,dtype=float),'y':np.zeros(20)})
    _,holdout=train_test_split(np.arange(len(frame)),random_state=42,test_size=.25)
    frame.loc[holdout[0],'y']=1.
    request=AnalysisConfig(method='regression',features=['x'],target='y',
                           hyperparameters={'regression_selection':'forward'})
    with engine.session() as connection:
        connection.register('constant_train',frame)
        design=training_design(connection,'SELECT * FROM constant_train',['x'],'y',frame_rows=20,
                               hyperparameters=request.hyperparameters)
        assert design['predictors_vary'] and not design['target_varies']
    with pytest.raises(HTTPException,match='varying finite training target'):
        run_frame(frame,request)
