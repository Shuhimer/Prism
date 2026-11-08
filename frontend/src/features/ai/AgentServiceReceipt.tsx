import {t} from '../../i18n';
import type {AgentReply} from './agentContext';
/** Submission is evidence of a queued job, never evidence that its result completed. */
export function AgentServiceReceipt({reply}:{reply:AgentReply}){
 if(!reply.service_changes?.length)return null;
 return <><p className="agent-action-status" role="status">{reply.service_jobs?.length?t('Background tasks submitted.'):t('App request applied.')}</p>
 {!!reply.service_jobs?.length&&<details><summary>{t('Submitted background tasks')}</summary><ul>{reply.service_jobs.map(job=><li key={job.id}>{job.kind} · {t(job.status)} · <code>{job.id}</code></li>)}</ul></details>}</>;
}
