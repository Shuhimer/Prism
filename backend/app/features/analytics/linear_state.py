"""Data-only scenario state for an unscaled fitted linear regression."""
import numpy as np
from .input_support import summarize


def encode_linear(model, training, features, target):
    values=np.asarray(training,dtype=float)
    return {'version':1,'kind':'linear','classification':False,
            'features':list(features),'target':target,'mean':[0.0]*len(features),'scale':[1.0]*len(features),
            'baseline':np.median(values,axis=0).tolist(),'minimum':values.min(axis=0).tolist(),
            'maximum':values.max(axis=0).tolist(),'coef':np.asarray(model.coef_).tolist(),
            'intercept':float(model.intercept_),'input_support':summarize(values)}
