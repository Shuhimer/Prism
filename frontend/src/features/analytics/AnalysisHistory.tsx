import { History } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../../api';
import { t } from '../../i18n';
import { formatDate } from '../../preferences';
import { methods } from '../../catalog';
import type { AnalysisRunInfo } from '../../types';
export function AnalysisHistory({datasetId,onOpen}:{datasetId:string;onOpen:(run:AnalysisRunInfo)=>void}) {
  const [runs,setRuns]=useState<AnalysisRunInfo[]>([]),[offset,setOffset]=useState(0),[error,setError]=useState(''),[busy,setBusy]=useState(false),[retry,setRetry]=useState(0);
  useEffect(()=>setOffset(0),[datasetId]);
  useEffect(()=>{const c=new AbortController();setBusy(true);setError('');api<AnalysisRunInfo[]>(`/analysis-runs?dataset_id=${encodeURIComponent(datasetId)}&offset=${offset}&limit=20`,{signal:c.signal}).then(setRuns).catch(e=>{if(!c.signal.aborted)setError(e.message);}).finally(()=>{if(!c.signal.aborted)setBusy(false);});return()=>c.abort();},[datasetId,offset,retry]);
  return <section className="panel" style={{padding:24}}><h2>{t('Analysis history & comparison')}</h2><p>{t('Open a saved run to review, compare, simulate or send its results to a dashboard.')}</p>{error&&<p role="alert">{error}<button className="button" onClick={()=>setRetry(v=>v+1)}>{t('다시 조회')}</button></p>}{busy?<p role="status">{t('Loading…')}</p>:error?null:runs.length?runs.map(run=><div className="history-run" key={run.id}><div><strong>{methods.find(m=>m.method===run.method)?.label||run.method}</strong><small>{formatDate(run.created_at)} · {run.id.slice(0,8)}</small></div><button className="button" onClick={()=>onOpen(run)}>{t('Open analysis')}</button></div>):<div className="empty"><div className="empty-icon"><History size={28} aria-hidden="true"/></div><h3>{t('No saved analyses for this dataset yet.')}</h3></div>}{(offset>0||runs.length>=20)&&<div className="button-row"><button className="button" disabled={busy||offset===0} onClick={()=>setOffset(v=>Math.max(0,v-20))}>{t('이전')}</button><button className="button" disabled={busy||runs.length<20} onClick={()=>setOffset(v=>v+20)}>{t('다음')}</button></div>}</section>;
}
