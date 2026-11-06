import {useEffect,useRef,useState} from 'react';
import {RefreshCw,Trash2} from 'lucide-react';
import {api,ApiError} from '../../api';
import {t} from '../../i18n';
import {formatDate} from '../../preferences';
import type {AgentRun} from './agentRuns';
import './agentTaskHistory.css';
const activeStates=new Set(['queued','submitting','running','waiting_jobs']);
const labels:Record<AgentRun['state'],string>={queued:'Queued',submitting:'Starting',running:'Running',waiting_jobs:'Waiting for analysis',waiting_user:'Waiting for your answer',ready:'Ready to apply',completed:'Completed',paused:'Paused',cancelled:'Cancelled'};
type HistoryRun=AgentRun&{created_at?:string;updated_at?:string};
type Props={busy:boolean;onOpen:(run:AgentRun)=>void|Promise<void>;onCancel:(run:AgentRun)=>void|Promise<void>;onDelete?:(run:AgentRun)=>void|Promise<void>;onResume?:(run:AgentRun)=>void|Promise<void>};
/** Owner/workspace-scoped history; opening the disclosure loads the latest server state. */
export function AgentTaskHistory({busy,onOpen,onCancel,onDelete,onResume}:Props){
 const [open,setOpen]=useState(false),[runs,setRuns]=useState<HistoryRun[]>([]),[loading,setLoading]=useState(false),[error,setError]=useState(''),[refresh,setRefresh]=useState(0),[acting,setActing]=useState<string|null>(null),[deleting,setDeleting]=useState<string|null>(null);
 const alive=useRef(true);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
 useEffect(()=>{
  if(!open||busy)return;
  const controller=new AbortController();setLoading(true);setError('');
  api<{runs:HistoryRun[]}>('/agent/runs',{signal:controller.signal}).then(value=>{if(!controller.signal.aborted)setRuns(value.runs);}).catch(cause=>{if(controller.signal.aborted)return;setRuns([]);setError(cause instanceof ApiError&&cause.status===403?t('Task history is unavailable for this account or workspace.'):cause instanceof ApiError&&cause.status===404?t('Task history is unavailable on this server.'):cause instanceof Error?cause.message:t('Could not load task history.'));}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
  return()=>controller.abort();
 },[open,busy,refresh]);
 async function act(run:HistoryRun,action:(run:AgentRun)=>void|Promise<void>){
  if(busy||acting)return;setActing(run.id);setError('');
  try{await action(run);if(alive.current){setDeleting(null);setRefresh(value=>value+1);}}
  catch(cause){if(alive.current){if(cause instanceof ApiError&&[403,404].includes(cause.status)){setRuns(previous=>previous.filter(item=>item.id!==run.id));setError(t('This task is no longer available or accessible.'));}else setError(cause instanceof Error?cause.message:t('The task action could not be completed.'));}}
  finally{if(alive.current)setActing(null);}
 }
 const disabled=busy||!!acting;
 return <details className="agent-task-history" onToggle={event=>{setOpen(event.currentTarget.open);setDeleting(null);}}>
  <summary>{t('Recent agent tasks')}</summary>
  {open&&<div className="agent-task-history-body">
   <div className="agent-task-history-toolbar"><span className="small-note">{t('Your tasks in this workspace')}</span><button type="button" className="icon-button" aria-label={t('Refresh task history')} title={t('Refresh task history')} disabled={disabled||loading} onClick={()=>setRefresh(value=>value+1)}><RefreshCw size={15}/></button></div>
   {error&&<p className="small-note" role="alert">{error}</p>}
   {loading&&<p className="small-note" role="status">{t('Loading task history…')}</p>}
   {!loading&&!error&&!runs.length&&<p className="small-note">{t('No saved agent tasks yet.')}</p>}
   <ul>{runs.map(run=>{
    const active=activeStates.has(run.state),canCancel=active||['waiting_user','ready','paused'].includes(run.state);
    return <li key={run.id} data-run-id={run.id}>
     <div className="agent-task-history-title"><strong title={run.request.message}>{run.request.message}</strong><span className="badge neutral">{t(labels[run.state]||run.state)}</span></div>
     <time dateTime={run.updated_at||run.created_at}>{formatDate(run.updated_at||run.created_at)}</time>
     <div className="agent-task-history-actions"><button type="button" className="text-button" disabled={disabled} onClick={()=>void act(run,onOpen)}>{t(active?'View progress':'Open task')}</button>{onResume&&run.state==='paused'&&<button type="button" className="text-button" disabled={disabled} onClick={()=>void act(run,onResume)}>{t('Resume task')}</button>}{canCancel&&<button type="button" className="text-button" disabled={disabled} onClick={()=>void act(run,onCancel)}>{t('Stop task')}</button>}{onDelete&&!active&&<button type="button" className="icon-button" aria-label={t('Delete task history')} title={t('Delete task history')} disabled={disabled} onClick={()=>setDeleting(deleting===run.id?null:run.id)}><Trash2 size={14}/></button>}</div>
     {onDelete&&deleting===run.id&&<div className="agent-task-history-confirm"><p>{t('Delete this task history? Created datasets and dashboards are kept.')}</p><button type="button" className="text-button" disabled={disabled} onClick={()=>void act(run,onDelete)}>{t('Delete history')}</button><button type="button" className="text-button" disabled={disabled} onClick={()=>setDeleting(null)}>{t('Keep history')}</button></div>}
    </li>;
   })}</ul>
  </div>}
 </details>;
}
