import { t } from './i18n';
import {chartPurpose} from './features/charts/chartPurposes';
import { chartCatalog, methods } from './catalog';
import type { ChartKind, AnalysisMethod } from './types';
const chartGroups: Record<ChartKind, string> = {
 get forest(){return t('값 비교');},
  get missingness(){return t('분포');},
  get pacf(){return t('추세');},
  get qq(){return t('분포');},
  get network(){return t('흐름·계층');},
  get gantt(){return t('추세');},
  get acf(){return t('추세');},
  get bump(){return t('추세');},
  get bland_altman(){return t('관계');},
  get candlestick(){return t('추세');},
  get mosaic(){return t('구성 비율');},
  get dumbbell(){return t('값 비교');},
  get ecdf(){return t('분포');},
  get grouped(){return t('값 비교');},
  get percent_stacked(){return t('구성 비율');},
  get stacked_area(){return t('추세');},
  get multi_line(){return t('추세');},
  get combo(){return t('추세');},
  get matrix_heatmap(){return t('관계');},
  get density2d(){return t('관계');},
  get violin(){return t('분포');},
  get kde(){return t('분포');},
  get interval(){return t('추세');},
  get pareto(){return t('값 비교');},
  get bullet(){return t('값 비교');},
  get sankey(){return t('흐름·계층');},
  get sunburst(){return t('흐름·계층');},
  get calendar(){return t('추세');},
  get parallel(){return t('관계');},
  get scatter_matrix(){return t('관계');},
  get geo(){return t('지도');},

  get bar(){return t("값 비교");}, get horizontal(){return t("값 비교");}, get stacked(){return t("값 비교");}, get radar(){return t("값 비교");}, get waterfall(){return t("값 비교");},
  get line(){return t("추세");}, get area(){return t("추세");}, get histogram(){return t("분포");}, get box(){return t("분포");}, get scatter(){return t("관계");}, get bubble(){return t("관계");}, get heatmap(){return t("관계");},
  get pie(){return t("구성 비율");}, get donut(){return t("구성 비율");}, get treemap(){return t("구성 비율");}, get funnel(){return t("구성 비율");},
};
const analysisGroups: Record<AnalysisMethod, string> = {
  get hdbscan(){return t('군집·차원 축소');},
  get bootstrap_mean_ci(){return t('평균·집단 비교');},
  get agglomerative_clustering(){return t('군집·차원 축소');},
  get seasonal_decompose(){return t('Time series');},
  get welch_anova(){return t('평균·집단 비교');},
  get ks_2samp(){return t('분포 탐색');},
  get gaussian_mixture(){return t('군집·차원 축소');},
  get fisher_exact(){return t('변수 관계');},
  get mcnemar(){return t('대응·반복측정');},
  get chi_square(){return t('변수 관계');},
  get ruptures(){return t('변화 탐지');},
  get logistic_classification(){return t("Classification");},
  get random_forest_classification(){return t("Classification");},
  get gradient_boosting_classification(){return t("Classification");},
  get autoregression(){return t("Time series");},
  get association_rules(){return t("Association rules");},
  get kaplan_meier(){return t("Survival");},
  get cox_ph(){return t("Survival");},

  get descriptive(){return t("분포 탐색");}, get ecdf(){return t("분포 탐색");}, get qq(){return t("분포 탐색");}, get normality(){return t("분포 탐색");},
  get onesample_t(){return t("평균·집단 비교");}, get ttest(){return t("평균·집단 비교");}, get anova(){return t("평균·집단 비교");}, get mannwhitney(){return t("평균·집단 비교");}, get kruskal(){return t("평균·집단 비교");}, get levene(){return t("평균·집단 비교");}, get hotelling(){return t("평균·집단 비교");},
  get paired_t(){return t("대응·반복측정");}, get wilcoxon(){return t("대응·반복측정");}, get friedman(){return t("대응·반복측정");},
  get correlation(){return t("변수 관계");}, get kendall(){return t("변수 관계");},
  get regression_compare(){return t("회귀·예측");}, get regression(){return t("회귀·예측");}, get ridge(){return t("회귀·예측");}, get lasso(){return t("회귀·예측");}, get elasticnet(){return t("회귀·예측");}, get huber(){return t("회귀·예측");}, get quantile_regression(){return t("회귀·예측");}, get pls_regression(){return t("회귀·예측");}, get random_forest_regression(){return t("회귀·예측");}, get gradient_boosting_regression(){return t("회귀·예측");}, get svr(){return t("회귀·예측");},
  get kmeans(){return t("군집·차원 축소");}, get dbscan(){return t("군집·차원 축소");}, get pca(){return t("군집·차원 축소");}, get lof(){return t("이상치 탐지");}, get isolation_forest(){return t("이상치 탐지");}, get cusum(){return t("변화 탐지");}, get pettitt(){return t("변화 탐지");},
};
const commonCharts=['bar','line','scatter','box','histogram','pie','donut','area','horizontal','heatmap'];
const chartRank=(id:string)=>{const rank=commonCharts.indexOf(id);return rank<0?commonCharts.length:rank;};
/** Translate display fields lazily while preserving service-owned chart IDs. */
export const chartPickerItems = chartCatalog.map(item => ({ id:item.kind, get label(){return item.label;}, get description(){return t(chartPurpose[item.kind]);},keywords:`${item.en} ${chartPurpose[item.kind]}`, get category(){return chartGroups[item.kind];}, icon:item.icon })).sort((a,b)=>chartRank(a.id)-chartRank(b.id));
export const analysisPickerItems = (mining:boolean,allowed?:readonly string[])=>methods.filter(item=>allowed?allowed.includes(item.method):item.mining===mining).map(item=>{
 const resultViews=['logistic_classification','random_forest_classification','gradient_boosting_classification'].includes(item.method)?t('Binary evaluation views: probability reliability, Brier score, precision–recall, ROC'):['regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'].includes(item.method)?t('Evaluation views: residual versus fitted, residual distribution, residual Q–Q'):undefined;
 return {id:item.method,label:item.label,description:item.desc,keywords:resultViews,resultViews,category:analysisGroups[item.method],icon:item.icon};
});
