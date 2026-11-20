import type {AgentReply} from './agentContext';

export function canApplyAgentReply(reply:AgentReply|undefined,readonly:boolean,kind:string){
  return !!reply&&!reply.task_state&&!reply.observation_lost&&(!readonly||kind==='app_action');
}

/** A failed UI refresh must never turn a saved server change into a retryable model failure. */
export async function refreshAgentServices(reply:AgentReply,refresh?: (operations:string[])=>Promise<void>) {
  if(!reply.service_changes?.length||!refresh)return;
  try{await refresh(reply.service_changes);delete reply.ui_refresh_error;}
  catch{reply.ui_refresh_error=true;}
}

/** Preserve the actual applied state even when recording its receipt temporarily fails. */
export async function acknowledgeAgentActions(reply:AgentReply,acknowledge:(id:string,applicationIds:string[])=>Promise<{reply:AgentReply}|void>) {
  if(reply.task_state||reply.observation_lost)return;
  const ids=reply.proposals.filter(proposal=>proposal.applied&&proposal.execution==='apply').flatMap(proposal=>proposal.application_id?[proposal.application_id]:[]);
  if(!reply.run_id||!ids.length)return;
  try{
    const saved=await acknowledge(reply.run_id,ids);
    if(saved?.reply.applied_assets)reply.applied_assets=saved.reply.applied_assets;
    if(saved?.reply.task_references)reply.task_references=saved.reply.task_references;
    delete reply.application_ack_error;
  }
  catch{reply.application_ack_error=true;}
}
