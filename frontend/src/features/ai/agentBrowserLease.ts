import {selectedWorkspace} from '../home/workspaceUrl';
import {uuid} from '../../types';

const sessionKey='prism.agent.browser-session',usedKey='prism.agent.browser-session-used';
const startedEvent='prism-agent-run-started';
const memoryWorkspaces=new Set<string>(),pendingStarts=new Map<string,number>(),generations=new Map<string,number>();
let sessionPromise:Promise<string>|undefined;
let ownershipChannel:BroadcastChannel|undefined;
function saveWorkspaces(){try{sessionStorage.setItem(usedKey,JSON.stringify([...memoryWorkspaces]));}catch{/* Storage is optional. */}}
function loadWorkspaces(){try{const saved=JSON.parse(sessionStorage.getItem(usedKey)||'[]');if(Array.isArray(saved))for(const value of saved)if(typeof value==='string')memoryWorkspaces.add(value);}catch{/* Storage is optional. */}}
function replaceSession():string {const value=uuid();memoryWorkspaces.clear();try{sessionStorage.setItem(sessionKey,value);sessionStorage.removeItem(usedKey);}catch{/* Storage is optional. */}return value;}

/** Hold a per-session lock for this document, so copied tab storage cannot renew its opener's work. */
export function agentBrowserSession():Promise<string> {
 if(sessionPromise)return sessionPromise;
 sessionPromise=(async()=>{
  let candidate:string|null=null;
  try{candidate=sessionStorage.getItem(sessionKey);}catch{/* Storage is optional. */}
  if(!candidate||!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(candidate))candidate=replaceSession();
  let locked=false;
  if(navigator.locks){
   for(;;){
    const id=candidate;
    const acquired=await new Promise<boolean|null>(resolve=>{
     try {void navigator.locks.request('prism-agent-session:'+id,{ifAvailable:true},async lock=>{
      resolve(!!lock);
      if(lock)await new Promise<void>(release=>window.addEventListener('pagehide',()=>release(),{once:true}));
     }).catch(()=>resolve(null));}catch{resolve(null);}
    });
    if(acquired===null)break;
    if(acquired){locked=true;break;}
    candidate=replaceSession();
   }
  }
  if(!locked&&typeof BroadcastChannel!=='undefined'){
   try {
    // Existing tabs answer a claim before this document uses a copied session.
    ownershipChannel=new BroadcastChannel('prism-agent-session-ownership');
    const channel=ownershipChannel;
    let current=candidate;
    channel.addEventListener('message',event=>{if(event.data?.claim===current)channel.postMessage({owned:current});});
    for(;;){
     let claimed=false;
     const listen=(event:MessageEvent)=>{if(event.data?.owned===current)claimed=true;};
     channel.addEventListener('message',listen);channel.postMessage({claim:current});
     await new Promise(resolve=>setTimeout(resolve,150));channel.removeEventListener('message',listen);
     if(!claimed)break;
     current=replaceSession();
    }
    candidate=current;
   } catch {candidate=replaceSession();} // Without coordination, isolate this document.
  }else if(!locked){candidate=replaceSession();}
  loadWorkspaces();return candidate;
 })();
 return sessionPromise;
}
function changed(workspace:string){generations.set(workspace,(generations.get(workspace)||0)+1);}
/** Register before the POST so a concurrent zero-count heartbeat cannot drop the lease. */
export async function beginAgentBrowserRun():Promise<{browserSession:string;finish:()=>void}>{
 const browserSession=await agentBrowserSession(),workspace=selectedWorkspace();
 memoryWorkspaces.add(workspace);pendingStarts.set(workspace,(pendingStarts.get(workspace)||0)+1);changed(workspace);saveWorkspaces();
 window.dispatchEvent(new Event(startedEvent));
 let finished=false;
 return {browserSession,finish:()=>{if(finished)return;finished=true;pendingStarts.set(workspace,(pendingStarts.get(workspace)||1)-1);changed(workspace);window.dispatchEvent(new Event(startedEvent));}};
}

/** Kept outside the chat panel so closing it does not abandon a running task. */
export function startAgentBrowserHeartbeat():()=>void {
 let stopped=false;
 const inFlight=new Set<string>(),controller=new AbortController();
 const beat=()=>{void agentBrowserSession().then(browserSession=>{
  if(stopped)return;
  for(const workspace of memoryWorkspaces){
   if(inFlight.has(workspace))continue;
   inFlight.add(workspace);const generation=generations.get(workspace)||0;
   const query=workspace?'?'+new URLSearchParams({__workspace:workspace}):'';
   void fetch('/api/agent/runs/browser-heartbeat'+query,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({browser_session:browserSession}),signal:AbortSignal.any([controller.signal,AbortSignal.timeout(10000)])})
    .then(response=>{if(!response.ok)return;const count=response.headers.get('X-Prism-Browser-Runs');if(count==='0'&&!pendingStarts.get(workspace)&&(generations.get(workspace)||0)===generation){memoryWorkspaces.delete(workspace);saveWorkspaces();}})
    .catch(()=>{/* A later heartbeat retries without resubmitting a task. */}).finally(()=>{inFlight.delete(workspace);});
  }
 });};
 const visibility=()=>{if(!document.hidden)beat();};
 const pageShow=(event:PageTransitionEvent)=>{if(event.persisted){sessionPromise=undefined;memoryWorkspaces.clear();ownershipChannel?.close();ownershipChannel=undefined;beat();}};
 window.addEventListener('pageshow',pageShow);window.addEventListener(startedEvent,beat);window.addEventListener('online',beat);document.addEventListener('visibilitychange',visibility);
 const timer=window.setInterval(beat,20000);beat();
 return()=>{stopped=true;controller.abort();window.clearInterval(timer);window.removeEventListener('pageshow',pageShow);window.removeEventListener(startedEvent,beat);window.removeEventListener('online',beat);document.removeEventListener('visibilitychange',visibility);};
}
