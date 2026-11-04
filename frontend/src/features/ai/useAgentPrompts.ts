import {useEffect,useRef,useState} from 'react';
import {api,post} from '../../api';
import {modelPrompts} from './agentPrompts';
/** Debounced, text-only model suggestions. Cancellation prevents stale context from appearing. */
export function useAgentPrompts(request:object,enabled:boolean,version=0) {
  const key=JSON.stringify({request,version});
  const lastStarted=useRef(0);
  const [result,setResult]=useState<{key:string;prompts:string[]}>({key:'',prompts:[]});
  useEffect(()=>{
    if(!enabled)return;
    const controller=new AbortController();
    const timer=setTimeout(()=>{
      lastStarted.current=Date.now();
      api<{prompts:string[]}>('/agent/prompts',{...post(JSON.parse(key).request),signal:controller.signal})
        .then(value=>{if(!controller.signal.aborted)setResult({key,prompts:modelPrompts(value.prompts)});})
        .catch(()=>{if(!controller.signal.aborted)setResult({key,prompts:[]});});
    },Math.max(1500,10000-(Date.now()-lastStarted.current)));
    return()=>{clearTimeout(timer);controller.abort();};
  },[key,enabled]);
  return {prompts:enabled&&result.key===key?result.prompts:[],loading:enabled&&result.key!==key};
}
