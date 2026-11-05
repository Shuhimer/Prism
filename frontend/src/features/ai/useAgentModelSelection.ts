import {useEffect,useRef,useState} from 'react';
import {api} from '../../api';
/** Remember explicit selection per account/workspace in this browser tab, not credentials. */
export function useAgentModelSelection(){
 const [modelId,setValue]=useState(''),[ready,setReady]=useState(false);
 const key=useRef<string|null>(null),manual=useRef(false),latest=useRef('');
 useEffect(()=>{
  const controller=new AbortController();
  api<{workspace:string;subject:string}>('/me',{signal:controller.signal}).then(profile=>{
   if(controller.signal.aborted)return;
   key.current='prism.agent.model.v1:'+JSON.stringify([profile.workspace,profile.subject]);
   if(!manual.current){let saved='';try{saved=sessionStorage.getItem(key.current)||'';}catch{/* Tab storage is optional. */}setValue(saved);}
   if(manual.current)try{sessionStorage.setItem(key.current,latest.current);}catch{/* Storage is optional. */}
   setReady(true);
  }).catch(()=>{/* Do not start auto-routing before a saved preference can be read. A manual choice still works. */});
  return()=>controller.abort();
 },[]);
 function setModelId(value:string){manual.current=true;latest.current=value;setValue(value);setReady(true);if(key.current)try{sessionStorage.setItem(key.current,value);}catch{/* Selection is retained while mounted. */}}
 return {modelId,setModelId,modelReady:ready};
}
