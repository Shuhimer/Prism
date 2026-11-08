import {useEffect,useRef,useState} from 'react';
import {api} from '../../api';
/** Remember explicit selection per account/workspace in this browser tab, not credentials. */
export function useAgentModelSelection(){
 const [modelId,setValue]=useState(''),[ready,setReady]=useState(false),[failed,setFailed]=useState(false),[retry,setRetry]=useState(0);
 const key=useRef<string|null>(null),manual=useRef(false),latest=useRef('');
 useEffect(()=>{
  const controller=new AbortController();setFailed(false);
  api<{workspace:string;subject:string}>('/me',{signal:controller.signal}).then(profile=>{
   if(controller.signal.aborted)return;
   key.current='prism.agent.model.v1:'+JSON.stringify([profile.workspace,profile.subject]);
   if(!manual.current){let saved='';try{saved=sessionStorage.getItem(key.current)||'';}catch{/* Tab storage is optional. */}setValue(saved);}
   if(manual.current)try{sessionStorage.setItem(key.current,latest.current);}catch{/* Storage is optional. */}
   setReady(true);
  }).catch(()=>{if(!controller.signal.aborted&&!manual.current)setFailed(true);/* Preserve the saved choice until retry; an explicit manual choice is still allowed. */});
  return()=>controller.abort();
 },[retry]);
 function setModelId(value:string){setFailed(false);manual.current=true;latest.current=value;setValue(value);setReady(true);if(key.current)try{sessionStorage.setItem(key.current,value);}catch{/* Selection is retained while mounted. */}}
 return {modelId,setModelId,modelReady:ready,modelPreferenceFailed:failed,retryModelPreference:()=>setRetry(value=>value+1)};
}
