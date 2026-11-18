import '../inputs/featureSelector.css';
import {recommendedSelection} from './recommendationSelection';
import './featureRecommendations.css';
import {useEffect,useRef,useState} from 'react';
import {ChevronLeft,ChevronRight,Sparkles} from 'lucide-react';
import {api,post,number} from '../../api';
import {t,tx} from '../../i18n';
import type {AnalysisConfig} from '../../types';

type Candidate={column:string;dtype:string;eligible:boolean;score:number;count:number;joint_count:number;unique_count:number;unique_approximate?:boolean;std:number|null;coverage:number;reasons:string[]};
type Recommendation={minimum_valid_rows?:number;configured_window_rows?:number|null;selected:string[];candidates:Candidate[];rows:number;warnings:string[];minimum_features:number;maximum_features:number;basis:string};
const reasons:Record<string,string>={complete_constraint_rows_required:'Every constraint row must be complete',constraint_row_limit:'Constraint row limit exceeded',constraint_scale_required:'Rescale constraint coefficients to the supported range',positive_state_type_mismatch:'State type differs from the selected positive state',nonnegative_required:'Nonnegative values required',positive_values_required:'Strictly positive values required',configured_window_too_small:'Configured fitting window is too short',scalar_category_required:'Scalar category type required',category_limit:'Too many categories for this method',complete_ordered_values_required:'Complete finite ordered observations required',sample_too_small:'Configured sample is too small',insufficient_support:'Below minimum item support',numeric_required:'Numeric type required',role_column:'Used as target, group, order or event',insufficient_valid_values:'Too few valid values',no_variation:'No variation',binary_required:'Requires 0/1 indicators',constant:'Constant column',missing_values:'Missing or non-finite values',usable_spread:'Usable spread',identifier_like:'Possible identifier (lower priority)',binary_values:'Binary values',duration_only:'Kaplan–Meier uses the duration column'};
export function FeatureRecommendations({datasetId,config,disabled,onSelect}:{datasetId:string;config:AnalysisConfig;disabled:boolean;onSelect:(names:string[])=>void}){
 const [result,setResult]=useState<Recommendation|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[query,setQuery]=useState(''),[page,setPage]=useState(0);
 const [keepCurrent,setKeepCurrent]=useState(false),[count,setCount]=useState<number|null>(null),[previous,setPrevious]=useState<string[]|null>(null);
 const currentFeatures=useRef(config.features);currentFeatures.current=config.features;
 function apply(value:Recommendation,amount?:number){
  const next=recommendedSelection(value.selected,currentFeatures.current,value.minimum_features,value.maximum_features,keepCurrent,amount);
  if(!next){setError(t('Too few suitable columns. The previous selection was retained.'));return;}
  setError('');
  if(next.length===currentFeatures.current.length&&next.every((name,index)=>name===currentFeatures.current[index]))return;
  setPrevious([...currentFeatures.current]);onSelect(next);
 }
 const pending=useRef<AbortController|null>(null);
 useEffect(()=>()=>pending.current?.abort(),[]);
 async function recommend(){
  const controller=new AbortController();pending.current?.abort();pending.current=controller;setBusy(true);setError('');
  try{
   const value=await api<Recommendation>(`/datasets/${datasetId}/analysis/candidates`,{...post({...config,features:['mcnemar','binomial_test','chi_square_gof'].includes(config.method)?config.features:[]}),signal:controller.signal});
   if(controller.signal.aborted)return;
   if(!value?.candidates)throw Error(t('Candidate assessment failed.'));
   setResult(value);setPage(0);setCount(value.selected.length);
   apply(value);
  }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:t('Candidate assessment failed.'));}
  finally{if(!controller.signal.aborted)setBusy(false);}
 }
 const filtered=result?.candidates.filter(c=>c.column.toLocaleLowerCase().includes(query.toLocaleLowerCase()))||[];
 const pages=Math.max(1,Math.ceil(filtered.length/5)),current=Math.min(page,pages-1);
 return <div className="feature-recommendation">
  <div className="recommendation-actions"><button type="button" className="text-button feature-auto-select" disabled={disabled||busy} onClick={recommend}><Sparkles size={14} aria-hidden="true"/>{t(busy?'Assessing all columns…':'Auto select')}</button>{previous&&<button type="button" className="text-button" disabled={disabled||busy} onClick={()=>{onSelect(previous);setPrevious(null);}}>{t('Undo selection')}</button>}</div>
  <label className="recommendation-keep"><input type="checkbox" checked={keepCurrent} disabled={disabled||busy} onChange={event=>setKeepCurrent(event.target.checked)}/>{t('Keep selected columns')}</label>
  {busy&&<button type="button" className="text-button" onClick={()=>{pending.current?.abort();setBusy(false);}}>{t('취소')}</button>}
  {error&&<p role="alert" className="small-note">{error}</p>}
  {result&&<><p role="status" className="small-note">{tx('Assessed {0} columns · recommended {1}',[result.candidates.length,result.selected.length])}</p>
   {result.selected.length>result.minimum_features&&<div className="recommendation-count"><label>{t('Top ranked columns')}<input type="number" aria-label={t('Top ranked columns')} min={Math.max(1,result.minimum_features)} max={result.selected.length} value={count??''} disabled={disabled||busy} onChange={event=>setCount(event.target.value===''?null:Number(event.target.value))}/></label><button type="button" className="text-button" disabled={disabled||busy||count==null||!Number.isInteger(count)||count<Math.max(1,result.minimum_features)||count>result.selected.length} onClick={()=>apply(result,count??undefined)}>{t('Apply selection')}</button></div>}
   <details><summary>{t('Recommendation evidence')}</summary><p className="small-note">{t(result.basis)}</p>{typeof result.minimum_valid_rows==='number'&&result.minimum_valid_rows>0&&<p className="small-note">{tx('Recommendation screening minimum at these settings: {0} valid observations.',[number(result.minimum_valid_rows)])}{result.configured_window_rows!=null&&' '+tx('Configured fitting window: {0} rows.',[number(result.configured_window_rows)])}</p>}{result.warnings.map(w=><p className="small-note" key={w}>{t(w)}</p>)}
    <label className="field"><span>{t('Search assessed columns')}</span><input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label>
    <ul className="feature-evidence">{filtered.slice(current*5,(current+1)*5).map(c=><li key={c.column}><strong>{c.column}</strong><span>{t(result.selected.includes(c.column)?'Recommended':c.eligible?'Candidate':'Excluded')} · {c.dtype} · {tx('Score {0}',[number(c.score)])}</span><span>{tx('Finite {0} · with role columns {1} · distinct {2} · std {3}',[number(c.count),number(c.joint_count),`${c.unique_approximate?'≈':''}${number(c.unique_count)}`,number(c.std)])}</span><small>{c.reasons.map(reason=>t(reasons[reason]||reason)).join(' · ')}</small></li>)}</ul>
    <div className="feature-pagination"><span>{current+1} / {pages}</span><div><button type="button" className="icon-button" disabled={current===0} aria-label={t('Previous columns')} onClick={()=>setPage(current-1)}><ChevronLeft size={16}/></button><button type="button" className="icon-button" disabled={current===pages-1} aria-label={t('Next columns')} onClick={()=>setPage(current+1)}><ChevronRight size={16}/></button></div></div>
   </details></>}
 </div>;
}
