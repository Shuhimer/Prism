import {useEffect,useId,useLayoutEffect,useRef,useState,type ButtonHTMLAttributes} from 'react';
import {createPortal} from 'react-dom';
import './helpTip.css';
import './explainedButton.css';

/** An unavailable action remains focusable so its reason is discoverable. */
export function ExplainedButton({reason,disabled,onClick,onFocus,onBlur,onPointerEnter,onPointerLeave,onKeyDown,className,children,...props}:ButtonHTMLAttributes<HTMLButtonElement>&{reason?:string}) {
  const id=useId(),anchor=useRef<HTMLButtonElement>(null),popup=useRef<HTMLDivElement>(null);
  const [open,setOpen]=useState(false),[position,setPosition]=useState({left:12,top:12});
  const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const close=()=>{clearTimeout(timer.current);setOpen(false);};
  const show=()=>{if(reason&&!disabled){clearTimeout(timer.current);setOpen(true);}};
  const leave=()=>{clearTimeout(timer.current);timer.current=setTimeout(()=>{if(document.activeElement!==anchor.current)setOpen(false);},160);};
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  useEffect(()=>{if(!reason||disabled)close();},[reason,disabled]);
  useEffect(()=>{
    if(!open)return;
    window.dispatchEvent(new CustomEvent('prism:help-open',{detail:id}));
    const another=(event:Event)=>{if((event as CustomEvent<string>).detail!==id)close();};
    window.addEventListener('prism:help-open',another);
    return()=>window.removeEventListener('prism:help-open',another);
  },[open,id]);
  useLayoutEffect(()=>{
    if(!open)return;
    const place=()=>{const box=anchor.current?.getBoundingClientRect(),tip=popup.current?.getBoundingClientRect();if(!box||!tip)return;const below=box.bottom+8;setPosition({left:Math.max(12,Math.min(box.left,window.innerWidth-tip.width-12)),top:Math.max(12,below+tip.height<=window.innerHeight-12?below:box.top-tip.height-8)});};
    place();window.addEventListener('resize',place);window.addEventListener('scroll',place,true);
    const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close();}};
    document.addEventListener('keydown',escape,true);
    return()=>{window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);document.removeEventListener('keydown',escape,true);};
  },[open,reason]);
  return <><button {...props} ref={anchor} type={props.type||'button'} disabled={disabled} className={`explained-button ${className||''}`} data-unavailable={reason?'true':undefined} aria-disabled={reason?true:props['aria-disabled']} aria-describedby={open?[props['aria-describedby'],id].filter(Boolean).join(' '):props['aria-describedby']} title={reason||props.title}
    onClick={event=>{if(reason){event.preventDefault();event.stopPropagation();show();return;}onClick?.(event);}}
    onFocus={event=>{show();onFocus?.(event);}} onBlur={event=>{close();onBlur?.(event);}}
    onPointerEnter={event=>{if(event.pointerType!=='touch')show();onPointerEnter?.(event);}} onPointerLeave={event=>{leave();onPointerLeave?.(event);}}
    onKeyDown={event=>{if(reason&&(event.key==='Enter'||event.key===' ')){event.preventDefault();show();return;}onKeyDown?.(event);}}>{children}</button>
    {open&&reason&&createPortal(<div id={id} ref={popup} role="tooltip" data-export-ignore="true" className="help-tip-content" style={position} onPointerEnter={()=>clearTimeout(timer.current)} onPointerLeave={leave}>{reason}</div>,document.body)}</>;
}
