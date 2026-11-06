import {api,post} from '../../api';
import type {AgentReply,ScreenContext} from './agentContext';
import type {UserAnswer} from './agentWorkflow';
import type {RunView} from './generated/runContract';
export type AgentRun=Omit<RunView,'request'|'reply'>&{request:{message:string;context:ScreenContext;user_answers:UserAnswer[];model_id?:string};reply:AgentReply};
export async function waitAgentRun(run:AgentRun,signal:AbortSignal,onProgress:(reply:AgentReply)=>void):Promise<AgentReply>{
  while(['queued','submitting','running','waiting_jobs'].includes(run.state)){
    signal.throwIfAborted();
    if(run.reply?.progress?.length)onProgress(run.reply);
    await new Promise<void>((resolve,reject)=>{
      const abort=()=>{clearTimeout(timer);reject(signal.reason);};
      const timer=setTimeout(()=>{signal.removeEventListener('abort',abort);resolve();},700);
      signal.addEventListener('abort',abort,{once:true});
    });
    run=await api<AgentRun>(`/agent/runs/${run.id}`,{signal});
  }
  if(run.state==='paused'||run.state==='cancelled')throw new Error(run.error||'Agent task stopped. Completed results are retained.');
  // Continuations belong to the server coordinator, not the browser loop.
  return {...run.reply,run_id:run.id,continuation:undefined};
}
export async function requestAgentRun(request:Record<string,unknown>,requestId:string,signal:AbortSignal,onProgress:(reply:AgentReply)=>void,onRun:(id:string)=>void,pending?:{id:string;question_id:string;answer:string}){
  const run=await api<AgentRun>(pending?`/agent/runs/${pending.id}/answer`:'/agent/runs',{...post(pending?{question_id:pending.question_id,answer:pending.answer}:{request_id:requestId,request}),signal});
  onRun(run.id);
  return waitAgentRun(run,signal,onProgress);
}
