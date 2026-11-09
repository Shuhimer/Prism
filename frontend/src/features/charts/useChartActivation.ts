import {useEffect,useState,type RefObject} from 'react';
/** Defer only initial paint. Once visible, retain the live chart and interactions. */
export function useChartActivation(node:RefObject<HTMLDivElement|null>,defer:boolean) {
  const [active,setActive]=useState(()=>!defer||typeof IntersectionObserver==='undefined');
  useEffect(()=>{
    if(active)return;
    if(!defer){setActive(true);return;}
    const element=node.current;if(!element)return;
    const wake=()=>setActive(true);
    const observer=new IntersectionObserver(entries=>{if(entries.some(entry=>entry.isIntersecting))wake();},{rootMargin:'200px'});
    observer.observe(element);element.addEventListener('prism-render-chart',wake);
    return()=>{observer.disconnect();element.removeEventListener('prism-render-chart',wake);};
  },[active,defer,node]);
  return active;
}
