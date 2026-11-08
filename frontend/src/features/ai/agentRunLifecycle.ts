import type {AgentRun} from './agentRuns';
import type {AgentReply} from './agentContext';
const active=new Set(['queued','submitting','running','waiting_jobs']);
export type PollDependencies={read:(id:string)=>Promise<AgentRun>;delay:(ms:number)=>Promise<void>;retryable:(error:unknown)=>boolean};
function currentReply(run:AgentRun):AgentReply {
 return {...run.reply,message:run.reply?.message||'',proposals:run.reply?.proposals||[],tools:run.reply?.tools||[],model:run.reply?.model||'',...(run.state==='cancelled'&&run.reply?.question?{question:{...run.reply.question,dismissed:true}}:{}),run_id:run.id,continuation:undefined,...(['paused','cancelled'].includes(run.state)?{task_state:run.state as 'paused'|'cancelled',task_error:run.error||undefined}:{})};
}
export class AgentObservationError extends Error {
 readonly reply:AgentReply;
 constructor(run:AgentRun){
  super('Task status could not be read. Open recent tasks instead of resubmitting the same goal.');
  this.name='AgentObservationError';this.reply={...currentReply(run),observation_lost:true};
 }
}

/** Retry only observation, never a model submission, user answer or mutation. */
export async function observeAgentRun(initial:AgentRun,signal:AbortSignal,onProgress:(reply:AgentReply)=>void,deps:PollDependencies):Promise<AgentReply>{
 let run=initial,lastProgress='';
 while(active.has(run.state)){
  signal.throwIfAborted();
  if(run.reply&&Object.keys(run.reply).length){
   const signature=JSON.stringify(run.reply);
   if(signature!==lastProgress){lastProgress=signature;onProgress({...run.reply,run_id:run.id});}
  }
  await deps.delay(700);
  for(let attempt=0;;attempt++){
   signal.throwIfAborted();
   try{run=await deps.read(run.id);break;}
   catch(error){signal.throwIfAborted();if(!deps.retryable(error))throw error;if(attempt>=2)throw new AgentObservationError(run);await deps.delay(700*2**attempt);}
  }
 }
 signal.throwIfAborted();
 return currentReply(run);
}
