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
  'correlation','kendall','vif',
  'normality','onesample_t','ttest','paired_t','anova','welch_anova','binomial_test','chi_square','chi_square_gof','fisher_exact','levene','sign_test','mannwhitney','wilcoxon','kruskal','mcnemar','friedman','ks_2samp','bootstrap_mean_ci','bartlett','dagostino_normality','anderson_normality','bayesian_mean','hotelling',
  'regression','polynomial_regression','ridge','lasso','elasticnet','poisson_regression','decision_tree_regression','random_forest_regression','knn_regression','svr','gradient_boosting_regression','xgboost_regression','lightgbm_regression','catboost_regression','huber','quantile_regression','pls_regression','bayesian_ridge','gam','mixed_effects','regression_compare',
  'logistic_classification','decision_tree_classification','gaussian_naive_bayes','knn_classification','random_forest_classification','svm_classification','gradient_boosting_classification','xgboost_classification','lightgbm_classification','catboost_classification',
  'kmeans','agglomerative_clustering','dbscan','gaussian_mixture','minibatch_kmeans','hdbscan','birch','spectral_clustering',
  'seasonal_decompose','holt_winters','ets','autoregression','arima','sarima','prophet','garch',
  'iqr_outliers','robust_zscore','isolation_forest','lof','hbos','one_class_svm','cusum','pettitt','ruptures',
  'association_rules','fpgrowth','eclat',
  'pca','truncated_svd','nmf','fast_ica','kernel_pca','tsne','umap','mutual_information',
  'linear_programming','mixed_integer_programming',
  'kaplan_meier','cox_ph',
];

export function prioritize<T>(items: readonly T[], preferred: readonly string[], id: (item: T) => string): T[] {
  const ranks = new Map(preferred.map((value, index) => [value, index]));
  return [...items].sort((a, b) => (ranks.get(id(a)) ?? preferred.length) - (ranks.get(id(b)) ?? preferred.length));
}
