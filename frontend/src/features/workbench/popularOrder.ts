import type { AnalysisMethod, ChartKind } from '../../types';

// Editorial defaults, not usage telemetry. Future items retain their relative order.
export const popularCharts = [
  'bar', 'line', 'scatter', 'histogram', 'box', 'pie', 'donut',
  'horizontal', 'grouped', 'stacked', 'area', 'multi_line', 'heatmap',
  'bubble', 'percent_stacked', 'stacked_area', 'combo', 'matrix_heatmap',
  'waterfall', 'treemap', 'radar', 'funnel',
] satisfies ChartKind[];
export const popularAnalyses = [
  'descriptive', 'correlation', 'normality', 'ttest', 'anova', 'regression',
  'logistic_classification', 'random_forest_classification', 'kmeans', 'pca',
  'isolation_forest', 'dbscan', 'ridge', 'lasso', 'random_forest_regression',
  'gradient_boosting_regression', 'regression_compare', 'paired_t', 'onesample_t',
  'welch_anova', 'mannwhitney', 'kruskal', 'chi_square', 'levene', 'wilcoxon',
  'friedman', 'fisher_exact', 'kendall', 'qq', 'ecdf', 'bootstrap_mean_ci',
  'autoregression', 'seasonal_decompose', 'ruptures', 'cusum', 'pettitt',
  'agglomerative_clustering', 'hdbscan', 'gaussian_mixture', 'lof',
] satisfies AnalysisMethod[];

export function prioritize<T>(items: readonly T[], preferred: readonly string[], id: (item: T) => string): T[] {
  const ranks = new Map(preferred.map((value, index) => [value, index]));
  return [...items].sort((a, b) => (ranks.get(id(a)) ?? preferred.length) - (ranks.get(id(b)) ?? preferred.length));
}
