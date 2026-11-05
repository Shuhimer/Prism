import {useEffect,useRef,useState} from 'react';
import {ChevronLeft,ChevronRight,Sparkles} from 'lucide-react';
import {api,post,number} from '../../api';
import {t,tx} from '../../i18n';
import type {AnalysisConfig} from '../../types';

type Candidate={column:string;dtype:string;eligible:boolean;score:number;count:number;joint_count:number;unique_count:number;unique_approximate?:boolean;std:number|null;coverage:number;reasons:string[]};
type Recommendation={selected:string[];candidates:Candidate[];rows:number;warnings:string[];minimum_features:number;maximum_features:number;basis:string};
const reasons:Record<string,string>={sample_too_small:'Configured sample is too small',insufficient_support:'Below minimum item support',numeric_required:'Numeric type required',role_column:'Used as target, group, order or event',insufficient_valid_values:'Too few valid values',no_variation:'No variation',binary_required:'Requires 0/1 indicators',constant:'Constant column',missing_values:'Missing or non-finite values',usable_spread:'Usable spread',identifier_like:'Possible identifier (lower priority)',binary_values:'Binary values',duration_only:'Kaplan–Meier uses the duration column'};
export function FeatureRecommendations({datasetId,config,disabled,onSelect}:{datasetId:string;config:AnalysisConfig;disabled:boolean;onSelect:(names:string[])=>void}){
 const [result,setResult]=useState<Recommendation|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[query,setQuery]=useState(''),[page,setPage]=useState(0);
 const pending=useRef<AbortController|null>(null);
 useEffect(()=>()=>pending.current?.abort(),[]);
 async function recommend(){
  const controller=new AbortController();pending.current?.abort();pending.current=controller;setBusy(true);setError('');
  try{
   const value=await api<Recommendation>(`/datasets/${datasetId}/analysis/candidates`,{...post({...config,features:[]}),signal:controller.signal});
   if(controller.signal.aborted)return;
   if(!value?.candidates)throw Error(t('Candidate assessment failed.'));
   setResult(value);setPage(0);
   if(value.selected.length>=value.minimum_features)onSelect(value.selected);
   else setError(t('Too few suitable columns. The previous selection was retained.'));
  }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:t('Candidate assessment failed.'));}
  finally{if(!controller.signal.aborted)setBusy(false);}
 }
 const filtered=result?.candidates.filter(c=>c.column.toLocaleLowerCase().includes(query.toLocaleLowerCase()))||[];
 const pages=Math.max(1,Math.ceil(filtered.length/5)),current=Math.min(page,pages-1);
 return <details className="feature-recommendation"><summary><Sparkles size={14}/>{t('Selection help')}</summary>
  <p className="small-note">{t('Ranks all columns using finite counts, distinct counts and scale-free spread for the current analysis method. Runs on the server; may take time for large datasets.')}</p>
  <button type="button" className="text-button" disabled={disabled||busy} onClick={recommend}>{t(busy?'Assessing all columns…':'Select usable candidates')}</button>
  {busy&&<button type="button" className="text-button" onClick={()=>{pending.current?.abort();setBusy(false);}}>{t('취소')}</button>}
  {error&&<p role="alert" className="small-note">{error}</p>}
  {result&&<><p role="status" className="small-note">{tx('Assessed {0} columns · recommended {1}',[result.candidates.length,result.selected.length])}</p>
   <details><summary>{t('Recommendation evidence')}</summary><p className="small-note">{t(result.basis)}</p>{result.warnings.map(w=><p className="small-note" key={w}>{t(w)}</p>)}
    <label className="field"><span>{t('Search assessed columns')}</span><input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label>
    <ul className="feature-evidence">{filtered.slice(current*5,(current+1)*5).map(c=><li key={c.column}><strong>{c.column}</strong><span>{t(result.selected.includes(c.column)?'Recommended':c.eligible?'Candidate':'Excluded')} · {c.dtype} · {tx('Score {0}',[number(c.score)])}</span><span>{tx('Finite {0} · with role columns {1} · distinct {2} · std {3}',[number(c.count),number(c.joint_count),`${c.unique_approximate?'≈':''}${number(c.unique_count)}`,number(c.std)])}</span><small>{c.reasons.map(reason=>t(reasons[reason]||reason)).join(' · ')}</small></li>)}</ul>
    <div className="feature-pagination"><span>{current+1} / {pages}</span><div><button type="button" className="icon-button" disabled={current===0} aria-label={t('Previous columns')} onClick={()=>setPage(current-1)}><ChevronLeft size={16}/></button><button type="button" className="icon-button" disabled={current===pages-1} aria-label={t('Next columns')} onClick={()=>setPage(current+1)}><ChevronRight size={16}/></button></div></div>
   </details></>}
 </details>;
}
