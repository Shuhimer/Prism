import type {AgentRun} from './agentRuns';
import type {AgentReply} from './agentContext';
const active=new Set(['queued','submitting','running','waiting_jobs']);
export type PollDependencies={read:(id:string)=>Promise<AgentRun>;delay:(ms:number)=>Promise<void>;retryable:(error:unknown)=>boolean};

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
   catch(error){signal.throwIfAborted();if(attempt>=2||!deps.retryable(error))throw error;await deps.delay(700*2**attempt);}
  }
 }
 signal.throwIfAborted();
 return {...run.reply,message:run.reply?.message||'',proposals:run.reply?.proposals||[],tools:run.reply?.tools||[],model:run.reply?.model||'',...(run.state==='cancelled'&&run.reply?.question?{question:{...run.reply.question,dismissed:true}}:{}),run_id:run.id,continuation:undefined,...(['paused','cancelled'].includes(run.state)?{task_state:run.state as 'paused'|'cancelled',task_error:run.error||undefined}:{})};
}
