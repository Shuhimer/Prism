"""Valid method-specific overrides for broad API/execution contract fixtures."""


def expansion_settings(method):
    if method=='binomial_test':
        from app.features.analytics.mcnemar import category_token
        return {'features':['a'],'positive_category':category_token(1),'target':'','group':''}
    if method=='chi_square_gof':
        from app.features.analytics.mcnemar import category_token
        return {'features':['a'],'target':'','group':'','gof_expected':[
            {'category_token':category_token(value),'probability':.5} for value in [0,1]]}
    if method=='sign_test':return {'features':['x','z'],'target':'','group':''}
    if method=='poisson_regression':return {'features':['x','z'],'target':'a','group':'','observation_unit':'independent'}
    if method in {'chi_square','fisher_exact','mcnemar'}:
        settings={'features':['a','b']}
        if method=='mcnemar':
            from app.features.analytics.mcnemar import category_token
            settings['positive_category']=category_token(1)
        return settings
    if method=='hdbscan':return {'features':['x','z'],'hyperparameters':{'hdbscan_min_cluster_size':5,'hdbscan_min_samples':0}}
    if method=='bootstrap_mean_ci':return {'features':['x','z'],'hyperparameters':{'bootstrap_resamples':199}}
    if method=='agglomerative_clustering':return {'features':['x','z'],'hyperparameters':{'agglomerative_clusters':2}}
    if method=='seasonal_decompose':return {'features':['w'],'order_column':'order','order_columns':[],'target':'','group':'','hyperparameters':{'seasonal_period':4}}
    if method=='welch_anova':return {'features':['x','z'],'group':'class'}
    if method=='ks_2samp':return {'features':['x','z'],'group':'class'}
    if method=='gaussian_mixture':
        return {'features':['x','z'],'hyperparameters':{'mixture_components':2,'covariance_type':'diag','gmm_n_init':1}}
    from app.features.analytics.additional.catalog import METHODS
    spec=METHODS.get(method)
    if spec is None:return {}
    family=spec['family'];settings={}
    if family in {'regression','classification','feature_selection'}:
        settings.update(features=['x','z'],target='class' if family=='classification' else 'y')
    elif family=='mixed':
        settings.update(features=['x','z'],target='mixed_y',group='mixed_group4')
    elif family=='grouped':
        settings.update(features=['x'],group='group')
    elif family=='independent':
        settings.update(features=['x'])
    elif family=='forecast':
        settings.update(features=['w'],target='',group='',order_columns=[],order_column='timestamp' if method=='prophet' else 'order')
    elif family=='optimization':
        settings.update(features=['a','b'],target='rhs',group='relation',objective={'a':1.0,'b':1.0},
                        integer_features=['a'] if method=='mixed_integer_programming' else [],
                        algorithm_parameters={'direction':'maximize'})
    elif family=='association':
        settings.update(features=['a','b'])
    elif family=='embedding':
        settings.update(features=['pos_x','pos_z'] if method=='nmf' else ['x','z'])
    elif family in {'clustering','anomaly'}:
        settings.update(features=['x','z'])

    controls={}
    if family in {'regression','classification'} and method in {
        'xgboost_classification','lightgbm_classification','catboost_classification',
        'xgboost_regression','lightgbm_regression','catboost_regression',
    }:
        controls['iterations']=10
    if family=='forecast':
        controls.update(horizon=2,holdout_fraction=.2,window_rows=100,max_iter=100)
        if method=='garch':controls['max_iter']=300
        if method=='prophet':controls.update(changepoints=4,weekly=False,yearly=False,daily=False)
    if method=='tsne':controls.update(perplexity=5,max_iter=250)
    if method=='umap':controls['neighbors']=5
    if method=='spectral_clustering':controls['neighbors']=5
    if controls:settings['algorithm_parameters']=controls
    return settings


def apply_expansion_settings(values,method):
    overrides=expansion_settings(method)
    hyperparameters=overrides.pop('hyperparameters',{})
    values.update(overrides)
    if hyperparameters:values.setdefault('hyperparameters',{}).update(hyperparameters)
    return values
