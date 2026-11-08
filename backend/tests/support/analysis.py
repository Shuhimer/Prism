"""Valid method-specific overrides for broad API/execution contract fixtures."""


def expansion_settings(method):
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
    return {}


def apply_expansion_settings(values,method):
    overrides=expansion_settings(method)
    hyperparameters=overrides.pop('hyperparameters',{})
    values.update(overrides)
    if hyperparameters:values.setdefault('hyperparameters',{}).update(hyperparameters)
    return values
