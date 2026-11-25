"""Primary navigation and overlapping methodology facets; no algorithm aliases."""
from pathlib import Path
import json

REFERENCE_URL='https://chatgpt.com/s/t_6af1c633ce6c8191adcf518fb7c381e2'
# Editorial defaults: common foundational methods first, never measured usage ranks.
# Declare the complete display order here; adding parameter metadata cannot reorder it.
CATEGORIES=[
 {'id': 'descriptive', 'label': 'Descriptive statistics & distributions', 'methods': ['descriptive', 'qq', 'ecdf', 'distribution_fit']},
 {'id': 'relationships', 'label': 'Exploratory analysis & correlation', 'methods': ['correlation', 'kendall', 'vif']},
 {'id': 'testing', 'label': 'Statistical inference & tests', 'methods': ['normality', 'onesample_t', 'ttest', 'paired_t', 'anova', 'welch_anova', 'binomial_test', 'chi_square', 'chi_square_gof', 'fisher_exact', 'levene', 'sign_test', 'mannwhitney', 'wilcoxon', 'kruskal', 'mcnemar', 'friedman', 'ks_2samp', 'bootstrap_mean_ci', 'bartlett', 'dagostino_normality', 'anderson_normality', 'bayesian_mean', 'hotelling']},
 {'id': 'prediction', 'label': 'Regression models', 'methods': ['regression', 'polynomial_regression', 'ridge', 'lasso', 'elasticnet', 'poisson_regression', 'decision_tree_regression', 'random_forest_regression', 'knn_regression', 'svr', 'gradient_boosting_regression', 'xgboost_regression', 'lightgbm_regression', 'catboost_regression', 'huber', 'quantile_regression', 'pls_regression', 'bayesian_ridge', 'gam', 'mixed_effects', 'regression_compare']},
 {'id': 'classification', 'label': 'Classification models', 'methods': ['logistic_classification', 'decision_tree_classification', 'gaussian_naive_bayes', 'knn_classification', 'random_forest_classification', 'svm_classification', 'gradient_boosting_classification', 'xgboost_classification', 'lightgbm_classification', 'catboost_classification']},
 {'id': 'clustering', 'label': 'Cluster analysis', 'methods': ['kmeans', 'agglomerative_clustering', 'dbscan', 'gaussian_mixture', 'minibatch_kmeans', 'hdbscan', 'birch', 'spectral_clustering']},
 {'id': 'temporal', 'label': 'Time series analysis', 'methods': ['seasonal_decompose', 'holt_winters', 'ets', 'autoregression', 'arima', 'sarima', 'prophet', 'garch']},
 {'id': 'anomalies', 'label': 'Anomaly & change detection', 'methods': ['iqr_outliers', 'robust_zscore', 'isolation_forest', 'lof', 'hbos', 'one_class_svm', 'cusum', 'pettitt', 'ruptures']},
 {'id': 'patterns', 'label': 'Association & pattern analysis', 'methods': ['association_rules', 'fpgrowth', 'eclat']},
 {'id': 'dimension_reduction', 'label': 'Dimension reduction & features', 'methods': ['pca', 'truncated_svd', 'nmf', 'fast_ica', 'kernel_pca', 'tsne', 'umap', 'mutual_information']},
 {'id': 'optimization', 'label': 'Optimization & decision analysis', 'methods': ['linear_programming', 'mixed_integer_programming']},
 {'id': 'survival', 'label': 'Survival analysis', 'methods': ['kaplan_meier', 'cox_ph']},
]

ADDITIONAL_METHODS=json.loads((Path(__file__).parent/'additional/catalog.json').read_text())
_registered={method:group['id'] for group in CATEGORIES for method in group['methods']}
if len(_registered)!=sum(len(group['methods']) for group in CATEGORIES):
    raise ValueError('Every analysis method must have exactly one primary category.')
for method,spec in ADDITIONAL_METHODS.items():
    if _registered.get(method)!=spec['category']:
        raise ValueError(f'Place {method} explicitly in its primary category before publishing its controls.')


def methodology_catalog():
    primary={group['id']:group['methods'] for group in CATEGORIES}
    definitions=[
        ('descriptive','Descriptive statistics',primary['descriptive']),
        ('eda','Exploratory data analysis',['descriptive','qq','ecdf','normality','correlation','kendall','vif','pca']),
        ('inference','Statistical inference & tests',primary['testing']),
        ('regression','Regression models',[*primary['prediction'],'vif','cox_ph']),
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
