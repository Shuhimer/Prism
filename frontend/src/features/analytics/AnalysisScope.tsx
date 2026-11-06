import {SelectField} from '../../components';
import {t,tx} from '../../i18n';
import {number} from '../../api';
import type {AnalysisConfig} from '../../types';
export type ExecutionScope={source_limit:number|null;valid_limit:number|null;sample_limit:number;sampling:boolean;streamed:boolean;tuning_limit:number|null};
export function AnalysisScope({config,scope,rows,change}:{config:AnalysisConfig;scope?:ExecutionScope;rows:number;change:(value:Partial<AnalysisConfig>)=>void}){
 const sample=config.execution_mode==='sample';
 return <div className="analysis-execution-scope">
  <SelectField label={t('처리 범위')} value={config.execution_mode||'exact'} onChange={value=>change({execution_mode:value as 'exact'|'sample',sample_size:Math.min(config.sample_size||50000,scope?.sample_limit||100000)})} options={[{value:'exact',label:t(config.method==='ruptures'&&config.change_points?.overflow!=='error'?'Latest ordered rows · server processing':'전체 데이터 · 백엔드 처리')},...((config.method==='ruptures'||scope?.sampling===false)?[]:[{value:'sample',label:t('Explicit sample analysis')}])]} />
  {sample&&<label className="field"><span>{tx('Sample rows (maximum {0})',[number(scope?.sample_limit||100000)])}</span><input type="number" min={5} max={scope?.sample_limit||100000} value={config.sample_size??50000} onChange={e=>change({sample_size:Number(e.target.value)})}/></label>}
  {scope&&<div className="small-note" role="note">
   {config.method==='ruptures'&&config.change_points?.overflow!=='error'?<p>{tx('Latest ordered window: up to {0} of {1} rows. Results describe this window only.',[Math.min(config.change_points?.window_rows||scope.valid_limit||20000,scope.valid_limit||20000,rows),number(rows)])}</p>:<p>{tx('Dataset: {0} rows.',[number(rows)])} {scope.streamed?t('Whole-data execution uses server aggregation or batch processing.'):tx('Whole-data loading: up to {0} source rows; analysis: up to {1} valid rows.',[number(scope.source_limit),number(scope.valid_limit)])}</p>}
   {scope.sampling?<p>{sample?tx('Random sample: up to {0} of {1} rows, without replacement (seed 42). Missing/nonfinite values are excluded after sampling; results describe the sample.',[number(Math.min(rows,config.sample_size||scope.sample_limit)),number(rows)]):tx('For larger datasets, select explicit sampling (up to {0} rows). Sampling is never enabled silently.',[number(scope.sample_limit)])}</p>:<p>{t(config.method==='ruptures'?'The latest contiguous ordered rows are analyzed without random sampling. Missing observations inside the window are not silently removed.':'Random sampling is disabled for ordered and survival analyses. Prepare a smaller contiguous time window or a scientifically defined cohort; arbitrary downsampling may bias results.')}</p>}
   {scope.tuning_limit&&<p>{tx('Automatic parameter search: at most {0} observations.',[number(scope.tuning_limit)])}</p>}
   {config.method==='normality'&&<p>{t('Normality: each selected numeric feature independently, 3–10,000 valid values per feature. Shapiro–Wilk p-values above 5,000 may be inaccurate; use Q–Q plots as well. To stay within the p-value accuracy guidance, sample at most 5,000 rows.')}</p>}
   {config.method==='ecdf'&&<p>{t('ECDF plots at most 5,000 distinct values. A sample of up to 5,000 rows avoids exceeding this plotting limit.')}</p>}
  </div>}
 </div>;
}
