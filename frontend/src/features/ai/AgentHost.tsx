import {useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {createPortal} from 'react-dom';
import {Maximize2,Minimize2} from 'lucide-react';
import {t} from '../../i18n';
import './agentHost.css';
type Mode='dock'|'float'|'window';
/** Move one portal container between hosts without remounting the live conversation. */
export function AgentHost({children,onClose}:{onClose:()=>void;children:(controls:ReactNode,headerControls:ReactNode)=>ReactNode}){
 const [expanded,setExpanded]=useState(false);
 const [mode,setMode]=useState<Mode>(()=>{try{return localStorage.getItem('prism.agent.display')==='float'?'float':'dock';}catch{return 'dock';}});
 const [error,setError]=useState('');
 const [container]=useState(()=>{const node=document.createElement('div');node.className='agent-host';return node;});
 const closeRef=useRef(onClose);closeRef.current=onClose;
 const slot=useRef<HTMLDivElement>(null),popup=useRef<Window|null>(null),cleanup=useRef<()=>void>(()=>{});
 useLayoutEffect(()=>{if(mode!=='window')slot.current?.append(container);},[mode,container]);
 useLayoutEffect(()=>{
  const viewport=window.visualViewport,node=slot.current;
  if(!expanded||!viewport||!node)return;
  const resize=()=>{node.style.setProperty('--agent-viewport-height',`${viewport.height}px`);node.style.setProperty('--agent-viewport-top',`${viewport.offsetTop}px`);};
  resize();viewport.addEventListener('resize',resize);viewport.addEventListener('scroll',resize);
  return()=>{viewport.removeEventListener('resize',resize);viewport.removeEventListener('scroll',resize);node.style.removeProperty('--agent-viewport-height');node.style.removeProperty('--agent-viewport-top');};
 },[expanded]);
 useEffect(()=>()=>{cleanup.current();popup.current?.close();container.remove();},[container]);
 function change(next:Mode){
  setExpanded(false);
  if(next==='window'){
   const child=window.open('','prism-agent','popup,width=500,height=850');
   if(!child){setError(t('Popup blocked. Allow popups or use the side panel.'));return;}
   child.document.title=t('AI 에이전트');child.document.body.replaceChildren(container);
   child.document.head.replaceChildren(...[...document.querySelectorAll('style,link[rel="stylesheet"]')].map(node=>node.cloneNode(true)));
   const sync=()=>{child.document.documentElement.dataset.theme=document.documentElement.dataset.theme||'';child.document.documentElement.lang=document.documentElement.lang;child.document.documentElement.dir=document.documentElement.dir;};sync();
   child.document.title=t('AI 에이전트');
   const observer=new MutationObserver(sync);observer.observe(document.documentElement,{attributes:true});
   const dock=()=>{cleanup.current();cleanup.current=()=>{};slot.current?.append(container);popup.current=null;closeRef.current();};
   const watch=setInterval(()=>{if(child.closed)dock();},300);
   const parentClose=()=>child.close();child.addEventListener('beforeunload',dock);window.addEventListener('beforeunload',parentClose);
   cleanup.current=()=>{clearInterval(watch);observer.disconnect();child.removeEventListener('beforeunload',dock);window.removeEventListener('beforeunload',parentClose);};
   popup.current=child;child.focus();
  }else{cleanup.current();cleanup.current=()=>{};slot.current?.append(container);popup.current?.close();popup.current=null;}
  setError('');setMode(next);try{localStorage.setItem('prism.agent.display',next==='window'?'dock':next);}catch{/* Optional preference. */}
 }
 const controls=<span className="agent-display-controls"><select className="agent-display-mode" aria-label={t('Agent display mode')} value={mode} onChange={event=>change(event.target.value as Mode)}><option value="dock">{t('Side panel')}</option><option value="float">{t('Floating')}</option><option value="window">{t('Separate window')}</option></select>{error&&<small className="agent-display-warning" role="alert">{error}</small>}</span>;
 const headerControls=mode!=='window'?<button type="button" className="icon-button agent-expand-control" aria-label={t(expanded?'Restore chat size':'Expand chat')} title={t(expanded?'Restore chat size':'Expand chat')} aria-pressed={expanded} onClick={()=>setExpanded(value=>!value)}>{expanded?<Minimize2 size={17}/>:<Maximize2 size={17}/>}</button>:null;
 return <><div className="agent-host-slot" data-mode={mode} data-expanded={expanded} ref={slot}/>{createPortal(children(controls,headerControls),container)}</>;
}
