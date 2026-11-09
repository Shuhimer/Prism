"""Shared-holdout comparison uses invariant geometry on identical held-out rows."""
import math
import numpy as np
import pandas as pd
import pytest
from app.analysis import AnalysisConfig,run
from app.features.analytics.stable_coordinates import StableStandardScaler
from threadpoolctl import threadpool_limits


def fixture():
    x=pd.DataFrame({'x':np.tile(np.arange(8)*2.,15),'z':np.tile([0.,1.,0.,1.,1.,0.,1.,0.],15)})
    x['y']=.3*x.x+.2*x.z
    return x


@pytest.mark.parametrize('transformation',['translate','huge_units','tiny_units'])
def test_same_holdout_comparison_is_invariant_to_representable_predictor_affine_units(transformation):
    frame=fixture();changed=frame.copy()
    if transformation=='translate':changed.x+=1e16
    else:changed.x*=1e200 if transformation=='huge_units' else 1e-200
    cfg=AnalysisConfig(method='regression_compare',features=['x','z'],target='y',observation_unit='independent')
    with threadpool_limits(limits=1):a=run(frame,cfg);b=run(changed,cfg)
    for key in ['train_positions','test_positions','valid_positions']:
        assert a['evaluation'][key]==b['evaluation'][key]
    assert a['evaluation']['population_sha256']!=b['evaluation']['population_sha256']
    for old,new in zip(a['tables'][0]['rows'],b['tables'][0]['rows']):
        assert old['model']==new['model']
        for key in ['RMSE','MAE','R2','train_n','test_n']:assert old[key]==pytest.approx(new[key],abs=1e-12)


def test_both_scalers_fit_only_identical_training_rows_and_raw_mean_metadata_keeps_units(monkeypatch):
    frame=fixture();frame.x+=1e16
    seen=[];original=StableStandardScaler.fit
    def capture(self,X,y=None):
        seen.append(set(X.index));return original(self,X,y)
    monkeypatch.setattr(StableStandardScaler,'fit',capture)
    result=run(frame,AnalysisConfig(method='regression_compare',features=['x','z'],target='y',observation_unit='independent'))
    evaluation=result['evaluation'];train=evaluation['train_positions'];test=evaluation['test_positions']
    assert seen==[set(train),set(train)] and set(train).isdisjoint(test)
    expected=[math.fsum(frame[name].iloc[train])/len(train) for name in ['x','z']]
    assert evaluation['scaler_train_means']['OLS']==expected
    assert evaluation['scaler_train_means']['Ridge']==expected
    assert 'raw-training' in evaluation['scaler_train_means_basis']
