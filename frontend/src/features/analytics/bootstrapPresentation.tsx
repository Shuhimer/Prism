import type {ReactNode} from 'react';
import type {AnalysisResult,BootstrapInterval,Cell,ResultTable} from '../../types';
import {t} from '../../i18n';
export function intervalNumber(value:unknown,lower?:unknown,upper?:unknown):string {
 if(typeof value!=='number'||!Number.isFinite(value))return '—';
 const width=typeof lower==='number'&&typeof upper==='number'?Math.abs(upper-lower):0,scale=Math.max(Math.abs(Number(lower)||0),Math.abs(Number(upper)||0),Math.abs(value));
 const digits=width>0&&scale>0?Math.min(17,Math.max(6,Math.ceil(Math.log10(scale/width))+3)):Math.max(6,17);
 if(value!==0&&(Math.abs(value)>=1e9||Math.abs(value)<1e-6))return value.toExponential(digits-1).replace(/(\.\d*?[1-9])0+e/,'$1e').replace(/\.0+e/,'e');
 return Number(value.toPrecision(digits)).toString();
}
export function bootstrapMetricText(result:AnalysisResult,metric:{label:string;value:number|null}){
 if(result.method!=='bootstrap_mean_ci')return null;
 const receipt=result.bootstrap_interval,key=metric.label==='CI lower'?'lower':metric.label==='CI upper'?'upper':'estimate';
 if(receipt){const status=receipt[`${key}_status`],text=receipt[`${key}_text`];if(status&&status!=='finite')return `${text||'—'} · ${t(status==='overflow'?'Exceeds numeric range':'Below numerical precision')}`;return intervalNumber(receipt[key],receipt.lower,receipt.upper);}
 return intervalNumber(metric.value);
}
const headers:Record<string,string>={source_rows:'Source rows',eligible_rows:'Eligible rows',selected_rows:'Selected rows',excluded_invalid_rows:'Excluded rows',feature:'Feature',estimate:'Mean estimate',lower:'CI lower',upper:'CI upper',estimate_status:'Estimate status',lower_status:'Lower limit status',upper_status:'Upper limit status',estimate_text:'Mean text',lower_text:'Lower limit text',upper_text:'Upper limit text',confidence_level:'Confidence level',resamples:'Bootstrap resamples',method:'Interval method',resampling_seed:'Resampling seed',cohort_sampling_seed:'Cohort sampling seed',tail_replicates:'Tail replicates',low_tail_resolution:'Low tail resolution',constant:'Constant observations',assumption_status:'Independence assumption',observation_unit:'Observation unit',coverage:'Coverage',quantile_method:'Quantile method'};
export function bootstrapTablePresentation(table:ResultTable):ResultTable{return {...table,columns:table.columns.map(key=>headers[key]||key),rows:table.rows.map(row=>({...row,...Object.fromEntries(table.columns.map(key=>[headers[key]||key,row[key]??null]))}))};}
export function bootstrapCellText(column:string,value:Cell,row:Record<string,Cell>){
 const key=({'Mean estimate':'estimate','CI lower':'lower','CI upper':'upper'} as Record<string,string>)[column];if(key){const status=row[`${key}_status`];if(status&&status!=='finite')return `${row[`${key}_text`]||'—'} · ${t(status==='overflow'?'Exceeds numeric range':'Below numerical precision')}`;return intervalNumber(value,row.lower,row.upper);}
 if(column==='Independence assumption')return t(value==='declared_independent'?'Independent observations':'Independence is not declared; ordinary bootstrap assumes independent rows.');
 if(column==='Observation unit')return t(({unknown:'Design not specified',independent:'Independent observations',time:'Time-dependent observations',grouped:'Grouped or repeated observations'} as Record<string,string>)[String(value)]||String(value));
 if(column==='Coverage')return value==='pointwise'?t('Pointwise intervals, not simultaneous coverage'):undefined;
 if(column==='Interval method')return t(value==='basic'?'Basic':'Percentile');
 if(['Estimate status','Lower limit status','Upper limit status'].includes(column))return value==='finite'?t('Finite value'):value==='overflow'?t('Exceeds numeric range'):value==='underflow'?t('Below numerical precision'):'—';
 return undefined;
}
export function BootstrapReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 if(result.method!=='bootstrap_mean_ci')return null;const r=result.bootstrap_interval,f=result.interval_family,familyUnknown=!r&&result.column_results?.some(entry=>entry.result?.bootstrap_interval?.assumption_status==='unverified_assumptions');
 return <div className="small-note" data-bootstrap-receipt="true">{r&&<><p>{r.eligible_rows!=null&&r.selected_rows<r.eligible_rows?`${t('Sampled result')} · `:''}{t('Pointwise mean interval')} · {Number((r.confidence_level*100).toPrecision(6))}% · {t(r.method==='basic'?'Basic':'Percentile')} · N={r.selected_rows}{r.eligible_rows!=null&&r.selected_rows<r.eligible_rows?`/${r.eligible_rows}`:''} · R={r.resamples}</p>{r.assumption_status==='unverified_assumptions'&&<p role="note">{t('Independence is not declared; ordinary bootstrap assumes independent rows.')}</p>}{r.constant&&<p role="note">{t('Constant observations produce a degenerate empirical interval; this does not establish zero population uncertainty.')}</p>}{r.low_tail_resolution&&<p role="note">{t('Low tail resolution')} · {r.tail_replicates}</p>}</>}{familyUnknown&&<p role="note">{t('Independence is not declared; ordinary bootstrap assumes independent rows.')}</p>}{f&&<p>{t('Pointwise intervals, not simultaneous coverage')} · {f.successful_intervals}/{f.requested_intervals} · {t('Failed')}: {f.failed_intervals}</p>}{(r||context)&&<details><summary>{t('Analysis context')}</summary>{r&&<p>{t('Source rows')}: {r.source_rows} · {t('Eligible rows')}: {r.eligible_rows??'—'} · {t('Selected rows')}: {r.selected_rows}<br/>{t('Resampling seed')}: {r.resampling_seed} · {t('Cohort sampling seed')}: {r.cohort_sampling_seed}</p>}{context}</details>}</div>;
}
export function BootstrapPreflight({value,checks}:{value?:unknown;checks?:unknown}){
 const entries=Array.isArray(checks)?checks:[{cohort_validation:value}];
 return <div data-bootstrap-preflight="true">{entries.map((entry,index)=>{if(!entry||typeof entry!=='object')return null;const check=entry as Record<string,unknown>,v=(check.cohort_validation||{}) as Record<string,unknown>,selection=(check.automatic_selection||{}) as Record<string,unknown>,b=(check.resource_budget||v.resource_budget) as Record<string,unknown>|undefined;return <p className="small-note" key={index}>{typeof check.column==='string'&&<strong>{check.column} · </strong>}{t('Selected rows')}: {String(selection.selected_rows??v.selected_rows??'—')} · {t('Eligible rows')}: {String(selection.eligible_rows??v.eligible_rows??'—')}{b&&<> · {t('Joint resampling budget')}: {String(b.estimated_family_work_units??'—')}/{String(b.work_units_limit??'—')} · F={String(b.family_size??'—')}</>}</p>;})}</div>;
}
