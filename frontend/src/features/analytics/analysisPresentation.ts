import type {AnalysisResult} from '../../types';
/** Prioritize the estimand and interval in a compact saved summary; df/SE/t remain in its context. */
export function widgetMetrics(result:AnalysisResult){if(!result.mean_inference)return result.metrics;const order=['Mean effect','CI lower','CI upper','p-value'];return order.flatMap(label=>result.metrics.filter(metric=>metric.label===label));}

/** Legacy predictive artifacts share their recorded evaluation without changing saved result keys. */
export function defaultPredictiveContext(result:AnalysisResult){
 if(result.diagnostic_key||!['regression','regression_compare','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','logistic_classification','random_forest_classification','gradient_boosting_classification'].includes(result.method))return null;
 const evaluation=result.evaluation,label=evaluation?.evaluation_kind==='holdout'?'Holdout evaluation':evaluation?.evaluation_kind==='training'?'Training-data evaluation':evaluation?.evaluation_kind==='fitted_without_validation'?'Fitted without validation':'Evaluation evidence not recorded';
 return {label,rows:evaluation?.test_rows};
}
