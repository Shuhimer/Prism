import { WidgetHeading } from '../dashboards/WidgetHeading';
import { t, tr } from '../../i18n';
import { formatDate } from '../../preferences';
import { useDatasetVersion } from '../../DatasetVersions';
import { useEffect, useRef, useState } from 'react';
import { Pencil, Sparkles, Trash2, X } from 'lucide-react';
import {AgentMarkdown} from './AgentMarkdown';
import { api, number, post, waitJob } from '../../api';
import { FeatureSelector } from '../../FeatureSelector';
import { useDialogFocus } from '../../useDialogFocus';
import { DetailSection } from '../../DetailSection';
import { ResultBasisView } from '../../ResultBasis';
import { sameInsightScope, type InsightScope } from './insightScope';
import type { RelatedFilter } from '../relationships/model';
import type { CrossFilter, Dataset, DatasetInfo, Widget, Job, ResultBasis } from '../../types';
export type InsightReply = {basis?:ResultBasis; scope?:InsightScope|{redacted:true}; usage?:Record<string,number>|null; text:string; metadata:{[key:string]:unknown};model:string;generated_at:string};
export function AgentWidget({widget,filters,relatedFilters=[],relationshipRevision,editable,edit,remove,onSaved}:{widget:Widget;filters:CrossFilter[];relatedFilters?:RelatedFilter[];relationshipRevision?:number;editable:boolean;edit:()=>void;remove:()=>void;onSaved?:(id:string)=>void}) {
 const dataVersion=useDatasetVersion(widget.datasetId);
 const [reply,setReply]=useState<InsightReply|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[loadingSaved,setLoadingSaved]=useState(false);
 const key=JSON.stringify([widget.id,widget.datasetId,widget.agentColumns,widget.agentPrompt,filters,relatedFilters,relationshipRevision,dataVersion]);
 const current=useRef(key);current.current=key;
 const pending=useRef<AbortController|null>(null);
 useEffect(()=>{pending.current?.abort();const c=new AbortController();setReply(null);setError('');setBusy(false);setLoadingSaved(!!(widget.insightRunId||widget.insightSaved));
   if(widget.insightRunId||widget.insightSaved){const url=widget.sharedBoardId?`/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/saved-insight`:`/agent-insights/${widget.insightRunId}`;
     api<InsightReply>(url,{signal:c.signal}).then(setReply).catch(e=>{if(!c.signal.aborted)setError(e.message);}).finally(()=>{if(!c.signal.aborted)setLoadingSaved(false);});}
   return()=>{c.abort();pending.current?.abort();};
 },[widget.id,widget.insightRunId,widget.insightSaved,widget.sharedBoardId]);
 async function generate(){
   pending.current?.abort();const c=new AbortController();pending.current=c;const submittedKey=key;setBusy(true);setError('');
   try{const job=await api<Job>(`/datasets/${widget.datasetId}/agent-insight?background=true`,{...post({columns:widget.agentColumns||[],prompt:widget.agentPrompt||'',filters,related_filters:relatedFilters,relationship_revision:relationshipRevision}),signal:c.signal});
     const done=await waitJob(job,undefined,c.signal);
     if(current.current!==submittedKey){setError(t("Conditions changed. The saved explanation was not replaced."));return;}
     setReply(done.result?.value as InsightReply);onSaved?.(job.id);
   }catch(e){if(!c.signal.aborted)setError((e as Error).message);}finally{if(!c.signal.aborted)setBusy(false);}
 }
 const changed=reply?.scope && !reply.scope.redacted && !sameInsightScope(reply.scope,widget.agentColumns||[],widget.agentPrompt||'',filters,relatedFilters,relationshipRevision);
 return <section aria-busy={busy||loadingSaved} className="panel dashboard-widget agent-widget"><WidgetHeading widget={widget}>{editable&&<div className="widget-tools"><button className="icon-button" onClick={edit} aria-label={t("AI 인사이트 편집")}><Pencil size={14}/></button><button className="icon-button danger" onClick={remove} aria-label={t("AI 인사이트 삭제")}><Trash2 size={14}/></button></div>}</WidgetHeading>
 <div className="agent-insight-body">{reply?<><ResultBasisView basis={reply.basis}/><AgentMarkdown>{reply.text}</AgentMarkdown><DetailSection title={t("통계 근거 확인")}><pre>{JSON.stringify(reply.metadata,null,2)}</pre><p>{reply.usage?JSON.stringify(reply.usage):t("Provider usage not reported")}</p></DetailSection><p className="small-note">{formatDate(reply.generated_at)} · {reply.model}</p></>:<p role="status">{loadingSaved?t("Loading saved explanation…"):t("No saved explanation. Generate one for the current conditions.")}</p>}
 {reply?.scope?.redacted&&<p className="context-status" role="status">{t("Shared explanation is a saved snapshot; its original filter conditions are private.")}</p>}
 {changed&&<p className="context-status warning" role="status">{t("Saved explanation uses different conditions. Regenerate to use the current filters.")}</p>}
 {editable&&!widget.sharedBoardId&&<button className="button" disabled={busy||loadingSaved} onClick={()=>void generate()}>{busy?t("Generating…"):reply?t("Regenerate and save"):t("Generate and save")}</button>}
 {error&&<p className="context-status error" role="alert">{error}</p>}</div></section>;
}
export function AgentDialog({ datasets, widget, close, save }: { datasets: DatasetInfo[]; widget?: Widget; close: () => void; save: (datasetId:string,title:string,columns:string[],prompt:string) => void }) {
  const focus = useDialogFocus(close), [datasetId,setDatasetId] = useState(widget?.datasetId || datasets[0]?.id || ''), [dataset,setDataset] = useState<Dataset|null>(null), [title,setTitle] = useState(widget?.config.title || t("AI 인사이트")), [columns,setColumns] = useState<string[]>(widget?.agentColumns || []), [prompt,setPrompt] = useState(widget?.agentPrompt || t("선택한 컬럼의 주요 패턴과 주의할 점을 근거 통계와 함께 설명해 주세요.")), [error,setError] = useState('');
  useEffect(() => {const c = new AbortController();setDataset(null);setError('');api<Dataset>(`/datasets/${datasetId}`,{signal:c.signal}).then(setDataset).catch(e => {if(!c.signal.aborted)setError(e.message);});return () => c.abort();},[datasetId]);
  return <div className="canvas-dialog-backdrop" onMouseDown={e => {if(e.target===e.currentTarget)close();}}><section ref={focus} tabIndex={-1} role="dialog" aria-modal="true" aria-label={t("AI 인사이트 설정")} className="canvas-dialog content-dialog"><div className="canvas-dialog-heading"><div><span className="eyebrow">FILTER-AWARE ANALYSIS</span><h2>{t("AI 인사이트 설정")}</h2></div><button className="icon-button" onClick={close} aria-label={t("닫기")}><X size={18}/></button></div><label className="field"><span>{t("데이터셋")}</span><select value={datasetId} onChange={e => {setDatasetId(e.target.value);setColumns([]);}}>{datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label><label className="field"><span>{t("제목")}</span><input value={title} maxLength={120} onChange={e => setTitle(e.target.value)}/></label><FeatureSelector label={t("분석 컬럼")} options={dataset?.columns.map(c => c.name) || []} value={columns} onChange={setColumns} limit={20}/><label className="field"><span>{t("분석 요청")}</span><textarea rows={4} value={prompt} maxLength={4000} onChange={e => setPrompt(e.target.value)}/></label><p className="small-note">{t("Generate explicitly for the current filters. Reopening and shared viewing use the saved explanation.")}</p>{error && <p role="alert">{error}</p>}<div className="button-row"><button className="button" onClick={close}>{t("취소")}</button><button className="button primary" disabled={!dataset || !columns.length || !title.trim() || !prompt.trim()} onClick={() => save(datasetId,title,columns,prompt)}>{t("저장")}</button></div></section></div>;
}
