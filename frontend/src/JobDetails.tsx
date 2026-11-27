import { useEffect,useRef,useState } from 'react';
import { api } from './api';
import { t } from './i18n';
import { formatDate } from './preferences';
import { useDialogFocus } from './useDialogFocus';
import { X } from 'lucide-react';
import { DetailSection } from './DetailSection';
import { Table } from './components';
import { ResultBasisView } from './ResultBasis';
import { AgentMarkdown } from './features/ai/AgentMarkdown';
import { jobStatusLabel,jobKindLabel } from './uiLabels';
import type { Dataset,Job,ResultBasis } from './types';
export function JobDetails({id,close,openDataset}:{id:string;close:()=>void;openDataset:(dataset:Dataset)=>Promise<void>}) {
 const focus=useDialogFocus(close),[job,setJob]=useState<Job|null>(null),[error,setError]=useState(''),[version,setVersion]=useState(0),[opening,setOpening]=useState(false),openingLock=useRef(false),[inputs,setInputs]=useState<{id?:string;name?:string;status?:string}[]>([]);
 useEffect(()=>{const c=new AbortController();let done=false,inFlight=false;setJob(null);setInputs([]);setError('');const poll=async()=>{if(done||inFlight||c.signal.aborted)return;inFlight=true;try{const context=await api<{job:Job;inputs:typeof inputs}>(`/jobs/${id}/context`,{signal:c.signal});if(c.signal.aborted)return;const value=context.job;setInputs(context.inputs);setJob(value);setError('');done=['succeeded','failed','cancelled'].includes(value.status);}catch(e){if(!c.signal.aborted){setError((e as Error).message);done=true;}}finally{inFlight=false;}};void poll();const timer=setInterval(()=>void poll(),2000);return()=>{c.abort();clearInterval(timer);};},[id,version]);
 const analysis=job?.result?.analysis, insight=job?.kind==='agent_insight'?job.result?.value as {text?:string;basis?:ResultBasis}|undefined:undefined;
 async function open(id: string) {
   if(openingLock.current)return;openingLock.current=true;setOpening(true);
   try { await openDataset(await api<Dataset>(`/datasets/${id}`)); close(); }
   catch (e) { setError((e as Error).message); }finally{openingLock.current=false;setOpening(false);}
 }
 return <div className="modal-backdrop"><section ref={focus} role="dialog" aria-modal="true" aria-label={t("Job details")} tabIndex={-1} className="job-dialog">
   <header><div><h2>{t("Job details")}</h2><p className="small-note">{job ? jobKindLabel[job.kind] || job.kind : t("Loading job…")}</p></div><button className="icon-button" onClick={close} aria-label={t("닫기")}><X size={20}/></button></header>
   <div className="job-dialog-body">
     {!job && !error && <p role="status">{t("Loading job…")}</p>}
     {job && <>
       <div className="context-actions"><span role="status" className={`context-tag ${job.status === 'failed' ? 'warning' : ''}`}>{jobStatusLabel[job.status] || job.status}</span><time className="small-note">{formatDate(job.created_at)}</time></div>
       {job.error && <p className="context-status error" role="alert">{job.error}</p>}
       {job.result?.dataset_id && <button disabled={opening} className="button primary" onClick={() => void open(job.result!.dataset_id!)}>{t("데이터 열기")}</button>}
       {analysis && <div className="job-result"><ResultBasisView basis={analysis.basis}/>{analysis.notes.map(n => <p className="small-note" key={n}>{t(n)}</p>)}{analysis.tables.map((table,i) => <section key={i}><h3>{table.title}</h3><Table columns={table.columns} rows={table.rows}/></section>)}</div>}
       {insight && <div className="job-result"><ResultBasisView basis={insight.basis}/>{insight.text&&<AgentMarkdown>{insight.text}</AgentMarkdown>}</div>}
     </>}
     {!!inputs.length&&<section className="job-inputs"><h3>{t("Inputs and job reference")}</h3><div className="context-actions">{inputs.map((v,i) => v.id ? <button key={v.id} disabled={opening} className="button" onClick={() => void open(v.id!)}>{v.name || v.id}</button> : <span key={i}>{t("Input unavailable")}</span>)}</div></section>}
     <DetailSection title={t("Run details")}>
       <dl className="context-facts"><dt>{t("Job ID")}</dt><dd><code>{id}</code></dd></dl>
     </DetailSection>
     {error && <div className="context-status error" role="alert">{error}<button type="button" className="button" onClick={()=>setVersion(value=>value+1)}>{t("다시 시도")}</button></div>}
   </div>
 </section></div>;
}
