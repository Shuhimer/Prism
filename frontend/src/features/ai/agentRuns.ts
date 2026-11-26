import {beginAgentBrowserRun} from './agentBrowserLease';
import {api,post,ApiError} from '../../api';
import {observeAgentRun} from './agentRunLifecycle';
import type {AgentReply,ScreenContext,ConversationMessage} from './agentContext';
import type {UserAnswer} from './agentWorkflow';
import type {RunView} from './generated/runContract';
export type AgentRun=Omit<RunView,'request'|'reply'>&{request:{message:string;history?:ConversationMessage[];context:ScreenContext;user_answers:UserAnswer[];model_id?:string};reply:AgentReply};
export async function waitAgentRun(run:AgentRun,signal:AbortSignal,onProgress:(reply:AgentReply)=>void):Promise<AgentReply>{
  return observeAgentRun(run,signal,onProgress,{
    read:id=>api<AgentRun>(`/agent/runs/${id}`,{signal}),
    retryable:error=>error instanceof ApiError?[502,503,504].includes(error.status):error instanceof TypeError,
    delay:ms=>new Promise<void>((resolve,reject)=>{
      signal.throwIfAborted();
      const abort=()=>{clearTimeout(timer);signal.removeEventListener('abort',abort);reject(signal.reason);};
      const timer=setTimeout(()=>{signal.removeEventListener('abort',abort);resolve();},ms);
      signal.addEventListener('abort',abort,{once:true});
    })});
}
export async function requestAgentRun(request:Record<string,unknown>,requestId:string,signal:AbortSignal,onProgress:(reply:AgentReply)=>void,onRun:(id:string)=>void,pending?:{id:string;question_id:string;answer:string}){
  const lease=pending?undefined:await beginAgentBrowserRun();
  let run:AgentRun;
  try {run=await api<AgentRun>(pending?`/agent/runs/${pending.id}/answer`:'/agent/runs',{...post(pending?{question_id:pending.question_id,answer:pending.answer}:{request_id:requestId,request,browser_session:lease!.browserSession}),signal});}
  finally {lease?.finish();}
  onRun(run.id);
  return waitAgentRun(run,signal,onProgress);
}
