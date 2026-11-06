"""One discoverable analysis taxonomy for navigation and assistant tools."""
CATEGORIES = [
    {'id':'descriptive','label':'Descriptive statistics & distributions','methods':['descriptive','ecdf','qq','normality']},
    {'id':'testing','label':'Statistical tests','methods':['onesample_t','ttest','paired_t','anova','mannwhitney','wilcoxon','kruskal','levene','friedman','hotelling']},
    {'id':'relationships','label':'Correlation & associations','methods':['correlation','kendall','association_rules']},
    {'id':'prediction','label':'Regression & classification','methods':['regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','regression_compare','logistic_classification','random_forest_classification','gradient_boosting_classification']},
    {'id':'temporal','label':'Time series & change detection','methods':['autoregression','cusum','pettitt','ruptures']},
    {'id':'clustering','label':'Clustering & dimension reduction','methods':['kmeans','dbscan','pca']},
    {'id':'anomalies','label':'Anomaly detection','methods':['isolation_forest','lof']},
    {'id':'survival','label':'Survival analysis','methods':['kaplan_meier','cox_ph']},
]


def category_for(method):
    return next((item['id'] for item in CATEGORIES if method in item['methods']), None)


def catalog():
    from ...analysis import AnalysisConfig
    from .scope import policy
    from .feature_policy import feature_policy
    return {'feature_policies':{method:feature_policy(method) for category in CATEGORIES for method in category['methods']},'execution_scopes':{method:policy(AnalysisConfig(method=method)) for category in CATEGORIES for method in category['methods']},'categories':CATEGORIES,'history':{'id':'history','label':'Analysis history & comparison'},
            'workflow':['data','modeler','builder','analysis','dashboard'],
            'navigation':{'analysis_page':'statistics','category_field':'analysis_category','legacy_pages':['statistics','mining']},
            'limits':['Analysis results are saved snapshots, not automatically refitted by dashboard filters.',
                      'Prediction simulation is available only when a saved run contains a supported predictor.']}
