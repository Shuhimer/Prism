import analysisCatalog from './features/analytics/analysisCatalog.generated.json';
import {popularCharts,popularAnalyses,prioritize} from './features/workbench/popularOrder';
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
const analysisGroups:Record<string,string>=Object.fromEntries(analysisCatalog.categories.flatMap(group=>group.methods.map(method=>[method,group.label])));

/** Translate display fields lazily while preserving service-owned chart IDs. */
export const chartPickerItems = prioritize(chartCatalog,popularCharts,item=>item.kind).map(item => ({ id:item.kind, get label(){return item.label;}, get description(){return t(chartPurpose[item.kind]);},keywords:`${item.en} ${chartPurpose[item.kind]}`, get category(){return chartGroups[item.kind];}, icon:item.icon }));

export const analysisPickerItems = (mining:boolean,allowed?:readonly string[],categoryLabel?:string)=>prioritize(methods,allowed||popularAnalyses,item=>item.method).filter(item=>allowed?allowed.includes(item.method):item.mining===mining).map(item=>{
 const resultViews=['logistic_classification','random_forest_classification','gradient_boosting_classification'].includes(item.method)?t('Binary evaluation views: probability reliability, Brier score, precision–recall, ROC'):['regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'].includes(item.method)?t('Evaluation views: residual versus fitted, residual distribution, residual Q–Q'):undefined;
 return {id:item.method,label:item.label,description:item.desc,keywords:['en' in item ? item.en : undefined,resultViews].filter(Boolean).join(' '),resultViews,category:t(categoryLabel||analysisGroups[item.method]||'Analysis'),icon:item.icon};
});
