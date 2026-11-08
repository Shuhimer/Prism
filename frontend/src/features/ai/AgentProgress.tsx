import {t} from '../../i18n';
export type AgentProgressEvent={id:string;phase:string;summary:string;tool?:string;steps?:string[]};
/** Public plans and execution receipts, never hidden model reasoning. */
export function AgentProgress({events,questionSettled=false,settled=false}:{events:AgentProgressEvent[];questionSettled?:boolean;settled?:boolean}){
  if(!events.length)return null;
  const latest=events[events.length-1];
  return <>{!settled&&latest.phase!=='complete'&&!(questionSettled&&latest.phase==='waiting_user')&&<p className="small-note agent-progress-status">{t(latest.summary)}</p>}<details className="agent-execution"><summary>{t('Task plan and execution')} · {events.length}</summary><ol>{events.map(event=><li key={event.id} data-phase={event.phase}>{event.tool&&<strong>{event.tool} · </strong>}{t(event.summary)}{event.steps&&<ol>{event.steps.map((step,index)=><li key={index}>{step}</li>)}</ol>}</li>)}</ol></details></>;
}
