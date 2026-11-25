import {recommendationReasonText,recommendationWarningText} from './recommendationMessages';
import '../inputs/featureSelector.css';
import {analysisPayload} from './categoricalInputs';
import {excludeRecommendationColumn,recommendedSelection,validationChoices} from './recommendationSelection';
import './featureRecommendations.css';
import {useEffect,useRef,useState} from 'react';
import {ChevronLeft,ChevronRight,Sparkles} from 'lucide-react';
import {api,post,number} from '../../api';
import {t,tx} from '../../i18n';
import type {AnalysisConfig} from '../../types';

type Candidate={column:string;dtype:string;eligible:boolean;score:number;count:number;joint_count:number;unique_count:number;unique_approximate?:boolean;std:number|null;coverage:number;reasons:string[];group_issues?:string[]};
type Recommendation={joint_screening?:unknown;group_screening?:unknown;hypothesis_column_preserved?:boolean;minimum_valid_rows?:number;configured_window_rows?:number|null;selected:string[];candidates:Candidate[];rows:number;warnings:string[];minimum_features:number;maximum_features:number;basis:string};
export function FeatureRecommendations({datasetId,config,disabled,onSelect,excludedColumn}:{datasetId:string;config:AnalysisConfig;disabled:boolean;onSelect:(names:string[])=>void;excludedColumn?:string}){
 const [result,setResult]=useState<Recommendation|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[query,setQuery]=useState(''),[page,setPage]=useState(0);
 const [keepCurrent,setKeepCurrent]=useState(false),[count,setCount]=useState<number|null>(null),[previous,setPrevious]=useState<string[]|null>(null);
 const [verified,setVerified]=useState<string[]>([]);
 const currentFeatures=useRef(config.features);currentFeatures.current=config.features;
 async function apply(value:Recommendation,signal:AbortSignal,original:string[],amount?:number){
  const next=recommendedSelection(value.selected,original,value.minimum_features,value.maximum_features,keepCurrent,amount);
  if(!next){
   const roleIssues=value.warnings.filter(message=>/^(target|group|order_column|event_column):/.test(message));
   const groupIssues=value.candidates.filter(candidate=>!candidate.eligible).flatMap(candidate=>candidate.group_issues||[]);
   const details=[...new Set([...roleIssues,...groupIssues])].slice(0,2).map(message=>recommendationWarningText(message,t));
   setError([...details,t('Too few suitable columns. The previous selection was retained.')].join(' '));
   return;
  }
  const fixedDesign=value.hypothesis_column_preserved!==undefined||['mcnemar','linear_programming','mixed_integer_programming'].includes(config.method);
  const alternatives=value.joint_screening||value.group_screening||fixedDesign?value.selected:value.candidates.filter(candidate=>candidate.eligible).map(candidate=>candidate.column);
  const choices=validationChoices(next,alternatives,value.minimum_features,!keepCurrent&&!fixedDesign&&amount===undefined);
  let reasons:string[]=[];
  for(const features of choices){
   const checked=await api<{valid:boolean;errors:string[]}>(`/datasets/${datasetId}/analysis/validate`,{...post(analysisPayload({...config,features})),signal});
   if(signal.aborted||currentFeatures.current!==original)return;
   if(!checked.valid){if(!reasons.length)reasons=checked.errors;continue;}
   setError('');setCount(features.length);setVerified(features);
   if(features.length!==original.length||features.some((name,index)=>name!==original[index])){
    setPrevious([...original]);onSelect(features);
   }
   return;
  }
  setError(reasons.map(reason=>t(reason)).join(' ')||t('Too few suitable columns. The previous selection was retained.'));
 }
 const pending=useRef<AbortController|null>(null);
 useEffect(()=>()=>pending.current?.abort(),[]);
 async function recommend(amount?:number){
  const original=currentFeatures.current;
  const controller=new AbortController();pending.current?.abort();pending.current=controller;setBusy(true);setError('');setVerified([]);
  try{
   if(amount!==undefined&&result){await apply(result,controller.signal,original,amount);return;}
   const value=await api<Recommendation>(`/datasets/${datasetId}/analysis/candidates`,{...post(analysisPayload({...config,features:['mcnemar','binomial_test','chi_square_gof'].includes(config.method)?config.features:[]})),signal:controller.signal});
   if(controller.signal.aborted||currentFeatures.current!==original)return;
   if(!value?.candidates)throw Error(t('Candidate assessment failed.'));
   const applicable={...value,...excludeRecommendationColumn(value,excludedColumn)};
   setResult(applicable);setPage(0);setCount(applicable.selected.length);
   await apply(applicable,controller.signal,original);
  }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:t('Candidate assessment failed.'));}
  finally{if(!controller.signal.aborted)setBusy(false);}
 }
 const filtered=result?.candidates.filter(c=>c.column.toLocaleLowerCase().includes(query.toLocaleLowerCase()))||[];
 const pages=Math.max(1,Math.ceil(filtered.length/5)),current=Math.min(page,pages-1);
 return <div className="feature-recommendation">
  <div className="recommendation-actions"><button type="button" className="text-button feature-auto-select" disabled={disabled||busy} onClick={()=>void recommend()}><Sparkles size={14} aria-hidden="true"/>{t(busy?'Assessing all columns…':'Auto select')}</button>{previous&&<button type="button" className="text-button" disabled={disabled||busy} onClick={()=>{onSelect(previous);setPrevious(null);}}>{t('Undo selection')}</button>}</div>
  <label className="recommendation-keep"><input type="checkbox" checked={keepCurrent} disabled={disabled||busy} onChange={event=>setKeepCurrent(event.target.checked)}/>{t('Keep selected columns')}</label>
  {busy&&<button type="button" className="text-button" onClick={()=>{pending.current?.abort();setBusy(false);}}>{t('취소')}</button>}
  {error&&<p role="alert" className="small-note">{error}</p>}
  {result&&<><p role="status" className="small-note">{tx('Assessed {0} columns · recommended {1}',[result.candidates.length,verified.length])}</p>
   {result.selected.length>result.minimum_features&&<div className="recommendation-count"><label>{t('Top ranked columns')}<input type="number" aria-label={t('Top ranked columns')} min={Math.max(1,result.minimum_features)} max={result.selected.length} value={count??''} disabled={disabled||busy} onChange={event=>setCount(event.target.value===''?null:Number(event.target.value))}/></label><button type="button" className="text-button" disabled={disabled||busy||count==null||!Number.isInteger(count)||count<Math.max(1,result.minimum_features)||count>result.selected.length} onClick={()=>void recommend(count??undefined)}>{t('Apply selection')}</button></div>}
   <details><summary>{t('Recommendation evidence')}</summary><p className="small-note">{t(result.basis)}</p>{typeof result.minimum_valid_rows==='number'&&result.minimum_valid_rows>0&&<p className="small-note">{tx('Recommendation screening minimum at these settings: {0} valid observations.',[number(result.minimum_valid_rows)])}{result.configured_window_rows!=null&&' '+tx('Configured fitting window: {0} rows.',[number(result.configured_window_rows)])}</p>}{result.warnings.map(w=><p className="small-note" key={w}>{recommendationWarningText(w,t)}</p>)}
    <label className="field"><span>{t('Search assessed columns')}</span><input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label>
    <ul className="feature-evidence">{filtered.slice(current*5,(current+1)*5).map(c=><li key={c.column}><strong>{c.column}</strong><span>{t(verified.includes(c.column)?'Recommended':c.eligible?'Candidate':'Excluded')} · {c.dtype} · {tx('Score {0}',[number(c.score)])}</span><span>{tx('Finite {0} · with role columns {1} · distinct {2} · std {3}',[number(c.count),number(c.joint_count),`${c.unique_approximate?'≈':''}${number(c.unique_count)}`,number(c.std)])}</span><small>{c.reasons.map(reason=>recommendationReasonText(reason,t)).join(' · ')}</small>{c.group_issues?.map(message=><small key={message}>{t(message)}</small>)}</li>)}</ul>
    <div className="feature-pagination"><span>{current+1} / {pages}</span><div><button type="button" className="icon-button" disabled={current===0} aria-label={t('Previous columns')} onClick={()=>setPage(current-1)}><ChevronLeft size={16}/></button><button type="button" className="icon-button" disabled={current===pages-1} aria-label={t('Next columns')} onClick={()=>setPage(current+1)}><ChevronRight size={16}/></button></div></div>
   </details></>}
 </div>;
}
