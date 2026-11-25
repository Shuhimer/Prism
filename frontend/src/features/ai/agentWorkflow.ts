import type {AgentReply,ScreenContext} from './agentContext';
export type UserAnswer={question_id:string;question:string;answer:string};
type Request={prompt_receipt?:boolean;task_references?:Record<string,unknown>;task_summary?:string;user_answers?:UserAnswer[];message:string;context:ScreenContext;history:{role:'user'|'assistant';content:string}[];apply_changes:boolean;app_changes?:boolean;model_id?:string;images?:string[]};
type Dependencies={request:(body:Request&{continue_analysis:boolean;continuation_round:number},onProgress?:(events:NonNullable<AgentReply['progress']>)=>void)=>Promise<AgentReply>;wait:(id:string)=>Promise<void>;ensureCurrent:()=>void;progress:(reply:AgentReply)=>void;liveProgress?:(events:NonNullable<AgentReply['progress']>)=>void};
/** Yield analysis workers, wait on the client, then resume the original user goal. */
export async function runAgentWorkflow(initial:Request,deps:Dependencies):Promise<AgentReply>{
  const jobs=new Map<string,NonNullable<AgentReply['analysis_jobs']>[number]>();
  const tools:AgentReply['tools']=[];
  const promptReceipts=new Map<string,NonNullable<AgentReply['prompt_receipts']>[number]>();
  const progress:NonNullable<AgentReply['progress']>=[];
  let modelId=initial.model_id;
  let taskSummary=initial.task_summary;
  let history=initial.history;
  let references=initial.task_references;
  let known=[...(initial.context.analysis_job_ids||[])];
  if(initial.user_answers?.length){deps.ensureCurrent();await Promise.all(known.map(deps.wait));deps.ensureCurrent();}
  for(let round=0;round<=8;round++){
    deps.ensureCurrent();
    const reply=await deps.request({...initial,task_references:references,task_summary:taskSummary,model_id:modelId,history:progress.length?[...history.slice(-511),{role:'assistant',content:('Public execution context (plans are intentions, receipts are tool observations): '+JSON.stringify(progress.slice(-24))).slice(0,8000)}]:history,context:{...initial.context,analysis_job_ids:known.slice(-32)},continue_analysis:initial.apply_changes,continuation_round:round},events=>deps.liveProgress?.([...progress,...events]));
    if(reply.task_summary){
      if(reply.task_summary!==taskSummary||reply.progress?.some(event=>event.phase==='compacting'))history=[];
      taskSummary=reply.task_summary;
    }
    if(reply.task_references)references=reply.task_references;
    if(!modelId&&reply.model_id)modelId=reply.model_id;
    for(const job of reply.analysis_jobs||[])jobs.set(job.id,job);
    tools.push(...reply.tools);
    progress.push(...reply.progress||[]);
    for(const receipt of reply.prompt_receipts||[])if(promptReceipts.size<100)promptReceipts.set(JSON.stringify(receipt),receipt);
    const merged={...reply,prompt_receipts:promptReceipts.size?[...promptReceipts.values()]:undefined,progress:[...progress],analysis_jobs:[...jobs.values()],tools:[...tools]};
    if(!reply.continuation)return merged;
    if(!initial.apply_changes||round===8||!reply.continuation.job_ids.length||reply.continuation.job_ids.some(id=>!jobs.has(id)))throw new Error('Automatic workflow limit reached. Completed analyses remain available.');
    deps.progress(merged);
    deps.ensureCurrent();
    await Promise.all(reply.continuation.job_ids.map(deps.wait));
    deps.ensureCurrent();
    known=[...new Set([...known,...reply.continuation.job_ids])];
  }
  throw new Error('Automatic workflow limit reached. Completed analyses remain available.');
}
