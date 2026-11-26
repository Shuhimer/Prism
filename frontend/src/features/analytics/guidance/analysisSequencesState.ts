import type {AnalysisConfig,AnalysisMethod} from '../../../types';

export type WorkflowKind='descriptive'|'comparison'|'time';
export type ComparisonDesign='two_groups'|'many_groups'|'paired';
export type AnalysisSequence={kind:WorkflowKind;design?:ComparisonDesign;step:0|1;features?:string[];group?:string;order_column?:string;order_columns?:string[]};
export function sequenceMethod(sequence:AnalysisSequence):AnalysisMethod {
 if(sequence.kind==='descriptive')return sequence.step===0?'descriptive':'normality';
 if(sequence.kind==='time')return sequence.step===0?'seasonal_decompose':'autoregression';
 return sequence.step===0?'descriptive':sequence.design==='paired'?'paired_t':sequence.design==='many_groups'?'anova':'ttest';
}
export function nextSequence(sequence:AnalysisSequence,config:AnalysisConfig):AnalysisSequence {
 return {...sequence,step:1,features:[...config.features],group:config.group,order_column:config.order_column,order_columns:config.order_columns?[...config.order_columns]:undefined};
}
