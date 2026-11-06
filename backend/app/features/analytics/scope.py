"""Execution bounds shared by preflight, catalog tools and the scope UI."""
NO_SAMPLE={'ruptures','cusum','pettitt','autoregression'}
STREAMED={'descriptive','regression','kmeans','pca','ttest','anova'}
NORMALITY_WARNING='Shapiro–Wilk p-values above 5,000 valid observations may be inaccurate. Interpret with Q–Q plots; large samples can detect practically small departures.'

def policy(request):
    method=request.method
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
    if request.method=='ruptures':return 'change_point_window'
    if limits['streamed'] and not request.tuning.enabled:return 'full'
    if request.method in {'cusum','pettitt','autoregression'}:return 'latest'
    if request.method in {'kaplan_meier','cox_ph'}:return 'subject_uniform'
    if request.method in {'ttest','anova','mannwhitney','kruskal','levene','logistic_classification','random_forest_classification','gradient_boosting_classification'}:return 'stratified'
    return 'uniform'
