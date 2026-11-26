import {useEffect,useMemo,useRef,useState} from 'react';
import {api,post,waitJob} from '../../api';
import {analysisRoleColumns} from './featureSelectionPolicy';
import {t,tx} from '../../i18n';
import type {AnalysisConfig,Dataset,Job} from '../../types';
import './prepareAnalysisMissing.css';

type Method='drop_missing'|'fill_mean'|'fill_median';
export function PrepareAnalysisMissing({dataset,config,disabled,runReady,onPrepared,onBusyChange}:{dataset:Dataset;config:AnalysisConfig;disabled:boolean;runReady:boolean;onPrepared:(id:string,config:AnalysisConfig,sourceId:string)=>void|Promise<void>;onBusyChange:(busy:boolean)=>void}){
 const [selected,setSelected]=useState<string[]>([]),[method,setMethod]=useState<Method>('drop_missing');
 const [open,setOpen]=useState(false),[query,setQuery]=useState('');
 const [allColumns,setAllColumns]=useState(false);
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[created,setCreated]=useState<{id:string;config:AnalysisConfig;sourceId:string}|null>(null);
 const active=useRef<AbortController|null>(null),submitting=useRef(false);
 const currentConfig=useRef(config);currentConfig.current=config;
 useEffect(()=>()=>active.current?.abort(),[]);
 const relevant=useMemo(()=>new Set([...config.features,...analysisRoleColumns(config)]),[config]);
 const selectedNames=new Set(selected);
 const eligible=(column:Dataset['columns'][number])=>method==='drop_missing'||column.numeric;
 const available=open?dataset.columns.filter(column=>eligible(column)&&(allColumns||relevant.has(column.name))):[];
 const chosen=available.filter(column=>selectedNames.has(column.name)).map(column=>column.name);
 const term=query.trim().toLocaleLowerCase();
 const filtered=available.filter(column=>column.name.toLocaleLowerCase().includes(term));
 const candidates=filtered.filter(column=>column.missing>0&&!selectedNames.has(column.name));
 const locked=disabled||busy||!!created;
 const remaining=50-chosen.length;
 const searchVisible=available.length>8||Boolean(query);
 const physical=dataset.managed_source?.current_version_id||dataset.id;
 async function useCreated(item:NonNullable<typeof created>){await onPrepared(item.id,item.config,item.sourceId);}
 async function submit(){
  if(submitting.current||!chosen.length||chosen.length>50)return;
  submitting.current=true;setBusy(true);onBusyChange(true);setError('');
  const controller=new AbortController();active.current=controller;
  try{
   const snapshot=structuredClone(config),sourceId=dataset.id;
   const job=await api<Job>(`/datasets/${encodeURIComponent(sourceId)}/prepare?background=true`,{...post({name:`${dataset.name.slice(0,90)} · ${t('Prepared data')}`,mode:'gui',expected_version:physical,steps:chosen.map(column=>({kind:method,column}))}),signal:controller.signal});
   const done=await waitJob(job,undefined,controller.signal),id=done.result?.dataset_id;
   if(!id)throw new Error(t('Prepared dataset was not returned.'));
   const item={id,config:snapshot,sourceId};setCreated(item);
   if(JSON.stringify(currentConfig.current)!==JSON.stringify(snapshot)){setError(t('Settings changed while preparation was running. Open the prepared dataset to use the saved settings.'));return;}
   await useCreated(item);
  }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:t('Preparation failed.'));
  }finally{if(active.current===controller){active.current=null;submitting.current=false;setBusy(false);onBusyChange(false);}}
 }
 return <details className="analysis-missing-preparation" onToggle={event=>setOpen(event.currentTarget.open)}>
  <summary>{t('Prepare missing values')}{runReady&&<small>{t('Optional · ready to analyze')}</small>}</summary>
  {open&&<div className="missing-workbench">
   <div className="missing-strategy">
    <label className="field"><span>{t('Missing-value method')}</span>
     <select value={method} disabled={locked} onChange={event=>{const next=event.target.value as Method;setMethod(next);if(next!=='drop_missing')setSelected(chosen.filter(name=>dataset.columns.some(column=>column.numeric&&column.name===name)));}}>
      <option value="drop_missing">{t('Remove rows with missing values')}</option>
      <option value="fill_median">{t('Fill numeric columns with median')}</option>
      <option value="fill_mean">{t('Fill numeric columns with mean')}</option>
     </select>
    </label>
    <p>{t(method==='drop_missing'?'Exclude a row if any checked column is missing.':'Fill missing values using each checked column separately.')}</p>
    <details className="missing-help"><summary>{t('How missing values are handled')}</summary>
     <p>{t('Removal includes missing, nonfinite numeric and blank text values. Mean and median use finite values from the full dataset; columns with no finite values remain missing.')}</p>
     {method!=='drop_missing'&&<p>{t('For prediction, full-dataset filling can leak information from the evaluation set. Consider a training-only preparation workflow.')}</p>}
    </details>
   </div>
   <fieldset className="missing-picker" disabled={locked}>
    <legend>{t('Columns to prepare')}</legend>
    <div className="missing-tools">
     <label><input type="checkbox" checked={allColumns} onChange={event=>{setAllColumns(event.target.checked);if(!event.target.checked)setSelected(previous=>previous.filter(name=>relevant.has(name)));setQuery('');}}/>{t('Show all dataset columns')}</label>
     <button type="button" className="text-button" disabled={!candidates.length||candidates.length>remaining} onClick={()=>setSelected(previous=>[...new Set([...previous,...candidates.map(column=>column.name)])])}>{t('Select missing columns')}</button>
    </div>
    {searchVisible&&<input type="search" className="missing-search" aria-label={t('Search columns')} placeholder={t('Search columns')} value={query} onChange={event=>setQuery(event.target.value)}/>}
    {candidates.length>remaining&&<p>{t('Narrow the search or choose up to 50 columns individually.')}</p>}
    <div className="missing-list">
     {filtered.slice(0,100).map(column=><label key={column.name}>
      <input type="checkbox" checked={selectedNames.has(column.name)} disabled={!selectedNames.has(column.name)&&remaining<=0} onChange={event=>setSelected(previous=>event.target.checked?[...previous,column.name]:previous.filter(name=>name!==column.name))}/>
      <span>{column.name}</span><small>{t('Missing values')}: {column.missing}</small>
     </label>)}
     {!filtered.length&&<p>{t(term?'검색 결과 없음':'Select analysis columns or show all dataset columns.')}</p>}
    </div>
    {filtered.length>100&&<p>{t('Showing the first 100 columns. Search to find others.')}</p>}
   </fieldset>
   <div className="missing-footer">
    <p aria-live="polite">{busy?t('Preparing dataset…'):chosen.length?tx('Selected columns ({0})',[chosen.length]):t('Choose at least one column to continue.')}</p>
    {created?<button type="button" className="button" disabled={busy} onClick={()=>void useCreated(created).catch(e=>setError(e instanceof Error?e.message:t('Could not open the prepared dataset.')))}>{t('Open prepared dataset')}</button>:<button type="button" className="button" disabled={locked||!chosen.length||chosen.length>50} onClick={()=>void submit()}>{t('Create prepared dataset and continue')}</button>}
   </div>
   {error&&<p className="error-banner" role="alert">{error}</p>}
  </div>}
 </details>;
}
