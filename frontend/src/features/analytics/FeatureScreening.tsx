import {useEffect,useRef,useState} from 'react';
import {ChevronLeft,ChevronRight} from 'lucide-react';
import {api,post,number} from '../../api';
import {t,tx} from '../../i18n';
import type {AnalysisConfig} from '../../types';
import {analysisPayload} from './categoricalInputs';
import './featureRecommendations.css';

type Candidate={column:string;score:number|null;valid_rows:number|null;reason:string|null};
type Screening={target:string;source_rows:number;sampled_rows:number;score_kind:'absolute_pearson'|'correlation_ratio';candidates:Candidate[]};
const reasons:Record<string,string>={target:'Screening target',non_numeric:'Non-numeric column',insufficient_pairs:'Too few valid pairs',constant_feature:'Constant predictor',constant_target:'Constant target',numerical_failure:'Numerical calculation failed',too_many_classes:'Too many target classes',insufficient_class_support:'Too few valid pairs in a target class'};
const pageSize=5;

export function FeatureScreening({datasetId,config,limit,unavailable,disabled,onSelect,task}:{task:'classification'|'regression';datasetId:string;config:AnalysisConfig;limit:number;unavailable:Record<string,string>;disabled:boolean;onSelect:(names:string[])=>void}){
 const [result,setResult]=useState<Screening|null>(null);
 const [selected,setSelected]=useState<string[]>([]);
 const [count,setCount]=useState(1);
 const [page,setPage]=useState(0);
 const [query,setQuery]=useState('');
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const pending=useRef<AbortController|null>(null);
 const currentFeatures=useRef(config.features);
 currentFeatures.current=config.features;
 useEffect(()=>()=>pending.current?.abort(),[]);

 const isUnavailable=(name:string)=>Object.hasOwn(unavailable,name);
 const canSelect=(candidate:Candidate)=>candidate.score!==null&&candidate.column!==config.target&&!isUnavailable(candidate.column);
 const candidates=result?.candidates||[];
 const eligible=candidates.filter(canSelect);
 const filtered=candidates.filter(candidate=>candidate.column.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
 const pages=Math.max(1,Math.ceil(filtered.length/pageSize));
 const current=Math.min(page,pages-1);
 const maxCount=Math.min(limit,eligible.length);

 async function screen(){
  const controller=new AbortController();
  pending.current?.abort();
  pending.current=controller;
  setBusy(true);setError('');setResult(null);setSelected([]);
  try{
   const value=await api<Screening>(`/datasets/${datasetId}/feature-screening`,{...post({target:config.target,task}),signal:controller.signal});
   if(controller.signal.aborted)return;
   if(!value||value.target!==config.target||!Array.isArray(value.candidates))throw Error(t('Feature screening failed.'));
   setResult(value);
   setPage(0);setQuery('');setCount(Math.min(5,limit,Math.max(1,value.candidates.filter(canSelect).length)));
  }catch(e){
   if(!controller.signal.aborted)setError(e instanceof Error?e.message:t('Feature screening failed.'));
  }finally{if(!controller.signal.aborted)setBusy(false);}
 }

 async function apply(){
  const original=currentFeatures.current;
  const controller=new AbortController();
  pending.current?.abort();pending.current=controller;
  setBusy(true);setError('');
  try{
   const checked=await api<{valid:boolean;errors:string[]}>(`/datasets/${datasetId}/analysis/validate`,{...post(analysisPayload({...config,features:selected})),signal:controller.signal});
   if(controller.signal.aborted||currentFeatures.current!==original)return;
   if(!checked.valid){setError(checked.errors.map(t).join(' ')||t('Selection is not valid for this analysis.'));return;}
   onSelect(selected);
  }catch(e){
   if(!controller.signal.aborted)setError(e instanceof Error?e.message:t('Input validation failed.'));
  }finally{if(!controller.signal.aborted)setBusy(false);}
 }

 function toggleColumn(column:string,checked:boolean){
  setSelected(previous=>checked?[...previous,column]:previous.filter(name=>name!==column));
 }
 return <div className="feature-recommendation">
  <button type="button" className="text-button" disabled={disabled||busy||!config.target} onClick={()=>void screen()}>{t(busy?'Screening columns…':'Screen all dataset columns')}</button>
  {error&&<p className="small-note" role="alert">{error}</p>}
  {result&&<>
   <p className="small-note">{tx('Target: {0} · {1} columns · {2} evaluated',[result.target,number(candidates.length),number(candidates.filter(c=>c.score!==null).length)])}</p>
   <p className="small-note">{tx(result.score_kind==='correlation_ratio'?'Scores are correlation ratios (η), describing differences in predictor means across target classes, using {0} sampled rows out of {1} source rows. Each score uses valid pairs for that column.':'Scores are absolute Pearson correlations (linear association) using {0} sampled rows out of {1} source rows. Each score uses valid pairs for that column.',[number(result.sampled_rows),number(result.source_rows)])} {t('A high correlation based on few valid pairs can be unstable; review the pair count.')} {t('Evaluate the final model on data kept separate from screening.')}</p>
   <div className="recommendation-count">
    <label>{t('Top ranked columns')}<input type="number" min={1} max={maxCount} value={count} onChange={event=>setCount(Number(event.target.value))}/></label>
    <button type="button" className="text-button" disabled={disabled||busy||!Number.isInteger(count)||count<1||count>maxCount} onClick={()=>setSelected(eligible.slice(0,count).map(c=>c.column))}>{t('Select top N')}</button>
    <button type="button" className="text-button" disabled={disabled||busy||!selected.length||selected.length>limit} onClick={()=>void apply()}>{t('Apply selection')}</button>
    <span>{tx('{0} selected · maximum {1}',[selected.length,limit])}</span>
   </div>
   <label className="field"><span>{t('Search assessed columns')}</span><input type="search" value={query} onChange={event=>{setQuery(event.target.value);setPage(0);}}/></label>
   <ul className="feature-evidence">{filtered.slice(current*pageSize,(current+1)*pageSize).map(candidate=>{
    const checked=selected.includes(candidate.column);
    return <li key={candidate.column}>
     <label><input type="checkbox" checked={checked} disabled={disabled||busy||!canSelect(candidate)||(!checked&&selected.length>=limit)} onChange={event=>toggleColumn(candidate.column,event.target.checked)}/> <strong>{candidate.column}</strong></label>
     <span>{candidate.score===null?t('Excluded'):tx('Score {0}',[number(candidate.score)])}{candidate.valid_rows!==null&&<> · {tx('Valid pairs: {0}',[number(candidate.valid_rows)])}</>}</span>
     {candidate.reason&&<small>{t(Object.hasOwn(reasons,candidate.reason)?reasons[candidate.reason]:candidate.reason)}</small>}
     {isUnavailable(candidate.column)&&<small>{unavailable[candidate.column]}</small>}
    </li>;
   })}</ul>
   <div className="feature-pagination"><span>{current+1} / {pages}</span><div>
    <button type="button" className="icon-button" disabled={current===0} aria-label={t('Previous columns')} onClick={()=>setPage(current-1)}><ChevronLeft size={16}/></button>
    <button type="button" className="icon-button" disabled={current===pages-1} aria-label={t('Next columns')} onClick={()=>setPage(current+1)}><ChevronRight size={16}/></button>
   </div></div>
  </>}
 </div>;
}
