import type {ReactNode} from 'react';
import type {AnalysisResult,Cell,ResultTable} from '../../types';
import {t} from '../../i18n';
import {diagnosticNumber} from './diagnosticPresentation';
import {intervalNumber} from './bootstrapPresentation';
import {pValueText} from './analysisPresentation';
const fields:Record<string,string>={'Mean effect':'estimate','CI lower':'ci_lower','CI upper':'ci_upper','Standard error':'standard_error',df:'df',t:'statistic','p-value':'p_value'};
export function inferenceMetricText(result:AnalysisResult,metric:{label:string;value:number|null}){
 const r=result.mean_inference||result.hotelling,key=result.mean_inference?fields[metric.label]:({'Hotelling T²':'statistic',F:'f_statistic','p-value':'p_value'} as Record<string,string>)[metric.label];if(!r||!key)return null;const value=r[key],status=r[`${key}_status`],text=r[`${key}_text`];
 if(status==='overflow'||status==='underflow')return `${text??'—'} · ${t(status==='overflow'?'Exceeds numeric range':'Below numerical precision')}`;
 if(typeof status==='string'&&status.startsWith('unavailable'))return t('Unavailable');
 if(key==='p_value')return pValueText(value)??diagnosticNumber(value);
 return result.mean_inference&&['estimate','ci_lower','ci_upper'].includes(key)?intervalNumber(value,r.ci_lower,r.ci_upper):diagnosticNumber(value);
}
export function InferenceEvidence({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const r=result.mean_inference,h=result.hotelling;if(!r&&!h)return null;
 const first=r?.first_group??r?.first_feature,second=r?.second_group??r?.second_feature;
 return <div className="analysis-compact-receipt" data-inference-evidence={r?'mean':'hotelling'} role="note"><div className="compact-receipt-line"><span>{r?<>{Number((Number(r.confidence_level)*100).toPrecision(6))}% · {t('Pointwise mean interval')}{r.direction==='first_minus_second'?` · ${first!=null&&second!=null?`${String(first)} − ${String(second)}`:t('First − second')}`:''} · N={String(r.n_first??'—')}{r.n_second!=null?`/${r.n_second}`:''}</>:<>{t('Multivariate reference')} · N={String(h?.n??'—')} · p={String(h?.p??'—')} · {t('Covariance condition')}: {t(h?.condition_status==='ill_conditioned'?'Ill-conditioned':h?.condition_status==='full_rank'?'Full rank':'Unknown')}</>}</span><details className="compact-receipt-details"><summary>{t('Analysis context')}</summary>{r&&<p>{t('Standard error')}: {String(r.standard_error_text??'—')} · df={String(r.df_text??'—')} · t={String(r.statistic_text??'—')}</p>}{context}</details></div>{r?.interval_status==='degenerate_empirical'&&<strong>{t('Degenerate empirical interval; this does not establish zero population uncertainty.')}</strong>}{r&&typeof r.test_status==='string'&&r.test_status.startsWith('unavailable')&&<strong>{t('Mean test unavailable')}{r.test_status==='unavailable_zero_variance'?` · ${t('No observed variation')}`:''}</strong>}{h?.test_status==='unavailable_ill_conditioned'&&<strong>{t('Inference unavailable for ill-conditioned covariance; descriptive differences are retained.')}</strong>}</div>;
}
const headers:Record<string,string>={df:'df',estimate:'Mean effect',ci_lower:'CI lower',ci_upper:'CI upper',standard_error:'Standard error',confidence_level:'Confidence level',p_value:'p-value',statistic:'t',first_group:'First group',second_group:'Second group',first_feature:'First measurement (A)',second_feature:'Second measurement (B)',feature:'Feature',reference_mean:'Reference mean',reference_mean_text:'Reference mean text',difference:'Mean difference',mean:'Mean',n_first:'First group observations',n_second:'Second group observations',condition_number:'Condition number',condition_status:'Covariance condition',test_status:'Test availability',interval_status:'Interval status',direction:'Effect direction',estimand:'Estimand',null_mean:'Mean under the null',null_source:'Reference mean source',coverage:'Coverage',reference_mean_status:'Numeric status'};
export function inferenceTable(table:ResultTable):ResultTable{const name=(key:string)=>headers[key]||(/_(status|text)$/.test(key)?`${t(headers[key.replace(/_(status|text)$/,'')]||'Value')} · ${t(key.endsWith('_status')?'Numeric status':'Value text')}`:key);return {...table,columns:table.columns.map(name),rows:table.rows.map(row=>({...row,...Object.fromEntries(table.columns.map(key=>[name(key),key.endsWith('_status')?t(row[key]==null?'Unavailable':row[key]==='finite'?'Finite value':row[key]==='overflow'?'Exceeds numeric range':row[key]==='underflow'?'Below numerical precision':row[key]==='computed'?'Test available':row[key]==='degenerate_empirical'?'Degenerate empirical interval':row[key]==='full_rank'?'Full rank':row[key]==='ill_conditioned'?'Ill-conditioned':String(row[key]).startsWith('unavailable')?'Unavailable':String(row[key])):row[key]??null]))}))};}
export function inferenceCellText(column:string,value:Cell,row:Record<string,Cell>){
 const key=Object.keys(headers).find(key=>headers[key]===column)||column,status=row[`${key}_status`],text=row[`${key}_text`];
 if(status==='overflow'||status==='underflow')return `${text??'—'} · ${t(status==='overflow'?'Exceeds numeric range':'Below numerical precision')}`;
 if(typeof status==='string'&&status.startsWith('unavailable')&&value==null)return t('Unavailable');
 if(['estimate','ci_lower','ci_upper','difference','mean','reference_mean'].includes(key)&&typeof value==='number')return intervalNumber(value,row.ci_lower,row.ci_upper);
 if(column==='Effect direction'&&value==='first_minus_second')return t('First − second');
 if(column==='Coverage'&&value==='pointwise')return t('Pointwise intervals, not simultaneous coverage');
 return undefined;
}
