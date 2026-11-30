import {chartColumns} from './builderContract';
import {api,ApiError,post} from '../../api';
import {selectedWorkspace} from '../home/workspaceUrl';
import type {ChartConfig,ChartResult,Dataset} from '../../types';

type Computation=ReturnType<typeof import('./builderContract').chartComputation>;
type Item={config:Computation; signal:AbortSignal; resolve:(value:ChartResult)=>void; reject:(reason:unknown)=>void; abort:()=>void; cancelQueued?:()=>void};
type BatchResult={results:({value:ChartResult}|{error:string})[]};
type PendingQueue={items:Set<Item>;timer:ReturnType<typeof setTimeout>};
const queues=new Map<string,PendingQueue>();
// Limit all preview requests, including retries, so a large dashboard cannot
// overwhelm the browser or server. Singles take priority for interactive edits.
const MAX_IN_FLIGHT=4;
type Job={datasetId:string;workspace:string;items:Item[];priority:boolean};
const jobs:Job[]=[];
let inFlight=0;
const aborted=()=>new DOMException('Aborted','AbortError');
const stable=(value:unknown)=>JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);

/** Only combine requests with the same non-axis computation and query scope. */
export function previewBatchKey(dataset:Dataset,version:string,config:ChartConfig,computation:Computation,workspace:string):string|null {
 const extra=config as unknown as Record<string,unknown>;
 if(config.kind!=='scatter'||(config.point_mode||'sample')!=='sample'||(config.max_points??5000)>5000||!chartColumns(dataset).get(config.x)?.numeric||!chartColumns(dataset).get(config.y)?.numeric||!['auto','value'].includes(config.x_type||'auto')||(config.time_unit||'raw')!=='raw'||config.metric||config.group||config.size||config.measures?.length||config.dimensions?.length||config.filter_column||config.cross_filters?.length||(Array.isArray(extra.related_filters)&&extra.related_filters.length>0)||extra.relationship_revision!=null)return null;
 const {y:_y,...scope}=computation as Record<string,unknown>;
 return stable([dataset.id,version,workspace,scope]);
}
function path(datasetId:string,workspace:string,endpoint:string){
 return `/datasets/${encodeURIComponent(datasetId)}/${endpoint}${workspace?`?__workspace=${encodeURIComponent(workspace)}`:''}`;
}
function single(datasetId:string,workspace:string,item:Item){
 return api<ChartResult>(path(datasetId,workspace,'chart'),{...post({...item.config,preview_only:true}),signal:item.signal});
}
function settle(item:Item,action:()=>void){item.signal.removeEventListener('abort',item.abort);if(!item.signal.aborted)action();}
function enqueue(datasetId:string,workspace:string,items:Item[],priority=false){
 const job={datasetId,workspace,items,priority};
 items.forEach(item=>{item.cancelQueued=()=>{
  if(job.items.every(entry=>entry.signal.aborted)){const index=jobs.indexOf(job);if(index>=0)jobs.splice(index,1);}
 };});
 const position=priority?jobs.findIndex(queued=>!queued.priority):-1;
 if(position<0)jobs.push(job);else jobs.splice(position,0,job);
 pump();
}
function pump(){
 while(inFlight<MAX_IN_FLIGHT&&jobs.length){
  const job=jobs.shift()!;
  job.items.forEach(item=>{item.cancelQueued=undefined;});
  const live=job.items.filter(item=>!item.signal.aborted);
  if(!live.length)continue;
  if(!job.workspace&&selectedWorkspace()!==job.workspace){live.forEach(item=>settle(item,()=>item.reject(aborted())));continue;}
  inFlight++;
  void dispatch(job.datasetId,job.workspace,live).finally(()=>{inFlight--;pump();});
 }
}
async function dispatch(datasetId:string,workspace:string,live:Item[]){
 if(live.length===1){
  const item=live[0];
  try{const value=await single(datasetId,workspace,item);settle(item,()=>item.resolve(value));}
  catch(error){settle(item,()=>item.reject(error));}
  return;
 }
 const controller=new AbortController();
 const check=()=>{if(live.every(item=>item.signal.aborted))controller.abort();};
 live.forEach(item=>item.signal.addEventListener('abort',check,{once:true}));
 try{
  const response=await api<BatchResult>(path(datasetId,workspace,'chart-previews'),{...post({charts:live.map(item=>item.config)}),signal:controller.signal});
  if(!Array.isArray(response.results)||response.results.length!==live.length)throw new Error('Invalid chart preview response');
  response.results.forEach((result,index)=>settle(live[index],()=>{'value' in result?live[index].resolve(result.value):live[index].reject(new Error(result.error));}));
 }catch(error){
  if(error instanceof ApiError&&error.status===413&&(!workspace&&selectedWorkspace()!==workspace))live.forEach(item=>settle(item,()=>item.reject(aborted())));
  else if(error instanceof ApiError&&error.status===413)live.filter(item=>!item.signal.aborted).forEach(item=>enqueue(datasetId,workspace,[item]));
  else live.forEach(item=>settle(item,()=>item.reject(error)));
 }finally{live.forEach(item=>item.signal.removeEventListener('abort',check));}
}
export function requestChartPreview(dataset:Dataset,version:string,config:ChartConfig,computation:Computation,signal:AbortSignal):Promise<ChartResult>{
 const workspace=selectedWorkspace(),key=previewBatchKey(dataset,version,config,computation,workspace);
 return new Promise((resolve,reject)=>{
  if(signal.aborted){reject(aborted());return;}
  const item:Item={config:computation,signal,resolve,reject,abort:()=>{item.cancelQueued?.();reject(aborted());}};
  signal.addEventListener('abort',item.abort,{once:true});
  if(!key){enqueue(dataset.id,workspace,[item],true);return;}
  let pending=queues.get(key);
  if(!pending){
   const queue:PendingQueue={items:new Set(),timer:setTimeout(()=>{
    queues.delete(key);const live=Array.from(queue.items);
    live.forEach(entry=>{entry.cancelQueued=undefined;});
    for(let index=0;index<live.length;index+=4)enqueue(dataset.id,workspace,live.slice(index,index+4));
   },0)};
   queues.set(key,queue);pending=queue;
  }
  const queue=pending;queue.items.add(item);
  item.cancelQueued=()=>{queue.items.delete(item);if(!queue.items.size){clearTimeout(queue.timer);queues.delete(key);}};
 });
}
