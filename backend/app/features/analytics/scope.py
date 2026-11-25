"""Execution bounds shared by preflight, catalog tools and the scope UI."""
from .aggregate_handlers import AGGREGATE_METHODS

NO_SAMPLE={'welch_anova','mcnemar','chi_square','ruptures','cusum','pettitt','autoregression'}
STREAMED={'welch_anova','descriptive','regression','kmeans','pca','ttest','anova'} | AGGREGATE_METHODS
NORMALITY_WARNING='Shapiro–Wilk p-values above 5,000 valid observations may be inaccurate. Interpret with Q–Q plots; large samples can detect practically small departures.'

def policy(request):
    method=request.method
    from .additional.catalog import get_spec
    spec=get_spec(method)
    if spec:
        from .additional.contracts import parameters
        p=parameters(request);ordered=spec['family']=='forecast';exact=spec['family']=='optimization'
        cap=p.get('window_rows',spec['max_rows']) if ordered else spec['max_rows']
        if method.startswith(('xgboost_','lightgbm_','catboost_')):
            cap=min(cap,max(spec['minimum_rows'],50_000_000//max(1,len(request.features)*p['iterations']*p['max_depth'])))
        return {'source_limit':None,'valid_limit':cap,'sample_limit':None if ordered or exact else cap,
                'sampling':not(ordered or exact),'streamed':False,'tuning_limit':None,'ordered_window':ordered}

    if method=='hdbscan':
        from .density_hierarchy_policy import budget
        details=budget(request)
        return {'source_limit':None,'valid_limit':details['row_budget'],'sample_limit':details['row_budget'],'sampling':True,'streamed':False,'tuning_limit':None,'resource_budget':details}
    if method=='bootstrap_mean_ci':
        from .bootstrap_policy import budget
        details=budget(request)
        return {'source_limit':None,'valid_limit':details['row_budget'],'sample_limit':details['row_budget'],'sampling':True,'streamed':False,'tuning_limit':None,'resource_budget':details}
    if method=='agglomerative_clustering':
        from .agglomerative_policy import budget
        details=budget(request)
        return {'source_limit':None,'valid_limit':details['row_budget'],'sample_limit':details['row_budget'],'sampling':True,'streamed':False,'tuning_limit':None,'resource_budget':details}
    if method=='seasonal_decompose':return {'source_limit':None,'valid_limit':request.hyperparameters.series_window_rows,'sample_limit':None,'sampling':False,'streamed':False,'tuning_limit':None,'ordered_window':True,'validation_cost':'Exact global order validation scans full filtered source; bounded native returned rows, engine aggregation may spill.'}
    if method in {'ecdf','qq'}:return {'source_limit':None,'valid_limit':None,'sample_limit':100000,'sampling':True,'streamed':True,'tuning_limit':None}
    if method=='welch_anova':return {'source_limit':None,'valid_limit':None,'sample_limit':None,'sampling':False,'streamed':True,'tuning_limit':None}
    if method=='ks_2samp':return {'source_limit':None,'valid_limit':10000,'sample_limit':10000,'sampling':True,'streamed':False,'tuning_limit':None}
    if method=='gaussian_mixture':
        from .gaussian_mixture_policy import budget
        details=budget(request)
        return {'source_limit':None,'valid_limit':details['row_budget'],'sample_limit':details['row_budget'],'sampling':True,'streamed':False,'tuning_limit':None,'resource_budget':details}
    if method=='fisher_exact':
        return {'source_limit':None,'valid_limit':None,'sample_limit':8000,'sampling':True,'streamed':True,'tuning_limit':None,'effect_support_width_limit':4001,'solver_wall_timeout_seconds':5}
    if method in AGGREGATE_METHODS:
        return {'source_limit':None,'valid_limit':None,'sample_limit':None,'sampling':False,'streamed':True,'tuning_limit':None}
    if method=='ruptures':
        from .change_points import row_limit
        cap=row_limit(request.change_points)
        return {'source_limit':cap,'valid_limit':cap,'sample_limit':cap,'sampling':False,'streamed':False,'tuning_limit':None}
    streamed=method in STREAMED or method=='correlation' and request.correlation=='pearson'
    cap=10000 if method in {'normality','dbscan','lof','svr','quantile_regression'} else 20000 if method=='cox_ph' else None if streamed else 100000
    sample_cap=min(cap or 100000,5000 if method=='ecdf' else 20000 if request.tuning.enabled else 100000)
    return {'source_limit':None if streamed else 100000,'valid_limit':cap,'sample_limit':sample_cap,'sampling':method not in NO_SAMPLE,'streamed':streamed,'tuning_limit':20000 if request.tuning.enabled else None}


def automatic_strategy(request):
    limits=policy(request)
    from .additional.catalog import FORECASTS,CLASSIFIERS,uses_pairwise_mutual_information
    if uses_pairwise_mutual_information(request):return 'per_column'
    if request.method in FORECASTS:return 'latest'
    if request.method in CLASSIFIERS or request.method=='bartlett':return 'stratified'
    if request.method=='seasonal_decompose':return 'latest'
    if request.method=='ruptures':return 'change_point_window'
    if limits['streamed'] and not request.tuning.enabled:return 'full'
    if request.method in {'cusum','pettitt','autoregression'}:return 'latest'
    if request.method in {'kaplan_meier','cox_ph'}:return 'subject_uniform'
    if request.method in {'ks_2samp','ttest','anova','mannwhitney','kruskal','levene','logistic_classification','random_forest_classification','gradient_boosting_classification'}:return 'stratified'
    return 'uniform'
