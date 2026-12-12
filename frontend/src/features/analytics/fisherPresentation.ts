import type {AnalysisResult} from '../../types';
import {pValueText} from './analysisPresentation';
export function fisherEvidence(result:AnalysisResult):Record<string,unknown>{
 return result.method==='fisher_exact'?{...result.inference,...(result.tables?.find(table=>table.title==='Metrics')?.rows?.[0]||{})}:{};
}
export function fisherCohort(result:AnalysisResult){
 const row=fisherEvidence(result),selected=result.used_rows??result.automatic_selection?.selected_rows??row.N??row.selected_rows,eligible=result.automatic_selection?.eligible_rows??row.eligible_rows;
 return typeof selected==='number'&&Number.isFinite(selected)&&typeof eligible==='number'&&Number.isFinite(eligible)?{selected,eligible}:null;
}
export function inferenceValue(value:unknown,status:unknown,format:(value:unknown)=>string,translate:(key:string)=>string){
 switch(status){
  case 'infinite':case 'unbounded':return '∞';
  case 'underflow':return translate('Below numerical precision');
  case 'unavailable_budget':return translate('Not computed · component budget');
  case 'unavailable_timeout':return translate('Not completed · time limit');
  case 'unavailable_error':return translate('Unavailable · solver error');
  case 'unavailable_selected_levels':return translate('Unavailable · sampled level missing');
  default:return value==null?translate('Unavailable'):format(value);
 }
}
export function fisherMetricText(result:AnalysisResult,metric:{label:string;value:number|null},format:(value:unknown)=>string,translate:(key:string)=>string):string|null{
 if(result.method!=='fisher_exact')return null;
 const row=fisherEvidence(result),label=metric.label.toLowerCase();
 if(label==='p-value (exact two-sided)'||label==='p-value')return inferenceValue(row.p_value??metric.value,row.p_status,value=>pValueText(value)??format(value),translate);
 if(label.includes('odds ratio'))return inferenceValue(row.conditional_odds_ratio??metric.value,row.odds_ratio_status,format,translate);
 return null;
}
export function confidenceOptions(current:number|undefined){
 const value=current??.95;
 return [...new Set([.9,.95,.99,...(Number.isFinite(value)&&value>=.5&&value<=.999?[value]:[])])].sort((a,b)=>a-b).map(level=>({value:String(level),label:`${Number((level*100).toFixed(3))}%`}));
}
export function fisherLimitedMetric(result:AnalysisResult,metric:{label:string}){
 if(result.method!=='fisher_exact')return false;
 const row=fisherEvidence(result),label=metric.label.toLowerCase();
 const status=label.includes('p-value')?row.p_status:label.includes('odds ratio')?row.odds_ratio_status:null;
 return typeof status==='string'&&(status==='underflow'||status.startsWith('unavailable_'));
}
