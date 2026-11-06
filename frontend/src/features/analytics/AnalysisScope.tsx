import {SelectField} from '../../components';
import {t,tx} from '../../i18n';
import {number} from '../../api';
import type {AnalysisConfig} from '../../types';
export type ExecutionScope={source_limit:number|null;valid_limit:number|null;sample_limit:number;sampling:boolean;streamed:boolean;tuning_limit:number|null};
export function AnalysisScope({config,scope,rows,change,disabled=false}:{disabled?:boolean;config:AnalysisConfig;scope?:ExecutionScope;rows:number;change:(value:Partial<AnalysisConfig>)=>void}){
 const ruptures=config.method==='ruptures',ordered=['autoregression','cusum','pettitt'].includes(config.method);
 const mode=ruptures&&config.execution_mode==='auto'?'exact':config.execution_mode||'auto';
 const automatic=mode==='auto',sample=mode==='sample',latest=mode==='latest';
 const limit=ordered?Math.min(scope?.valid_limit||100000,scope?.tuning_limit||100000):scope?.sample_limit||100000;
 const options=[...(!ruptures?[{value:'auto',label:t('Automatic · method-aware scope')}]:[]),{value:'exact',label:t(ruptures&&config.change_points?.overflow!=='error'?'Latest ordered rows · server processing':'All rows · stop above the method limit')},...(!ruptures&&ordered?[{value:'latest',label:t('Latest ordered rows')}]:[]),...(scope?.sampling===false||ruptures?[]:[{value:'sample',label:t('Explicit sample analysis')}])];
 return <div className="analysis-execution-scope">
  <SelectField disabled={disabled} label={t('처리 범위')} value={mode} onChange={value=>change({execution_mode:value as AnalysisConfig['execution_mode'],sample_size:Math.min(config.sample_size||50000,limit)})} options={options}/>
  {(sample||latest||automatic&&!scope?.streamed)&&!ruptures&&<label className="field"><span>{t(automatic?'Maximum rows when adaptation is needed':latest?'Latest rows to analyze':'Sample rows')}</span><input disabled={disabled} type="number" aria-label={t(automatic?'Maximum rows when adaptation is needed':latest?'Latest rows to analyze':'Sample rows')} min={5} max={limit} value={Math.min(config.sample_size??50000,limit)} onChange={e=>change({sample_size:Number(e.target.value)})}/><small>{tx('Applied at the method budget, up to {0} rows.',[number(limit)])}</small></label>}
  {scope&&<div className="small-note" role="note">
   {automatic?<p>{t(scope.streamed?'Whole-data aggregation or batch processing is retained; no random sample is required.':ordered?'Above the method budget, the latest contiguous time/order window is analyzed. Random sampling is disabled.':['kaplan_meier','cox_ph'].includes(config.method)?'Above the budget, complete subject rows are sampled uniformly, keeping duration and censoring together. Results describe the sampled cohort.':['ttest','anova','mannwhitney','kruskal','levene','logistic_classification','random_forest_classification','gradient_boosting_classification'].includes(config.method)?'Above the budget, complete rows are sampled within groups/classes. Results and class proportions describe the selected sample.':'Above the budget, complete observation rows are sampled reproducibly. Paired and multivariate columns remain together. Results describe the sample.')}</p>:ruptures&&config.change_points?.overflow!=='error'?<p>{tx('Latest ordered window: up to {0} of {1} rows. Results describe this window only.',[Math.min(config.change_points?.window_rows||scope.valid_limit||20000,scope.valid_limit||20000,rows),number(rows)])}</p>:<p>{tx('Dataset: {0} rows.',[number(rows)])} {scope.streamed?t('Whole-data execution uses server aggregation or batch processing.'):tx('Whole-data loading: up to {0} source rows; analysis: up to {1} valid rows.',[number(scope.source_limit),number(scope.valid_limit)])}</p>}
   {sample&&<p>{t('Random sampling keeps whole observation rows and is never applied separately to paired columns.')}</p>}
   {latest&&<p>{t('Select unique, complete time/order keys. Observation steps restart within the selected window.')}</p>}
   {config.method==='normality'&&<p>{t('Normality: each selected numeric feature independently, 3–10,000 valid values per feature. Shapiro–Wilk p-values above 5,000 may be inaccurate; use Q–Q plots as well. To stay within the p-value accuracy guidance, sample at most 5,000 rows.')}</p>}
   {config.method==='ecdf'&&<p>{t('ECDF plots at most 5,000 distinct values. A sample of up to 5,000 rows avoids exceeding this plotting limit.')}</p>}
  </div>}
 </div>;
}
