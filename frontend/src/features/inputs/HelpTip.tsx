import {useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode} from 'react';
import {createPortal} from 'react-dom';
import {CircleHelp} from 'lucide-react';
import {t} from '../../i18n';
import './helpTip.css';

/** Contextual, text-only guidance. Errors, consent and execution scope stay in the form. */
export function HelpTip({label, children}: {label: string; children: ReactNode}) {
  const id=useId(), trigger=useRef<HTMLButtonElement>(null), popup=useRef<HTMLDivElement>(null);
  const timer=useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const [open,setOpen]=useState(false), [pinned,setPinned]=useState(false);
  const [position,setPosition]=useState({left:12,top:12});
  const cancel=()=>{clearTimeout(timer.current);};
  const close=()=>{cancel();setOpen(false);setPinned(false);};
  const leave=()=>{cancel();timer.current=setTimeout(()=>{if(!pinned&&trigger.current?.ownerDocument.activeElement!==trigger.current)setOpen(false);},160);};
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  useLayoutEffect(()=>{
    const view=trigger.current?.ownerDocument.defaultView;
    if(!open||!view)return;
    const place=()=>{
      const anchor=trigger.current?.getBoundingClientRect(), box=popup.current?.getBoundingClientRect();
      if(!anchor||!box)return;
      const below=anchor.bottom+8;
      setPosition({left:Math.max(12,Math.min(anchor.left,view.innerWidth-box.width-12)),top:Math.max(12,below+box.height<=view.innerHeight-12?below:anchor.top-box.height-8)});
    };
    place();view.addEventListener('resize',place);view.addEventListener('scroll',place,true);
    return()=>{view.removeEventListener('resize',place);view.removeEventListener('scroll',place,true);};
  },[open,children]);
  useEffect(()=>{
    const doc=trigger.current?.ownerDocument;
    if(!open||!doc)return;
    doc.dispatchEvent(new CustomEvent('prism:help-open',{detail:id}));
    const another=(event:Event)=>{if((event as CustomEvent<string>).detail!==id)close();};
    doc.addEventListener('prism:help-open',another);
    const outside=(event:PointerEvent)=>{if(!trigger.current?.contains(event.target as Node)&&!popup.current?.contains(event.target as Node))close();};
    const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'){event.preventDefault();event.stopImmediatePropagation();close();}};
    doc.addEventListener('pointerdown',outside);doc.addEventListener('keydown',escape,true);
    return()=>{doc.removeEventListener('prism:help-open',another);doc.removeEventListener('pointerdown',outside);doc.removeEventListener('keydown',escape,true);};
  },[open]);
  return <><button ref={trigger} type="button" className="help-tip-trigger" data-export-ignore="true" aria-label={`${label} · ${t('Help')}`} aria-expanded={open} aria-describedby={open?id:undefined}
    onPointerEnter={event=>{if(event.pointerType!=='touch'){cancel();setOpen(true);}}} onPointerLeave={leave}
    onFocus={()=>{cancel();setOpen(true);}} onBlur={close}
    onClick={event=>{event.preventDefault();event.stopPropagation();cancel();if(pinned)close();else{setPinned(true);setOpen(true);}}}>
    <CircleHelp size={15} aria-hidden="true"/>
  </button>{open&&trigger.current&&createPortal(<div ref={popup} id={id} role="tooltip" data-export-ignore="true" className="help-tip-content" style={position} onPointerEnter={cancel} onPointerLeave={leave}>{children}</div>,trigger.current.ownerDocument.body)}</>;
}
