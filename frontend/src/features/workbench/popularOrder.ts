import type { AnalysisMethod, ChartKind } from '../../types';

// Editorial defaults, not usage telemetry. Future items retain their relative order.
export const popularCharts = [
  'bar', 'line', 'scatter', 'histogram', 'box', 'pie', 'donut',
  'horizontal', 'grouped', 'stacked', 'area', 'multi_line', 'heatmap',
  'bubble', 'percent_stacked', 'stacked_area', 'combo', 'matrix_heatmap',
  'waterfall', 'treemap', 'radar', 'funnel',
] satisfies ChartKind[];
export const popularAnalyses:readonly AnalysisMethod[] = [
  'descriptive','qq','ecdf','distribution_fit',
  'correlation','kendall',
  'normality','dagostino_normality','anderson_normality','ttest','paired_t','onesample_t','anova','levene','bartlett','chi_square','welch_anova','mannwhitney','wilcoxon','kruskal','fisher_exact','ks_2samp','mcnemar','friedman','bootstrap_mean_ci','bayesian_mean','hotelling',
  'regression','polynomial_regression','gam','ridge','bayesian_ridge','lasso','elasticnet','decision_tree_regression','random_forest_regression','gradient_boosting_regression','xgboost_regression','lightgbm_regression','catboost_regression','knn_regression','svr','huber','quantile_regression','pls_regression','mixed_effects','regression_compare',
  'logistic_classification','decision_tree_classification','random_forest_classification','svm_classification','knn_classification','gaussian_naive_bayes','gradient_boosting_classification','xgboost_classification','lightgbm_classification','catboost_classification',
  'kmeans','minibatch_kmeans','agglomerative_clustering','dbscan','gaussian_mixture','hdbscan','birch','spectral_clustering',
  'autoregression','arima','sarima','holt_winters','ets','garch','prophet','seasonal_decompose',
  'isolation_forest','robust_zscore','iqr_outliers','lof','one_class_svm','hbos','ruptures','cusum','pettitt',
  'association_rules','fpgrowth','eclat',
  'pca','mutual_information','kernel_pca','fast_ica','nmf','truncated_svd','umap','tsne',
  'linear_programming','mixed_integer_programming',
  'kaplan_meier','cox_ph',
];

export function prioritize<T>(items: readonly T[], preferred: readonly string[], id: (item: T) => string): T[] {
  const ranks = new Map(preferred.map((value, index) => [value, index]));
  return [...items].sort((a, b) => (ranks.get(id(a)) ?? preferred.length) - (ranks.get(id(b)) ?? preferred.length));
}
