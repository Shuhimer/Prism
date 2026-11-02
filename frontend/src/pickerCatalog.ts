import { chartCatalog, methods } from './catalog';
import type { ChartKind, AnalysisMethod } from './types';
const chartGroups: Record<ChartKind, string> = {
  bar:'값 비교', horizontal:'값 비교', stacked:'값 비교', radar:'값 비교', waterfall:'값 비교',
  line:'추세', area:'추세', histogram:'분포', box:'분포', scatter:'관계', bubble:'관계', heatmap:'관계',
  pie:'구성 비율', donut:'구성 비율', treemap:'구성 비율', funnel:'구성 비율',
};
const analysisGroups: Record<AnalysisMethod, string> = {
  descriptive:'분포 탐색', ecdf:'분포 탐색', qq:'분포 탐색', normality:'분포 탐색',
  onesample_t:'평균·집단 비교', ttest:'평균·집단 비교', anova:'평균·집단 비교', mannwhitney:'평균·집단 비교', kruskal:'평균·집단 비교', levene:'평균·집단 비교', hotelling:'평균·집단 비교',
  paired_t:'대응·반복측정', wilcoxon:'대응·반복측정', friedman:'대응·반복측정',
  correlation:'변수 관계', kendall:'변수 관계',
  regression:'회귀·예측', ridge:'회귀·예측', lasso:'회귀·예측', elasticnet:'회귀·예측', huber:'회귀·예측', quantile_regression:'회귀·예측', pls_regression:'회귀·예측', random_forest_regression:'회귀·예측', gradient_boosting_regression:'회귀·예측', svr:'회귀·예측',
  kmeans:'군집·차원 축소', dbscan:'군집·차원 축소', pca:'군집·차원 축소', lof:'이상치 탐지', isolation_forest:'이상치 탐지', cusum:'변화 탐지', pettitt:'변화 탐지',
};
export const chartPickerItems = chartCatalog.map(item => ({ id:item.kind, label:item.label, description:item.en, category:chartGroups[item.kind], icon:item.icon }));
export const analysisPickerItems = (mining: boolean) => methods.filter(item => item.mining === mining).map(item => ({ id:item.method, label:item.label, description:item.desc, category:analysisGroups[item.method], icon:item.icon }));
