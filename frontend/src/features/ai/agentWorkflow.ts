import type {AgentReply,ScreenContext} from './agentContext';
type Request={message:string;context:ScreenContext;history:{role:'user'|'assistant';content:string}[];apply_changes:boolean;model_id?:string;images?:string[]};
type Dependencies={request:(body:Request&{continue_analysis:boolean;continuation_round:number},onProgress?:(events:NonNullable<AgentReply['progress']>)=>void)=>Promise<AgentReply>;wait:(id:string)=>Promise<void>;ensureCurrent:()=>void;progress:(reply:AgentReply)=>void;liveProgress?:(events:NonNullable<AgentReply['progress']>)=>void};
/** Yield analysis workers, wait on the client, then resume the original user goal. */
export async function runAgentWorkflow(initial:Request,deps:Dependencies):Promise<AgentReply>{
  const jobs=new Map<string,NonNullable<AgentReply['analysis_jobs']>[number]>();
  const tools:AgentReply['tools']=[];
  const progress:NonNullable<AgentReply['progress']>=[];
  let modelId=initial.model_id;
  let known=[...(initial.context.analysis_job_ids||[])];
  for(let round=0;round<=3;round++){
    deps.ensureCurrent();
    const reply=await deps.request({...initial,model_id:modelId,history:progress.length?[...initial.history.slice(-11),{role:'assistant',content:('Public execution context (plans are intentions, receipts are tool observations): '+JSON.stringify(progress.slice(-24))).slice(0,8000)}]:initial.history,context:{...initial.context,analysis_job_ids:known.slice(-12)},continue_analysis:initial.apply_changes,continuation_round:round},events=>deps.liveProgress?.([...progress,...events]));
    if(!modelId&&reply.model_id)modelId=reply.model_id;
    for(const job of reply.analysis_jobs||[])jobs.set(job.id,job);
    tools.push(...reply.tools);
    progress.push(...reply.progress||[]);
    const merged={...reply,progress:[...progress],analysis_jobs:[...jobs.values()],tools:[...tools]};
    if(!reply.continuation)return merged;
    if(!initial.apply_changes||round===3||!reply.continuation.job_ids.length||reply.continuation.job_ids.some(id=>!jobs.has(id)))throw new Error('Automatic workflow limit reached. Completed analyses remain available.');
    deps.progress(merged);
    deps.ensureCurrent();
    await Promise.all(reply.continuation.job_ids.map(deps.wait));
    deps.ensureCurrent();
    known=[...new Set([...known,...reply.continuation.job_ids])];
  }
  throw new Error('Automatic workflow limit reached. Completed analyses remain available.');
}
