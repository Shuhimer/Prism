/** Join the scheduler's first build instead of competing with it on registration. */
import {ApiError,api,post,waitJob} from '../../api';
import type {Job} from '../../types';
type BuildState={active_job:string|null;current_version_id:string|null};
export async function buildInitialManagedDataset(sourceId:string,signal:AbortSignal):Promise<string>{
 const state=()=>api<BuildState>(`/managed-sources/${sourceId}`,{signal});
 async function existing(source:BuildState):Promise<string|null>{
  if(source.active_job){
   const job=await waitJob(await api<Job>(`/jobs/${source.active_job}`,{signal}),undefined,signal);
   if(!job.result?.dataset_id)throw new Error('Dataset build completed without a dataset.');
   return String(job.result.dataset_id);
  }
  return source.current_version_id?sourceId:null;
 }
 const current=await existing(await state());if(current)return current;
 let initial:Job;
 try{initial=await api<Job>(`/managed-sources/${sourceId}/refresh`,{...post({}),signal});}
 catch(reason){
  if(!(reason instanceof ApiError)||reason.status!==409||signal.aborted)throw reason;
  // The scheduler can reserve the first job after the preceding state read.
  const concurrent=await existing(await state());if(concurrent)return concurrent;
  throw reason;
 }
 const job=await waitJob(initial,undefined,signal);
 if(!job.result?.dataset_id)throw new Error('Dataset build completed without a dataset.');
 return String(job.result.dataset_id);
}
