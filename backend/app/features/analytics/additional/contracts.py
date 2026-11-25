"""One strict input contract for the additional classical estimators."""
import math
import numbers
import numpy as np
from fastapi import HTTPException
from .catalog import METHODS,TARGETED,CLASSIFIERS,GROUPED,FORECASTS


def fail(message):raise HTTPException(422,message)


def parameters(request):
    spec=METHODS[request.method];supplied=request.algorithm_parameters
    if set(supplied)-set(spec['controls']):fail('Unsupported algorithm parameters: '+', '.join(sorted(set(supplied)-set(spec['controls']))))
    values={}
    for name,control in spec['controls'].items():
        value=supplied.get(name,control['default']);kind=control['type']
        if kind=='boolean':
            if type(value) is not bool:fail(f'{control["label"]} must be true or false.')
        elif kind=='choice':
            if value not in control['choices']:fail(f'{control["label"]}: choose a supported value.')
        elif isinstance(value,bool) or not isinstance(value,numbers.Real) or not math.isfinite(value) or not control['minimum']<=value<=control['maximum'] or kind=='integer' and int(value)!=value:
            fail(f'{control["label"]} must be '+('a whole number' if kind=='integer' else 'finite')+f' between {control["minimum"]} and {control["maximum"]}.')
        if kind=='integer':value=int(value)
        values[name]=value
    if request.persist_model or request.tuning.enabled:fail('This analysis supports explicit parameters and saved analysis results, not persisted full-row models or automatic search.')
    if request.scenario is not None or request.scenario_run_id:fail('Run a saved-result scenario through the scenario endpoint.')
    if request.execution_mode=='latest' and request.method not in FORECASTS:fail('A latest ordered window is available only for time-series models.')
    if request.method in FORECASTS and request.execution_mode=='sample':fail('Forecasts require a contiguous ordered window; random sampling is unsupported.')
    if spec['family']=='optimization' and request.execution_mode not in {'auto','exact'}:fail('Optimization must retain all constraints; sampling and latest windows are unsupported.')
    if request.method=='sarima' and values['p']+values['q']+(values['P']+values['Q'])*values['period']>64:fail('SARIMA state-size budget exceeded. Reduce seasonal period or AR/MA orders.')
    if request.method in {'holt_winters','ets'} and values['damped_trend'] and values['trend']=='none':fail('Damped trend requires an additive or multiplicative trend.')
    if spec['family']=='optimization' and values['use_upper_bound'] and values['upper_bound']<values['lower_bound']:fail('Upper variable bound must be at least the lower bound.')
    return values


def role_columns(request):
    """Required role identity must survive stale overlap with selected features."""
    result=[]
    if request.method in TARGETED:result.append(request.target)
    if request.method in GROUPED or METHODS[request.method]['family']=='optimization' and request.group:result.append(request.group)
    if request.method in FORECASTS:result.append(request.order_column)
    return list(dict.fromkeys(name for name in result if name))


def roles(request):
    return list(dict.fromkeys([*request.features,*role_columns(request)]))


def validate_roles(request,columns):
    from .... import engine as e
    from ..categorical import allowed_dtype
    spec=METHODS[request.method];p=parameters(request)
    def dtype(name):
        col=columns.get(name,{})
        return col.get('dtype','') if isinstance(col,dict) else str(col)
    features=request.features
    if request.method=='mutual_information' and p['predictor_scope']=='all_numeric':
        if features:fail('Use an empty selected predictor list when assessing all numeric predictors.')
        if not e.numeric(dtype(request.target)):fail('Select a numeric target column.')
        if not any(name!=request.target and e.numeric(dtype(name)) for name in columns):fail('At least one numeric predictor distinct from the target is required.')
        return
    minimum,maximum=spec['minimum_features'],spec['maximum_features']
    if len(set(features))!=len(features) or len(features)<minimum or (maximum is not None and len(features)>maximum):
        count=f'at least {minimum}' if maximum is None else f'{minimum}–{maximum}'
        fail(f'{spec["label"]} requires {count} distinct features.')
    if not all(name in columns and e.numeric(dtype(name)) for name in features):fail('Select existing numeric measurement columns; convert numeric text in data preparation first.')
    if request.method in TARGETED:
        if request.target not in columns or request.target in features:fail('Select a target/RHS column distinct from predictors/coefficients.')
        if request.method in CLASSIFIERS:
            if not allowed_dtype(dtype(request.target)):fail('Class labels must be scalar text, boolean or numeric codes.')
        elif not e.numeric(dtype(request.target)):fail('The target/RHS must be numeric.')
    if request.method in GROUPED:
        if request.group not in columns or request.group in features or request.method in TARGETED and request.group==request.target or not allowed_dtype(dtype(request.group)):fail('Select a separate scalar grouping column.')
    if request.method in FORECASTS:
        if not request.order_column or request.order_column not in columns or request.order_column in features:fail('Select a distinct numeric or typed-time order column.')
        if not(e.numeric(dtype(request.order_column)) or e.temporal(dtype(request.order_column))):fail('Forecast order must be numeric, date or timestamp.')
        if request.method=='prophet' and not e.temporal(dtype(request.order_column)):fail('Prophet requires a typed date/timestamp order column.')
        if request.order_columns and request.order_columns!=[request.order_column]:fail('This regular-series forecast uses one order column; filter independent series and prepare a unique regular grid first.')
    if spec['family']=='optimization':
        if request.group and (request.group not in columns or request.group in features or request.group==request.target or not allowed_dtype(dtype(request.group))):fail('Constraint relation column must be separate from coefficients and RHS.')
        if set(request.objective)-set(features) or not any(request.objective.get(name,0)!=0 for name in features):fail('Set a finite nonzero objective using selected decision columns only.')
        if not all(math.isfinite(value) for value in request.objective.values()):fail('Objective coefficients must be finite.')
        if not set(request.integer_features)<=set(features):fail('Integer variables must be selected decision columns.')


def check_frame(frame,request,p):
    spec=METHODS[request.method];family=spec['family'];x=frame[request.features].to_numpy(dtype=float);n,d=x.shape
    if n<spec['minimum_rows']:fail(f'{spec["label"]} requires at least {spec["minimum_rows"]} complete finite observations; {n} are available.')
    if n>spec['max_rows']:fail(f'The selected fitting cohort exceeds {spec["max_rows"]} rows. Use auto/sample or prepare a scientifically defined cohort.')
    if not np.isfinite(x).all():fail('Selected measurements must have finite Float64 values.')
    if spec.get('nonnegative') and (x<0).any():fail('NMF requires nonnegative values; prepare a justified nonnegative representation instead of silently shifting data.')
    if family not in {'optimization','independent','association'} and not np.any(np.ptp(x,axis=0)>0):fail('Selected predictors/measurements have no variation.')
    if family=='classification':
        from ..classifier_orientation import normalize_labels,orientation
        from sklearn.model_selection import train_test_split
        y=normalize_labels(frame[request.target]);counts=y.value_counts()
        if not 2<=len(counts)<=20 or counts.min()<4:fail('Classification requires 2–20 classes with at least 4 complete observations per class.')
        orientation(sorted(counts.index.tolist()),request.classification_positive_class)
        try:train,test,_,_=train_test_split(np.arange(n),y,test_size=p['test_size'],random_state=p['seed'],stratify=y)
        except ValueError as error:fail('The selected holdout cannot retain every class: '+str(error))
        if request.method=='knn_classification' and p['neighbors']>len(train):fail('Neighbors cannot exceed training observations.')
    if request.method=='poisson_regression':
        from .count_regression import validate
        validate(frame,request,p)
    if family in {'regression','feature_selection','mixed'} and request.method!='poisson_regression':
        y=frame[request.target].to_numpy(dtype=float)
        if not np.isfinite(y).all() or np.ptp(y)==0:fail('The numeric target must contain varying finite values.')
        if family=='regression':
            from sklearn.model_selection import train_test_split
            train,test=train_test_split(np.arange(n),test_size=p['test_size'],random_state=p['seed'])
            if np.ptp(y[test])==0:fail('The holdout target has no variation; change the split or prepare a larger representative cohort.')
            if request.method=='polynomial_regression':
                from sklearn.preprocessing import PolynomialFeatures
                terms=PolynomialFeatures(degree=p['degree'],interaction_only=p['interaction_only'],include_bias=False).fit(np.zeros((1,d))).n_output_features_
                if len(train)<terms+2:fail(f'Polynomial regression needs at least {terms+2} training rows for this degree/feature count. Reduce degree/features or increase the cohort.')
            if request.method=='knn_regression' and p['neighbors']>len(train):fail('Neighbors cannot exceed training observations.')
        if family=='feature_selection' and p['neighbors']>=n:fail('Mutual information neighbors must be smaller than the selected cohort.')
    if family=='clustering':
        if p['clusters']>=n or np.unique(x,axis=0).shape[0]<p['clusters']:fail('Cluster count must be below observations and no larger than distinct measured rows.')
        if request.method=='spectral_clustering' and p['neighbors']>=n:fail('Graph neighbors must be smaller than the cohort.')
    if family=='embedding':
        if request.method=='truncated_svd' and d<2:fail('Truncated SVD requires at least two numeric features.')
        count=p.get('components',0) or min(2,d,n-1)
        if count>min(d,n-1):fail('Requested components exceed measured features or independent observations.')
        if request.method=='umap' and p['neighbors']>=n:fail('UMAP neighborhood size must be smaller than the selected cohort.')
        if request.method=='tsne' and p['perplexity']>=n:fail('t-SNE perplexity must be smaller than the selected cohort.')
        if request.method=='fast_ica':
            from ..stable_coordinates import fit_portable
            scaled,_=fit_portable(x)
            if np.linalg.matrix_rank(scaled)<count:fail('ICA components exceed the selected matrix rank. Remove redundant features or reduce components.')
    if family=='optimization':
        rhs=frame[request.target].to_numpy(dtype=float)
        if not np.isfinite(rhs).all() or np.max(np.abs(x),initial=0)>1e12 or np.max(np.abs(rhs),initial=0)>1e12 or any(abs(value)>1e12 for value in request.objective.values()):fail('Scale finite objectives, coefficients and RHS to absolute magnitude at most 1e12.')
        if request.method=='mixed_integer_programming' and not request.integer_features:fail('Choose at least one integer variable for MILP.')
        if request.group and not set(frame[request.group].astype(str).str.strip())<={'<=','≤','le','=','==','eq','>=','≥','ge'}:fail('Constraint relations must be <=, = or >= (le/eq/ge).')
    if request.method=='distribution_fit':
        if np.ptp(x[:,0])==0:fail('Distribution fitting requires varying observations.')
        if p['distribution']!='normal' and (x<=0).any():fail('Gamma and Weibull fits require strictly positive observations.')
    if family=='association' and not np.isin(x,[0,1]).all():fail('FP-Growth requires complete 0/1 indicator columns.')
    if family=='mixed':
        counts=frame.groupby(request.group,sort=False,observed=True).size()
        if not 3<=len(counts)<=100 or counts.min()<3:fail('Random-intercept models require 3–100 groups, each with at least 3 complete observations.')
        from ..stable_coordinates import fit_portable
        scaled,_=fit_portable(x)
        if np.linalg.matrix_rank(np.c_[np.ones(n),scaled])<d+1:fail('Mixed-model fixed effects are rank deficient; remove redundant predictors.')
    if request.method in {'dagostino_normality','anderson_normality'} and np.ptp(x[:,0])==0:fail('Normality diagnostics require varying measurements.')
    if request.method=='bartlett':
        groups=[part[request.features[0]].to_numpy(dtype=float) for _,part in frame.groupby(request.group,sort=False,observed=True)]
        if not 2<=len(groups)<=20 or any(len(values)<2 or np.var(values)==0 for values in groups):fail('Bartlett requires 2–20 groups, each with at least 2 varying finite measurements.')
    return x
