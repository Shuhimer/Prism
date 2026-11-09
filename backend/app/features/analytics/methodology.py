"""Primary navigation and overlapping methodology facets; no algorithm aliases."""
REFERENCE_URL='https://chatgpt.com/s/t_6af1c633ce6c8191adcf518fb7c381e2'
# Editorial defaults: common foundational methods first, never measured usage ranks.
CATEGORIES=[
 {'id':'descriptive','label':'Descriptive statistics & distributions','methods':['descriptive','qq','ecdf']},
 {'id':'relationships','label':'Exploratory analysis & correlation','methods':['correlation','kendall']},
 {'id':'testing','label':'Statistical inference & tests','methods':['normality','ttest','paired_t','onesample_t','anova','levene','chi_square','welch_anova','mannwhitney','wilcoxon','kruskal','fisher_exact','ks_2samp','mcnemar','friedman','bootstrap_mean_ci','hotelling']},
 {'id':'prediction','label':'Regression models','methods':['regression','ridge','lasso','elasticnet','random_forest_regression','gradient_boosting_regression','svr','huber','quantile_regression','pls_regression','regression_compare']},
 {'id':'classification','label':'Classification models','methods':['logistic_classification','random_forest_classification','gradient_boosting_classification']},
 {'id':'clustering','label':'Cluster analysis','methods':['kmeans','agglomerative_clustering','dbscan','gaussian_mixture','hdbscan']},
 {'id':'temporal','label':'Time series analysis','methods':['autoregression','seasonal_decompose']},
 {'id':'anomalies','label':'Anomaly & change detection','methods':['isolation_forest','lof','ruptures','cusum','pettitt']},
 {'id':'patterns','label':'Association & pattern analysis','methods':['association_rules']},
 {'id':'dimension_reduction','label':'Dimension reduction & features','methods':['pca']},
 {'id':'survival','label':'Survival analysis','methods':['kaplan_meier','cox_ph']},
]


from pathlib import Path
import json
ADDITIONAL_METHODS=json.loads((Path(__file__).parent/'additional/catalog.json').read_text())
CATEGORIES.insert(-1,{'id':'optimization','label':'Optimization & decision analysis','methods':[]})
for method,spec in ADDITIONAL_METHODS.items():
    group=next(group for group in CATEGORIES if group['id']==spec['category'])
    methods=group['methods'];after=spec.get('after')
    methods.insert(methods.index(after)+1 if after in methods else len(methods),method)


def methodology_catalog():
    primary={group['id']:group['methods'] for group in CATEGORIES}
    definitions=[
        ('descriptive','Descriptive statistics',primary['descriptive']),
        ('eda','Exploratory data analysis',['descriptive','qq','ecdf','normality','correlation','kendall','pca']),
        ('inference','Statistical inference & tests',primary['testing']),
        ('regression','Regression models',[*primary['prediction'],'cox_ph']),
        ('classification','Classification models',primary['classification']),
        ('clustering','Cluster analysis',primary['clustering']),
        ('time_series','Time series analysis',[*primary['temporal'],'ruptures','cusum','pettitt']),
        ('anomaly','Anomaly & change detection',primary['anomalies']),
        ('patterns','Association & pattern analysis',primary['patterns']),
        ('causal','Causal inference & experiments',[]),
        ('features','Dimension reduction & features',primary['dimension_reduction']),
        ('optimization','Optimization & decision analysis',primary['optimization']),
        ('unstructured','Deep learning & unstructured data',[]),
        ('agentic','Generative AI & intelligent analysis',[]),
    ]
    facets=[{'id':key,'label':label,'methods':methods,'supported':bool(methods)} for key,label,methods in definitions]
    return {'source':REFERENCE_URL,'hierarchy':['analysis_purpose','methodology','algorithm','result'],
            'overlapping_facets':True,'order_basis':'Foundational/common methods first; editorial order, not usage telemetry.',
            'facets':facets,'extensions':[{'id':'survival','label':'Survival analysis','methods':primary['survival'],'reason':'Time-to-event methods extend the reference taxonomy.'}],
            'notes':['Unsupported methodology families are not executable analysis menus.',
                     'Generative AI is provided by the application agent; this does not register an LLM as a statistical estimator.']}
