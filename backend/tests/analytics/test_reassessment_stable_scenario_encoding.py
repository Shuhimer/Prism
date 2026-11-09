"""Private scenario encoding reproduces each fitted stable pipeline."""
import numpy as np
import pytest
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.cross_decomposition import PLSRegression

from app.features.analytics.stable_coordinates import StableStandardScaler
from app.features.analytics.simulation import encode, predict
from fastapi import HTTPException
from ..support.legacy_scenario_reader_832fdb1 import predict as old_predict


@pytest.mark.parametrize('estimator,classification',[
    (Ridge(),False),(LogisticRegression(),True),(SVR(),False),(PLSRegression(n_components=2,scale=False),False),
    (RandomForestClassifier(n_estimators=5,max_depth=3,random_state=1),True),
    (HistGradientBoostingClassifier(max_iter=10),True),(HistGradientBoostingRegressor(max_iter=10),False)])
def test_stable_pipeline_scenario_matches_same_fitted_predictor(estimator,classification):
    native=np.column_stack([2*np.arange(120),2*(np.arange(120)%13)]).astype(float)
    x=native+1e16
    y=np.where(native[:,0]>120,'yes','no') if classification else native[:,0]*.05-native[:,1]*.2
    pipeline=make_pipeline(StableStandardScaler(),estimator).fit(x,y)
    state=encode(pipeline,x,['x','z'],'outcome',classification)
    assert state['version']==2 and state['kind']=='preconditioned_v2'
    assert state['preconditioning']==pipeline.steps[0][1].preconditioning_
    assert np.isfinite(state['baseline']).all()
    with pytest.raises(HTTPException) as rejected:old_predict(state,x[3])
    assert rejected.value.status_code==422
    for index in (3,77,119):
        output=predict(state,x[index])
        if classification:
            assert output['prediction']==pipeline.predict(x[[index]])[0]
            assert list(output['probabilities'].values())==pytest.approx(pipeline.predict_proba(x[[index]])[0])
        else:assert output['prediction']==pytest.approx(np.ravel(pipeline.predict(x[[index]]))[0],rel=1e-7,abs=1e-8)
