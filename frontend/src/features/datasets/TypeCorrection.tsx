import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {api,post,waitJob} from '../../api';
import {SelectField,Table} from '../../components';
import {useDialogFocus} from '../../useDialogFocus';
import {t} from '../../i18n';
import type {Cell,Dataset,Job} from '../../types';
import './typeCorrection.css';
type Preview={columns:string[];rows:Record<string,Cell>[];schema:{name:string;dtype:string}[]};
export function TypeCorrection({dataset,onCreated}:{dataset:Dataset;onCreated:(dataset:Dataset)=>Promise<void>}){
 const [mode,setMode]=useState<'auto'|'manual'|null>(null);
 return <div className="type-correction-actions"><span>{t('Column types')}</span><button className="button" onClick={()=>setMode('auto')}>{t('Auto-correct types')}</button><button className="button" onClick={()=>setMode('manual')}>{t('Change column type')}</button>{mode&&<CorrectionDialog dataset={dataset} mode={mode} close={()=>setMode(null)} onCreated={onCreated}/>}</div>;
}
function CorrectionDialog({dataset,mode,close,onCreated}:{dataset:Dataset;mode:'auto'|'manual';close:()=>void;onCreated:(dataset:Dataset)=>Promise<void>}){
 const [expectedVersion]=useState(dataset.managed_source?.current_version_id||dataset.id);
 const focus=useDialogFocus(close),pending=useRef<AbortController|null>(null);
 const [column,setColumn]=useState(''),[dtype,setDtype]=useState('datetime'),[format,setFormat]=useState(''),[name,setName]=useState(`${dataset.name} · ${t('Corrected types')}`.slice(0,120));
 const [created,setCreated]=useState<Dataset|null>(null),[createdId,setCreatedId]=useState('');const submitting=useRef(false);
 const [preview,setPreview]=useState<Preview|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState('');
 useEffect(()=>()=>pending.current?.abort(),[]);
 const change=(action:()=>void)=>{action();setPreview(null);setError('');};
 const valid=mode==='auto'||!!column;const locked=busy||!!createdId;
 async function run(previewOnly:boolean){
  if(submitting.current||busy||(!createdId&&!valid))return;submitting.current=true;
  const controller=new AbortController();pending.current=controller;setBusy(true);setError('');
  try{
   if(createdId){const value=created||await api<Dataset>(`/datasets/${createdId}`,{signal:controller.signal});setCreated(value);await onCreated(value);if(!controller.signal.aborted)close();return;}
   const steps=mode==='auto'?[{kind:'infer_all'}]:[{kind:'cast',column,dtype,date_format:format}];
   const job=await api<Job>(`/datasets/${dataset.id}/prepare?background=true&preview=${previewOnly}`,{...post({name:name.trim()||t('Corrected types'),mode:'gui',steps,expected_version:expectedVersion,preview_columns:mode==='manual'?[column]:[]}),signal:controller.signal});
   const done=await waitJob(job,j=>setStatus(`${t('Processing')} · ${j.id.slice(0,8)}`),controller.signal);
   if(previewOnly)setPreview(done.result?.value as Preview);
   else{const id=String(done.result?.dataset_id||'');if(!id)throw new Error('Dataset build completed without a dataset.');setCreatedId(id);const value=await api<Dataset>(`/datasets/${id}`,{signal:controller.signal});if(controller.signal.aborted)return;setCreated(value);await onCreated(value);if(!controller.signal.aborted)close();}
  }catch(reason){if(!controller.signal.aborted)setError(reason instanceof Error?reason.message:String(reason));}
  finally{submitting.current=false;if(!controller.signal.aborted){setBusy(false);setStatus('');}}
 }
 return createPortal(<div className="modal-backdrop"><section className="type-correction-dialog panel" ref={focus} tabIndex={-1} role="dialog" aria-modal="true" aria-label={t(mode==='auto'?'Auto-correct types':'Change column type')}>
  <header><h2>{t(mode==='auto'?'Auto-correct types':'Change column type')}</h2><button className="button" onClick={close}>{t('닫기')}</button></header>
  <p>{t('Preview the changes, then save a new dataset. The original and its charts remain unchanged.')}</p>
  {mode==='auto'?<p className="small-note">{t('Infer all text columns, ignoring null and blank values. Leading-zero identifiers stay text; ambiguous dates should be converted manually.')}</p>:<div className="type-correction-fields">
   <SelectField searchable label={t('Column')} value={column} options={dataset.columns.map(c=>({value:c.name,label:`${c.name} · ${c.dtype}`}))} onChange={v=>change(()=>setColumn(v))} disabled={locked}/>
   <SelectField label={t('Target type')} value={dtype} options={['string','integer','float','boolean','date','datetime'].map(value=>({value,label:value}))} onChange={v=>change(()=>{setDtype(v);setFormat('');})} disabled={locked}/>
   {['date','datetime'].includes(dtype)&&<label className="field"><span>{t('Input date format (optional)')}</span><input value={format} onChange={e=>change(()=>setFormat(e.target.value))} placeholder="%Y%m%d%H%M%S" disabled={locked}/><small>{t('20261015135204 → datetime; leave the format blank for automatic parsing. Invalid values stop conversion.')}</small></label>}
  </div>}
  <label className="field"><span>{t('New dataset name')}</span><input value={name} maxLength={120} onChange={e=>setName(e.target.value)} disabled={locked}/></label>
  {!valid&&<p className="small-note">{t('Select a column before previewing.')}</p>}
  <div className="button-row"><button className="button" disabled={locked||!valid} onClick={()=>void run(true)}>{t('Preview type changes')}</button><button className="button primary" disabled={busy||(!createdId&&(!preview||!name.trim()))} onClick={()=>void run(false)}>{t(createdId?'Inspect created dataset':'Save corrected dataset')}</button></div>
  <p className="small-note">{t('Preview uses the first 1,000 rows. Saving validates the full dataset; preview types can differ from full-data inference. Closing this dialog does not cancel a submitted server job.')}</p>
  {createdId&&<p role="status">{t('Dataset created. Refresh the dataset list to see it.')}</p>}
  {status&&<p role="status">{status}</p>}{error&&<p role="alert" className="context-status error">{error}</p>}
  {preview&&<><h3>{t('Type changes')}</h3><Table label={t('Type changes')} columns={['Column','Before','After']} translateHeaders rows={preview.schema.map(c=>({Column:c.name,Before:dataset.columns.find(o=>o.name===c.name)?.dtype||'',After:c.dtype}))}/><details><summary>{t('Preview data')}</summary><Table columns={preview.columns} rows={preview.rows} columnTypes={Object.fromEntries(preview.schema.map(column=>[column.name,column.dtype]))}/></details></>}
 </section></div>,document.body);
}
