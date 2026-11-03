import { useEffect,useState } from 'react';
import { api } from './api';
import { t } from './i18n';
import { formatDate } from './preferences';
import { useDialogFocus } from './useDialogFocus';
import { Table } from './components';
import { ResultBasisView } from './ResultBasis';
import { jobStatusLabel,jobKindLabel } from './uiLabels';
import type { Dataset,Job,ResultBasis } from './types';
export function JobDetails({id,close,openDataset}:{id:string;close:()=>void;openDataset:(dataset:Dataset)=>Promise<void>}) {
 const focus=useDialogFocus(close),[job,setJob]=useState<Job|null>(null),[error,setError]=useState(''),[inputs,setInputs]=useState<{id?:string;name?:string;status?:string}[]>([]);
 useEffect(()=>{const c=new AbortController();let done=false;const poll=async()=>{try{const context=await api<{job:Job;inputs:typeof inputs}>(`/jobs/${id}/context`,{signal:c.signal});const v=context.job;setInputs(context.inputs);setJob(v);done=!['queued','running'].includes(v.status);}catch(e){if(!c.signal.aborted){setError((e as Error).message);done=true;}}};void poll();const timer=setInterval(()=>{if(!done)void poll();},2000);return()=>{c.abort();clearInterval(timer);};},[id]);
 const analysis=job?.result?.analysis, insight=job?.kind==='agent_insight'?job.result?.value as {text?:string;basis?:ResultBasis}|undefined:undefined;
 return <div className="modal-backdrop"><section ref={focus} role="dialog" aria-modal="true" aria-label={t("Job details")} tabIndex={-1} className="panel" style={{padding:24,maxHeight:'85vh',overflow:'auto',width:'min(900px,95vw)'}}><button className="button" onClick={close}>{t("닫기")}</button><h2>{t("Job details")}</h2><code>{id}</code><div className="button-row">{inputs.map((v,i)=>v.id?<button key={v.id} className="button" onClick={async()=>{try{await openDataset(await api<Dataset>(`/datasets/${v.id}`));close();}catch(e){setError((e as Error).message);}}}>{v.name}</button>:<span key={i}>{t("Input unavailable")}</span>)}</div>{job&&<><p>{jobKindLabel[job.kind]||job.kind} · {jobStatusLabel[job.status]} · {formatDate(job.created_at)}</p>{job.error&&<p role="alert">{job.error}</p>}{analysis&&<><ResultBasisView basis={analysis.basis}/>{analysis.notes.map(n=><p key={n}>{t(n)}</p>)}{analysis.tables.map((table,i)=><div key={i}><h3>{table.title}</h3><Table columns={table.columns} rows={table.rows}/></div>)}</>}{insight&&<><ResultBasisView basis={insight.basis}/><p style={{whiteSpace:'pre-wrap'}}>{insight.text}</p></>}{job.result?.dataset_id&&<button className="button" onClick={async()=>{try{await openDataset(await api<Dataset>(`/datasets/${job.result!.dataset_id}`));close();}catch(e){setError((e as Error).message);}}}>{t("데이터 열기")}</button>}</>}{error&&<p role="alert">{error}</p>}</section></div>;
}
