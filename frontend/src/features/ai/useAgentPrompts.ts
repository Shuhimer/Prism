import {useEffect,useRef,useState} from 'react';
import {api,post} from '../../api';
import {promptResult,type PromptResult} from './agentPrompts';

const MAX_CACHE_ENTRIES=8;
const CACHE_MS=60_000;
type Settled=PromptResult|{status:'failed';items:[]};
type Entry={result:Settled;expires:number;latency:number};
type PromptState={status:'idle'|'loading'|'ready'|'empty'|'failed';items:PromptResult['items'];latency?:number};

/** Keep a same-scope request when the panel closes and cancel it when its scope changes. */
export function useAgentPrompts(key:string,options:{open:boolean;canRefresh:boolean}) {
  const cache=useRef(new Map<string,Entry>());
  const active=useRef<{key:string;controller:AbortController;automatic:boolean}|null>(null);
  const [,redraw]=useState(0);
  const [explicit,setExplicit]=useState<{key:string|null;attempt:number}>({key:'',attempt:0});
  const {open,canRefresh}=options;
  const entry=cache.current.get(key);
  const current=entry&&entry.expires>Date.now()?entry:undefined;
  const force=explicit.key===null||!!key&&explicit.key===key;

  useEffect(()=>{
    setExplicit(previous=>previous.key&&previous.key!==key?{...previous,key:''}:previous);
    return()=>{
      active.current?.controller.abort();
      active.current=null;
    };
  },[key]);

  useEffect(()=>{
    if(canRefresh||!active.current?.automatic)return;
    active.current.controller.abort();
    active.current=null;
    redraw(value=>value+1);
  },[canRefresh]);

  useEffect(()=>{
    if(!key||!open||(!force&&!canRefresh)||current||active.current?.key===key)return;
    const timer=window.setTimeout(()=>{
      const controller=new AbortController();
      active.current={key,controller,automatic:!force};
      if(force)setExplicit(previous=>previous.attempt===explicit.attempt?{...previous,key:''}:previous);
      const started=performance.now();
      redraw(value=>value+1);
      const settle=(result:Settled)=>{
        if(controller.signal.aborted)return;
        active.current=null;
        cache.current.delete(key);
        cache.current.set(key,{result,expires:Date.now()+CACHE_MS,latency:performance.now()-started});
        if(cache.current.size>MAX_CACHE_ENTRIES)cache.current.delete(cache.current.keys().next().value!);
        redraw(value=>value+1);
      };
      api<Parameters<typeof promptResult>[0]>('/agent/prompts',{...post(JSON.parse(key).request),signal:controller.signal})
        .then(promptResult).then(settle).catch(()=>settle({status:'failed',items:[]}));
    },force?0:350);
    return()=>window.clearTimeout(timer);
  },[key,open,canRefresh,force,explicit.attempt,current]);

  function requestNow(retry=false){
    if(active.current?.key===key)return;
    const saved=cache.current.get(key);
    if(retry&&saved?.result.status==='failed')cache.current.delete(key);
    else if(saved&&saved.expires>Date.now())return;
    setExplicit(previous=>({key:key||null,attempt:previous.attempt+1}));
  }

  const state:PromptState=current?{...current.result,latency:current.latency}:
    {status:key&&(active.current?.key===key||(open&&(force||canRefresh)))?'loading':'idle',items:[]};
  return {...state,requestNow};
}
