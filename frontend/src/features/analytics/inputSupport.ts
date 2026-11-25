import type { Cell } from '../../types';
export type JointSupport = {
  status: 'outside' | 'within_summary' | 'unknown'; reason?: string;
  training_rows?: number; feature_count?: number; rank?: number;
  distance?: number; reference_radius?: number;
};
export const jointSupportNote = 'Joint-input distance is a training-summary diagnostic, not prediction confidence, a probability or a causal effect. Nonlinear and multimodal gaps may be missed.';
const reasons: Record<string,string> = {
  high_dimension: 'Too many predictors for this diagnostic',
  insufficient_training_rows: 'Too few training rows',
  invalid_moments: 'Training summary is unusable',
  not_recorded: 'Training summary not recorded',
  invalid_input: 'Invalid input for joint diagnostics',
  numerical_overflow: 'Joint diagnostic could not be computed',
  constant_feature_changed: 'A constant training predictor changed',
  outside_training_subspace: 'Input breaks the observed predictor relationship',
  outside_reference_radius: 'Input exceeds the reference radius',
  rank_deficient: 'Dependent predictors prevent a full joint assessment',
  inside_reference_radius: 'Inside the reference radius; plausibility is not guaranteed',
};
export function supportLabel(status?: string) {
  return status==='outside' ? 'Outside joint-input summary' : status==='within_summary' ? 'Within joint-input summary' : 'Joint-input support unknown';
}
export function supportReason(reason?: string) { return reasons[reason||''] || reasons.not_recorded; }
export function supportFields(value?: JointSupport) {
  return {support_status:value?.status||'unknown',support_reason:value?.reason||'not_recorded',support_distance:value?.distance??null};
}
export function supportTable(table:{title?:string;columns:string[];rows:Record<string,Cell|undefined>[]},translate:(key:string)=>string) {
  if(table.title==='Mutual information feature scores'){
    const headers:Record<string,string>={feature:'Predictor column',mutual_information:'Mutual information',eligible_rows:'Eligible rows',fitted_rows:'Fitted rows',status:'Status'};
    const name=(key:string)=>translate(headers[key]||key);
    return {columns:table.columns.map(name),rows:table.rows.map(row=>Object.fromEntries(table.columns.map(key=>[
      name(key),key==='status'&&typeof row[key]==='string'?translate(String(row[key])):row[key]??null,
    ])))};
  }
  if(table.title==='Variance inflation factors (VIF)'){
    const headers:Record<string,string>={predictor:'Predictor column',vif:'VIF',vif_status:'Status'};
    const statuses:Record<string,string>={finite:'Finite',unbounded:'Unbounded (linear dependence)',constant:'Undefined (constant predictor)'};
    const name=(key:string)=>translate(headers[key]||key);
    return {columns:table.columns.map(name),rows:table.rows.map(row=>Object.fromEntries(table.columns.map(key=>[
      name(key),key==='vif_status'?translate(statuses[String(row[key])]||String(row[key]??'')):row[key]??null,
    ])))};
  }
  if(['Change-point boundaries','Segment summaries'].includes(table.title||'')){
    const labels:Record<string,string>={last_before_step:'Before boundary (step)',first_after_step:'After boundary (step)',last_before_key:'Before boundary (order key)',first_after_key:'After boundary (order key)',segment:'Segment',column:'Measured column',start_step:'Start step',end_step:'End step',rows:'Segment rows',mean:'Segment mean',std:'Segment standard deviation (population)'};
    const name=(key:string)=>translate(labels[key]||key);
    return {columns:table.columns.map(name),rows:table.rows.map(row=>Object.fromEntries(Object.entries(row).map(([key,value])=>[name(key),value??null])))};
  }
  if (!['Scenario prediction','Prediction sensitivity','Two-predictor response grid'].includes(table.title||'') || !table.columns.includes('support_status')) return {columns:table.columns,rows:table.rows.map(row=>Object.fromEntries(Object.entries(row).map(([key,value])=>[key,value??null])))};
  const names:Record<string,string>={support_status:translate('Input combination'),support_reason:translate('Diagnostic reason'),support_distance:translate('Joint distance')};
  return {columns:table.columns.map(key=>names[key]||key),rows:table.rows.map(row=>Object.fromEntries(Object.entries(row).map(([key,value])=>[
    names[key]||key,key==='support_status'?translate(supportLabel(String(value))):key==='support_reason'?translate(supportReason(String(value))):value??null,
  ])))};
}
