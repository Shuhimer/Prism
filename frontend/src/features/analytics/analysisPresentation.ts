import type {AnalysisResult,ResultMetric} from '../../types';

const analysisColumnMessages = new Map([
 ['seed','Random seed'],
 ['confidence_level','Confidence level'],
 ['p_status','P-value status'],
 ['alternative','Alternative hypothesis'],
 ['resamples','Monte Carlo resamples'],
 ['null_median','Null median'],
 ['null_proportion','Null success probability'],
 ['cohens_w','Cohen’s w'],
 ['ci_low','Confidence interval lower bound'],
 ['ci_lower','Confidence interval lower bound'],
 ['ci_high','Confidence interval upper bound'],
 ['ci_upper','Confidence interval upper bound'],
]);

/** Resolve a display message while preserving the stored column ID for the table. */
export function analysisColumnMessage(column:string):string {
 return analysisColumnMessages.get(column) ?? column;
}

const pValueFields = new Set([
 'p-value','p-value (asymptotic)','p-value (exact two-sided)','p-value (Holm)','p_value','p_value_holm',
]);
const pValueMethods = new Set([
 'anova','bartlett','binomial_test','chi_square','chi_square_gof','dagostino_normality','fisher_exact',
 'friedman','hotelling','kendall','kruskal','ks_2samp','levene','mannwhitney','mcnemar','mixed_effects',
 'normality','onesample_t','paired_t','pettitt','sign_test','ttest','welch_anova','wilcoxon',
]);

export function pValueText(value:unknown):string|undefined {
 if(typeof value!=='number'||!Number.isFinite(value)||value<0||value>1)return undefined;
 if(value>0&&value<0.001)return 'p < 0.001';
 const rounded=Number(value.toPrecision(3));
 // Keep the displayed value on the same side of a conventional threshold.
 const crossesThreshold=[0.001,0.01,0.05,0.1,1].some(threshold=>Math.sign(value-threshold)!==Math.sign(rounded-threshold));
 return `p = ${crossesThreshold?value:rounded}`;
}

export function pValueMetricText(metric:ResultMetric,translate:(key:string)=>string):string|undefined {
 if(!pValueFields.has(metric.label))return undefined;
 const status=metric.status??metric.value_status;
 if(status==='underflow')return translate('Below numerical precision');
 if(status==='zero_approximation')return translate('Asymptotic approximation zero');
 if(status?.startsWith('unavailable'))return translate('P-value unavailable');
 return pValueText(metric.value);
}

export function pValueCellText(method:string,column:string,value:unknown,row:Record<string,unknown>,translate:(key:string)=>string):string|undefined {
 if(!pValueMethods.has(method)||!pValueFields.has(column))return undefined;
 const adjusted=column==='p_value_holm'||column==='p-value (Holm)';
 const status=adjusted?row.p_value_holm_status:row.p_value_status??row.p_status;
 if(status==='underflow')return translate('Below numerical precision');
 if(status==='zero_approximation')return translate('Asymptotic approximation zero');
 if(typeof status==='string'&&status.startsWith('unavailable'))return translate('P-value unavailable');
 return pValueText(value);
}
/** Prioritize the estimand and interval in a compact saved summary; df/SE/t remain in its context. */
export function widgetMetrics(result:AnalysisResult){if(!result.mean_inference)return result.metrics;const order=['Mean effect','CI lower','CI upper','p-value'];return order.flatMap(label=>result.metrics.filter(metric=>metric.label===label));}

/** Legacy predictive artifacts share their recorded evaluation without changing saved result keys. */
export function defaultPredictiveContext(result:AnalysisResult){
 if(result.diagnostic_key||!['regression','regression_compare','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','logistic_classification','random_forest_classification','gradient_boosting_classification'].includes(result.method))return null;
 const evaluation=result.evaluation,label=evaluation?.evaluation_kind==='holdout'?'Holdout evaluation':evaluation?.evaluation_kind==='training'?'Training-data evaluation':evaluation?.evaluation_kind==='fitted_without_validation'?'Fitted without validation':'Evaluation evidence not recorded';
 return {label,rows:evaluation?.test_rows};
}

/** Stored PCA metric labels remain stable; only their displayed statistical meaning is localized. */
export function analysisMetricLabel<T>(method:string,label:string,translate:(key:string)=>string,format:(key:string,values:string[])=>T):string|T {
 const component=method==='pca'?label.match(/^PC(\d+) 설명 분산$/):null;
 return component?format('PC{0} explained variance ratio',[component[1]]):translate(label);
}
