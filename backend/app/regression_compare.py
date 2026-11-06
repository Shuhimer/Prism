"""One complete-case population and one shared holdout for three regressors."""
import hashlib
import numpy as np
from fastapi import HTTPException
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from pandas.util import hash_pandas_object


def run(frame, request, features, result):
    if request.observation_unit != 'independent':
        raise HTTPException(422, 'Fair holdout comparison requires declared independent observations. Time/group splits are not supported by this comparison.')
    if request.persist_model: raise HTTPException(422, 'Comparison does not publish or retrain a model.')
    if request.target not in frame.select_dtypes(include='number') or request.target in features:
        raise HTTPException(422, 'Select a numeric target distinct from the features.')
    values = frame[features+[request.target]].replace([np.inf,-np.inf],np.nan)
    valid = np.flatnonzero(values.notna().all(axis=1).to_numpy())
    if len(valid) < max(12, len(features)+4): raise HTTPException(422, 'Insufficient complete rows for shared train/test evaluation.')
    train, test = train_test_split(valid, test_size=request.hyperparameters.test_size, random_state=request.hyperparameters.seed)
    x,y = values[features],values[request.target]
    rows=[];scalers={}
    for name, model in [('OLS',make_pipeline(StandardScaler(),LinearRegression())),
                        ('Ridge',make_pipeline(StandardScaler(),Ridge(alpha=request.alpha))),
                        ('Training mean',DummyRegressor(strategy='mean'))]:
        model.fit(x.iloc[train],y.iloc[train]);pred=model.predict(x.iloc[test])
        rows.append({'model':name,'RMSE':float(np.sqrt(mean_squared_error(y.iloc[test],pred))),
                     'MAE':float(mean_absolute_error(y.iloc[test],pred)),
                     'R2':float(r2_score(y.iloc[test],pred)) if y.iloc[test].nunique()>1 else None,
                     'train_n':len(train),'test_n':len(test)})
        if hasattr(model,'named_steps'):scalers[name]=model.named_steps['standardscaler'].mean_.tolist()
    result['applied_parameters']={'estimator':'Shared holdout OLS / Ridge','parameters':{'ridge_alpha':request.alpha}}
    fingerprint=hashlib.sha256(hash_pandas_object(values,index=True).values.tobytes()).hexdigest()
    result.update(used_rows=len(valid),dropped_rows=len(frame)-len(valid),
        tables=[{'title':'Shared holdout comparison','columns':list(rows[0]),'rows':rows}],metrics=[],
        evaluation={'schema_version':1,'population_sha256':fingerprint,'train_positions':train.tolist(),
                    'test_positions':test.tolist(),'valid_positions':valid.tolist(),'scaler_train_means':scalers,
                    'split':'independent_random_holdout','seed':request.hyperparameters.seed,'test_fraction':request.hyperparameters.test_size},
        notes=['OLS, Ridge and the training-mean baseline use identical complete rows and holdout membership. Scaling is fitted on training rows only.',
               'Independent observations are user-declared. A single holdout does not establish a winner, causality or uncertainty in future performance. R2 is undefined for a constant test target.',
               'Existing upstream preprocessing may already contain leakage. Use only transformations that did not learn from held-out outcomes.'])
    from .features.analytics.evaluation import record
    record(result, request, kind='holdout', split='independent_random_holdout',
           train_rows=len(train), test_rows=len(test), seed=request.hyperparameters.seed,
           requested_test_fraction=request.hyperparameters.test_size)
    return result
