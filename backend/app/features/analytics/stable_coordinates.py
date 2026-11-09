"""Stable, portable affine preconditioning before numerical model moments."""
from decimal import Decimal,localcontext
import numpy as np
from fastapi import HTTPException
from sklearn.preprocessing import StandardScaler
from sklearn.base import BaseEstimator,TransformerMixin
from sklearn.utils.validation import check_is_fitted
from threadpoolctl import threadpool_limits


def _matrix(values):
    try:x=np.asarray(values,dtype=np.float64)
    except (TypeError,ValueError,OverflowError) as exc:
        raise HTTPException(422,'Numeric preprocessing requires representable finite Float64 observations.') from exc
    if x.ndim!=2 or not len(x) or not x.shape[1] or not np.isfinite(x).all():
        raise HTTPException(422,'Numeric preprocessing requires a nonempty finite observation matrix.')
    return x


def _vector(state,key,dimensions,positive=False):
    try:value=np.asarray(state[key],dtype=np.float64)
    except (TypeError,ValueError,KeyError,OverflowError) as exc:
        raise HTTPException(422,'Invalid portable preprocessing state.') from exc
    if value.shape!=(dimensions,) or not np.isfinite(value).all() or positive and np.any(value<=0):
        raise HTTPException(422,'Portable preprocessing arrays must match features, be finite, and have positive scales.')
    return value


def from_bounds(low,high):
    """One bounded native min/max vector suffices for a streaming first stage."""
    lo=np.asarray(low,dtype=np.float64);hi=np.asarray(high,dtype=np.float64)
    if lo.ndim!=1 or hi.shape!=lo.shape or not len(lo) or not np.isfinite(lo).all() or not np.isfinite(hi).all() or np.any(hi<lo):
        raise HTTPException(422,'Preprocessing bounds must be finite ordered feature vectors.')
    with np.errstate(over='ignore',invalid='ignore'):width=hi-lo
    overflow=~np.isfinite(width)
    anchor=np.where(overflow,0.,lo)
    scale=np.where(overflow,np.maximum(np.abs(lo),np.abs(hi)),width)
    scale=np.where(lo==hi,1.,scale)
    if not np.isfinite(scale).all() or np.any(scale<=0):
        raise HTTPException(422,'Selected measurement range cannot be preconditioned reliably.')
    return {'anchor':anchor.tolist(),'prescale':scale.tolist()}


def precondition(values,state):
    """Apply only raw preconditioning, e.g. before partial_fit moments.

    Raw subtraction is preferred to preserve representable small differences at
    large locations. A quotient difference is used only when subtraction would
    overflow; genuinely unrepresentable new coordinates reject explicitly.
    """
    x=_matrix(values);dimensions=x.shape[1]
    anchor=_vector(state,'anchor',dimensions);scale=_vector(state,'prescale',dimensions,True)
    with np.errstate(over='ignore',invalid='ignore',divide='ignore',under='ignore'):
        z=(x-anchor)/scale
        bad=~np.isfinite(z)
        if bad.any():
            alternative=x/scale-anchor/scale
            z=np.where(bad,alternative,z)
    if not np.isfinite(z).all():
        raise HTTPException(422,'New observations exceed the finite preprocessing coordinate domain; rescale units or review the training cohort.')
    return z


def transform_portable(values,state):
    z=precondition(values,state);dimensions=z.shape[1]
    mean=_vector(state,'mean',dimensions);scale=_vector(state,'scale',dimensions,True)
    with np.errstate(over='ignore',invalid='ignore',divide='ignore',under='ignore'):scaled=(z-mean)/scale
    if not np.isfinite(scaled).all():
        raise HTTPException(422,'Standardized coordinates exceed finite representation; rescale units or review the training cohort.')
    return scaled


def _fit(values,conditioning):
    x=_matrix(values);z=precondition(x,conditioning)
    scaler=StandardScaler()
    with threadpool_limits(limits=1):scaled=scaler.fit_transform(z)
    state={**conditioning,'mean':scaler.mean_.tolist(),'scale':scaler.scale_.tolist()}
    if not np.isfinite(scaled).all():
        raise HTTPException(422,'Standardization produced unavailable coordinates; review measurement units.')
    return scaled,state


def fit_portable(values):
    """Fit BOTH stages on the supplied training/eligible cohort only."""
    x=_matrix(values)
    return _fit(x,from_bounds(x.min(axis=0),x.max(axis=0)))


class StableStandardScaler(TransformerMixin,BaseEstimator):
    """Cloneable training-only scaler with an explicit portable first stage.

    mean_/scale_ describe the preconditioned stage, not original-unit moments.
    Portable predictors must apply preconditioning_ before those two arrays.
    """
    def fit(self,X,y=None):
        _,state=fit_portable(X)
        self.preconditioning_={key:state[key] for key in ('anchor','prescale')}
        self.mean_=np.asarray(state['mean'],dtype=float)
        self.scale_=np.asarray(state['scale'],dtype=float)
        self.n_features_in_=len(self.mean_)
        if hasattr(X,'columns') and all(isinstance(name,str) for name in X.columns):
            self.feature_names_in_=np.asarray(X.columns,dtype=object)
        elif hasattr(self,'feature_names_in_'):
            del self.feature_names_in_
        return self

    def transform(self,X):
        check_is_fitted(self,['preconditioning_','mean_','scale_'])
        if hasattr(self,'feature_names_in_') and hasattr(X,'columns') and list(X.columns)!=self.feature_names_in_.tolist():
            raise HTTPException(422,'Predictor names and order must match fitted preprocessing features.')
        return transform_portable(X,{**self.preconditioning_,'mean':self.mean_.tolist(),'scale':self.scale_.tolist()})

    def get_feature_names_out(self,input_features=None):
        check_is_fitted(self,['n_features_in_'])
        names=(getattr(self,'feature_names_in_',np.asarray([f'x{i}' for i in range(self.n_features_in_)],dtype=object))
               if input_features is None else np.asarray(input_features,dtype=object))
        if names.shape!=(self.n_features_in_,):
            raise ValueError('Feature names must match fitted preprocessing dimensions.')
        return names


def standardize(values):
    """Preserve the existing new-model first-anchor convention and inverse units."""
    x=_matrix(values);constant=np.all(x==x[0],axis=0)
    anchor=x[0].copy()
    with np.errstate(over='ignore',invalid='ignore'):residuals=x-anchor
    fallback=~np.isfinite(residuals).all(axis=0)
    anchor[fallback]=0.;residuals[:,fallback]=x[:,fallback]
    prescale=np.max(np.abs(residuals),axis=0);prescale[prescale==0]=1.
    scaled,state=_fit(x,{'anchor':anchor.tolist(),'prescale':prescale.tolist()})
    with localcontext() as context:
        context.prec=80
        centers=[Decimal.from_float(float(x[0,j])) if constant[j] else
                 Decimal.from_float(state['prescale'][j]).fma(Decimal.from_float(state['mean'][j]),Decimal.from_float(state['anchor'][j])) for j in range(x.shape[1])]
        scales=[Decimal(1) if constant[j] else Decimal.from_float(state['scale'][j])*Decimal.from_float(state['prescale'][j]) for j in range(x.shape[1])]
    return scaled,centers,scales,constant
