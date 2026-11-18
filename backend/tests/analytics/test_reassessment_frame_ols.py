import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from app.analysis import AnalysisConfig
from app.features.analytics.streamed_ols import run_frame


def test_frame_random_holdout_matches_original_membership_and_score():
    rng=np.random.default_rng(14)
    frame=pd.DataFrame(rng.normal(size=(70,2)),columns=['x','z'])
    frame['y']=3*frame.x-2*frame.z+rng.normal(size=70)
    frame['unrelated']=[{'nested':[1,2]}]*70
    frame.loc[3,'x']=np.nan
    request=AnalysisConfig(method='regression',features=['x','z'],target='y',hyperparameters={'seed':19,'test_size':.3})
    complete=frame[['x','z','y']].dropna()
    tx,vx,ty,vy=train_test_split(complete[['x','z']],complete.y,test_size=.3,random_state=19)
    model=LinearRegression().fit(tx,ty);prediction=model.predict(vx)
    result=run_frame(frame,request)
    assert result['evaluation']['split']=='random_holdout'
    assert 'random train_test_split membership unchanged' in result['notes'][0]
    assert 'hash holdout' not in result['notes'][0]
    assert result['evaluation']['train_rows']==len(tx)
    assert result['evaluation']['test_rows']==len(vx)
    assert result['used_rows']==69 and result['dropped_rows']==1
    assert result['metrics'][1]['value']==pytest.approx(np.sqrt(np.mean((vy-prediction)**2)),rel=1e-12)
    assert sorted(p['x'] for p in result['plot']['data'])==sorted(vy)
    assert result['plot']['x_label']=='Actual: y'
    assert result['plot']['y_label']=='Prediction: y'
    assert all(d['receipt']['valid_rows']==len(vy) for d in result['diagnostics'].values())


def test_small_frame_resubstitution_and_rank_deficient_training_allowed():
    small=pd.DataFrame({'x':np.arange(5.),'y':np.arange(5.)*2})
    result=run_frame(small,AnalysisConfig(method='regression',features=['x'],target='y'))
    assert result['evaluation']['split']=='resubstitution'
    assert result['evaluation']['train_rows']==5
    assert result['simulation']['baseline']==[2.]
    frame=pd.DataFrame({f'x{i}':np.arange(32.)*(i+1) for i in range(20)})
    frame['y']=np.arange(32.)*3
    result=run_frame(frame,AnalysisConfig(method='regression',features=list(frame.columns[:-1]),target='y',hyperparameters={'test_size':.4}))
    assert result['evaluation']['train_rows']==19
    assert result['ols']['rank']<20
    assert result['metrics'][1]['value']<1e-10


def test_extreme_frame_reuses_finite_normalized_predictions():
    unit=np.spacing(1e308)
    a=np.repeat(np.arange(-2,3,dtype=float),5);b=np.tile(np.arange(-2,3,dtype=float),5)
    frame=pd.DataFrame({'x':1e308+unit*a,'z':1e308+unit*b})
    frame['y']=2*(frame.x-frame.z)
    result=run_frame(frame,AnalysisConfig(method='regression',features=['x','z'],target='y'))
    assert all(np.isfinite(p['y']) for p in result['plot']['data'])
    assert result['metrics'][1]['value']/unit<1e-10


def test_frame_boolean_target_is_not_a_numeric_regression_role():
    from fastapi import HTTPException
    frame=pd.DataFrame({'x':np.arange(6.),'y':[True,False]*3})
    with pytest.raises(HTTPException) as error:
        run_frame(frame,AnalysisConfig(method='regression',features=['x'],target='y'))
    assert error.value.status_code==422


def test_full_varying_target_with_constant_training_partition_preserves_legacy_fit():
    positions=np.arange(20)
    training,testing=train_test_split(positions,test_size=.25,random_state=42)
    frame=pd.DataFrame({'x':positions.astype(float),'y':np.zeros(20)})
    frame.loc[testing[0],'y']=1.
    result=run_frame(frame,AnalysisConfig(method='regression',features=['x'],target='y'))
    expected=LinearRegression().fit(frame.iloc[training][['x']],frame.iloc[training].y)
    prediction=expected.predict(frame.iloc[testing][['x']])
    assert result['evaluation']['train_rows']==15
    assert result['metrics'][1]['value']==pytest.approx(np.sqrt(np.mean((frame.iloc[testing].y-prediction)**2)))
    assert all(point['y']==0 for point in result['plot']['data'])
    assert all(component['receipt']['valid_rows']==5 for component in result['diagnostics'].values())


def test_streamed_constant_training_target_retains_baseline_strict_policy():
    from app import engine as e
    from app.features.analytics.streamed_ols import run
    from fastapi import HTTPException
    source='SELECT i::DOUBLE AS x,CASE WHEN i=2 THEN 1.0 ELSE 0.0 END::DOUBLE AS y FROM range(20)t(i)'
    profile={'rows':20,'columns':[{'name':name,'dtype':'DOUBLE','numeric':True} for name in ['x','y']]}
    with e.session() as connection:
        # Baseline832fdb1 summary guard rejects this TRAIN variance=0 after its
        # native hash holdout. Preserve that existing source-path policy.
        counts=connection.execute(f'SELECT count(*) FILTER(WHERE hash(42,x,y)%1000000>=250000),count(*) FILTER(WHERE hash(42,x,y)%1000000<250000),var_pop(y) FILTER(WHERE hash(42,x,y)%1000000>=250000) FROM ({source})').fetchone()
        assert counts==(13,7,0.)
        with pytest.raises(HTTPException) as error:
            run(connection,source,profile,AnalysisConfig(method='regression',features=['x'],target='y'))
        assert error.value.status_code==422


def test_frame_median_baseline_uses_complete_training_rows_without_overflow():
    frame=pd.DataFrame({'x':[1e308,1e308,1e308,1e308,1.1e308,1.2e308],'y':[0.,1.,2.,3.,4.,5.]})
    result=run_frame(frame,AnalysisConfig(method='regression',features=['x'],target='y'))
    assert result['simulation']['baseline']==[1e308]
    assert result['simulation']['minimum']==[1e308]
    assert result['simulation']['maximum']==[1.2e308]
