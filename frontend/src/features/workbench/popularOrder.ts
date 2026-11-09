import type { AnalysisMethod, ChartKind } from '../../types';

// Editorial defaults, not usage telemetry. Future items retain their relative order.
export const popularCharts = [
  'bar', 'line', 'scatter', 'histogram', 'box', 'pie', 'donut',
  'horizontal', 'grouped', 'stacked', 'area', 'multi_line', 'heatmap',
  'bubble', 'percent_stacked', 'stacked_area', 'combo', 'matrix_heatmap',
  'waterfall', 'treemap', 'radar', 'funnel',
] satisfies ChartKind[];
export const popularAnalyses:readonly AnalysisMethod[] = [
  'descriptive','qq','ecdf',
  'correlation','kendall',
  'normality','ttest','paired_t','onesample_t','anova','levene','chi_square','welch_anova','mannwhitney','wilcoxon','kruskal','fisher_exact','ks_2samp','mcnemar','friedman','bootstrap_mean_ci','hotelling',
  'regression','ridge','lasso','elasticnet','random_forest_regression','gradient_boosting_regression','svr','huber','quantile_regression','pls_regression','regression_compare',
  'logistic_classification','random_forest_classification','gradient_boosting_classification',
  'kmeans','agglomerative_clustering','dbscan','gaussian_mixture','hdbscan',
  'autoregression','seasonal_decompose',
  'isolation_forest','lof','ruptures','cusum','pettitt',
  'association_rules',
  'pca',
  'kaplan_meier','cox_ph',
];

export function prioritize<T>(items: readonly T[], preferred: readonly string[], id: (item: T) => string): T[] {
  const ranks = new Map(preferred.map((value, index) => [value, index]));
  return [...items].sort((a, b) => (ranks.get(id(a)) ?? preferred.length) - (ranks.get(id(b)) ?? preferred.length));
}
