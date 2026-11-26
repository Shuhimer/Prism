import {useEffect,useRef,useState} from 'react';
import {api,post,waitJob} from '../../api';
import {analysisRoleColumns} from './featureSelectionPolicy';
import {t,tx} from '../../i18n';
import type {AnalysisConfig,Dataset,Job} from '../../types';
import './prepareAnalysisMissing.css';

type Method='drop_missing'|'fill_mean'|'fill_median';
export function PrepareAnalysisMissing({dataset,config,disabled,onPrepared,onBusyChange}:{dataset:Dataset;config:AnalysisConfig;disabled:boolean;onPrepared:(id:string,config:AnalysisConfig,sourceId:string)=>void|Promise<void>;onBusyChange:(busy:boolean)=>void}){
 const [selected,setSelected]=useState<string[]>([]),[method,setMethod]=useState<Method>('drop_missing');
 const [open,setOpen]=useState(false),[query,setQuery]=useState('');
 const [allColumns,setAllColumns]=useState(false);
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[created,setCreated]=useState<{id:string;config:AnalysisConfig;sourceId:string}|null>(null);
 const active=useRef<AbortController|null>(null),submitting=useRef(false);
 const currentConfig=useRef(config);currentConfig.current=config;
 useEffect(()=>()=>active.current?.abort(),[]);
 const relevant=new Set([...config.features,...analysisRoleColumns(config)]);
 const columns=open?(allColumns?dataset.columns:dataset.columns.filter(column=>relevant.has(column.name))):[];
 const available=columns.filter(column=>method==='drop_missing'||column.numeric);
 const chosen=selected.filter(name=>available.some(column=>column.name===name));
 const filtered=available.filter(column=>column.name.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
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
 return <details className="analysis-missing-preparation" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Prepare missing values')}</summary>
  {open&&<>
  <p>{t('When supported, analysis excludes unusable selected observations automatically. If validation passes, you can run without creating a prepared dataset.')}</p>
  <p>{t('Choose how to handle missing values in the selected analysis columns. This creates a new dataset; the source is unchanged.')}</p>
  <label className="field"><span>{t('Missing-value method')}</span><select value={method} disabled={disabled||busy||!!created} onChange={event=>{setMethod(event.target.value as Method);setSelected([]);}}><option value="drop_missing">{t('Remove rows with missing values')}</option><option value="fill_mean">{t('Fill numeric columns with mean')}</option><option value="fill_median">{t('Fill numeric columns with median')}</option></select></label>
  <label className="preparation-column-scope"><input type="checkbox" checked={allColumns} disabled={disabled||busy||!!created} onChange={event=>{setAllColumns(event.target.checked);setSelected([]);setQuery('');}}/>{t('Show all dataset columns')}</label>
  <label className="field"><span>{t('Search columns')}</span><input value={query} disabled={disabled||busy||!!created} onChange={event=>setQuery(event.target.value)}/></label>
  <p>{tx('Selected columns ({0})',[chosen.length])}</p>
  {available.length>0&&!filtered.length&&<p>{t('검색 결과 없음')}</p>}
  <fieldset disabled={disabled||busy||!!created}><legend>{t('Columns to prepare')}</legend>{available.length?filtered.slice(0,100).map(column=><label key={column.name}><input type="checkbox" checked={chosen.includes(column.name)} onChange={event=>setSelected(previous=>event.target.checked?[...previous,column.name]:previous.filter(name=>name!==column.name))}/><span>{column.name}</span><small>{t('Missing values')}: {column.missing}</small></label>):<p>{t('Select analysis columns or show all dataset columns.')}</p>}</fieldset>{filtered.length>100&&<p>{t('Showing the first 100 columns. Search to find others.')}</p>}
  <p>{t('Removal includes missing, nonfinite numeric and blank text values. Mean and median use finite values from the full dataset; columns with no finite values remain missing.')}</p>
  {method!=='drop_missing'&&<p>{t('For prediction, full-dataset filling can leak information from the evaluation set. Consider a training-only preparation workflow.')}</p>}
  {chosen.length>50&&<p role="alert">{t('Select at most 50 columns.')}</p>}
  {error&&<p className="error-banner" role="alert">{error}</p>}
  {created?<button type="button" className="button" disabled={busy} onClick={()=>void useCreated(created).catch(e=>setError(e instanceof Error?e.message:t('Could not open the prepared dataset.')))}>{t('Open prepared dataset')}</button>:<button type="button" className="button" disabled={disabled||busy||!chosen.length||chosen.length>50} onClick={()=>void submit()}>{t(busy?'Preparing dataset…':'Create prepared dataset and continue')}</button>}
  </>}
 </details>;
}
