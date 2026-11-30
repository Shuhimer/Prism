import {useEffect,useLayoutEffect,useRef,useState,type ReactNode,type PointerEvent as ReactPointerEvent,type KeyboardEvent as ReactKeyboardEvent} from 'react';
import {createPortal} from 'react-dom';
import {Maximize2,Minimize2} from 'lucide-react';
import {t} from '../../i18n';
import './agentHost.css';
type Mode='dock'|'float'|'window';
const WIDTH_KEY='prism.agent.dockWidth';
const MIN_WIDTH=360;
const maxDockWidth=()=>Math.max(MIN_WIDTH,window.innerWidth-360);
const clampWidth=(width:number)=>Math.min(maxDockWidth(),Math.max(MIN_WIDTH,width));
/** Move one portal container between hosts without remounting the live conversation. */
export function AgentHost({children,onClose}:{onClose:()=>void;children:(controls:ReactNode,headerControls:ReactNode)=>ReactNode}){
 const [expanded,setExpanded]=useState(false);
 const [mode,setMode]=useState<Mode>(()=>{try{return localStorage.getItem('prism.agent.display')==='float'?'float':'dock';}catch{return 'dock';}});
 const [error,setError]=useState('');
 const [preferredWidth,setPreferredWidth]=useState<number|null>(()=>{try{const raw=localStorage.getItem(WIDTH_KEY);const value=raw===null?NaN:Number(raw);return Number.isFinite(value)&&value>=MIN_WIDTH?value:null;}catch{return null;}});
 const [viewportWidth,setViewportWidth]=useState(()=>window.innerWidth);
 const drag=useRef<{pointerId:number;startX:number;startWidth:number;width:number}|null>(null);
 const dockWidth=clampWidth(preferredWidth??Math.min(480,Math.max(MIN_WIDTH,viewportWidth*.3)));
 useEffect(()=>{const resize=()=>setViewportWidth(window.innerWidth);window.addEventListener('resize',resize);return()=>window.removeEventListener('resize',resize);},[]);
 useLayoutEffect(()=>{const shell=slot.current?.parentElement;if(!shell||mode!=='dock')return;shell.style.setProperty('--agent-dock-width',`${dockWidth}px`);return()=>{shell.style.removeProperty('--agent-dock-width');};},[dockWidth,mode]);
 function saveWidth(width:number){const next=clampWidth(width);setPreferredWidth(next);try{localStorage.setItem(WIDTH_KEY,String(next));}catch{/* Optional preference. */}}
 function pointerDown(event:ReactPointerEvent<HTMLDivElement>){if(event.button!==0)return;event.preventDefault();event.currentTarget.setPointerCapture(event.pointerId);drag.current={pointerId:event.pointerId,startX:event.clientX,startWidth:dockWidth,width:dockWidth};}
 function pointerMove(event:ReactPointerEvent<HTMLDivElement>){const active=drag.current;if(active?.pointerId===event.pointerId){active.width=clampWidth(active.startWidth+active.startX-event.clientX);setPreferredWidth(active.width); }}
 function pointerEnd(event:ReactPointerEvent<HTMLDivElement>){if(drag.current?.pointerId===event.pointerId){saveWidth(drag.current.width);drag.current=null;}}
 function keyDown(event:ReactKeyboardEvent<HTMLDivElement>){let next=dockWidth;if(event.key==='ArrowLeft')next+=event.shiftKey?50:10;else if(event.key==='ArrowRight')next-=event.shiftKey?50:10;else if(event.key==='Home')next=MIN_WIDTH;else if(event.key==='End')next=maxDockWidth();else return;event.preventDefault();saveWidth(next);}
 const [container]=useState(()=>{const node=document.createElement('div');node.className='agent-host';return node;});
 const closeRef=useRef(onClose);closeRef.current=onClose;
 const slot=useRef<HTMLDivElement>(null),popup=useRef<Window|null>(null),cleanup=useRef<()=>void>(()=>{});
 // Re-appending the same portal container discards its focused control.
 useLayoutEffect(()=>{if(mode!=='window'&&container.parentElement!==slot.current)slot.current?.append(container);},[mode,container]);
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
   if(!child){setError(t('Popup blocked. Allow popups or use the side panel.'));return false;}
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
  return true;
 }
 const controls=<span className="agent-display-controls"><select className="agent-display-mode" aria-label={t('Agent display mode')} value={mode} onChange={event=>{const trigger=event.currentTarget.closest('.agent-display-options')?.querySelector('button');if(change(event.currentTarget.value as Mode)&&trigger){trigger.click();trigger.focus();const owner=trigger.ownerDocument.defaultView;owner?.focus();owner?.requestAnimationFrame(()=>{if(trigger.isConnected)trigger.focus();});}}}><option value="dock">{t('Side panel')}</option><option value="float">{t('Floating')}</option><option value="window">{t('Separate window')}</option></select>{error&&<small className="agent-display-warning" role="alert">{error}</small>}</span>;
 const headerControls=mode!=='window'?<button type="button" className="icon-button agent-expand-control" aria-label={t(expanded?'Restore chat size':'Expand chat')} title={t(expanded?'Restore chat size':'Expand chat')} aria-pressed={expanded} onClick={()=>setExpanded(value=>!value)}>{expanded?<Minimize2 size={17}/>:<Maximize2 size={17}/>}</button>:null;
 return <><div className="agent-host-slot" data-mode={mode} data-expanded={expanded} ref={slot}>{mode==='dock'&&!expanded&&<div className="agent-dock-resize" role="separator" tabIndex={0} aria-label={t('Resize chat panel')} aria-orientation="vertical" aria-valuemin={MIN_WIDTH} aria-valuemax={maxDockWidth()} aria-valuenow={Math.round(dockWidth)} onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerEnd} onPointerCancel={pointerEnd} onLostPointerCapture={pointerEnd} onKeyDown={keyDown}/>}</div>{createPortal(children(controls,headerControls),container)}</>;
}
