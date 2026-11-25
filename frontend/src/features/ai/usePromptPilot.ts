import {useEffect,useRef} from 'react';
import {api,post} from '../../api';

type Stage='dataset_exploration'|'analysis_result'|'dashboard_chart';
const kinds=new Set(['reveal','shown','chosen','completed','empty','failed']);

function record(stage:Stage,event:string,duration:number){
  const duration_ms=Math.max(0,Math.min(86400000,Math.round(duration)));
  void api('/agent/next-question-events',post({event,stage,duration_ms})).catch(()=>{});
}

/** An opportunity starts on the eligible workspace screen even when chat is closed. */
export function usePromptPilot(stage:Stage|undefined,key:string){
  const visit=useRef<{key:string;start:number;completed:boolean}|undefined>(undefined);
  useEffect(()=>{
    if(!stage){visit.current=undefined;return;}
    if(visit.current?.key!==key){
      visit.current={key,start:performance.now(),completed:false};
      record(stage,'opportunity',0);
    }
    function track(event:Event){
      const detail=(event as CustomEvent).detail;
      const current=visit.current;
      if(!stage||!current||current.key!==key||detail?.stage!==stage||!kinds.has(detail.event))return;
      if(detail.event==='completed'){
        if(current.completed)return;
        current.completed=true;
        record(stage,detail.event,performance.now()-current.start);
      }else record(stage,detail.event,Number.isFinite(detail.duration_ms)?detail.duration_ms:0);
    }
    window.addEventListener('prism:next-question-metric',track);
    return ()=>window.removeEventListener('prism:next-question-metric',track);
  },[stage,key]);
}
