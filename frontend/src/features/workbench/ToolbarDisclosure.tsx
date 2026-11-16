import {useEffect,useRef,type ReactNode} from 'react';
/** Compact toolbar disclosure with outside-click dismissal and keyboard focus restoration. */
export function ToolbarDisclosure({label,icon,children,closeOnSelect=false,onOpenChange}:{label:string;icon:ReactNode;children:ReactNode;closeOnSelect?:boolean;onOpenChange?:(open:boolean)=>void}){
 const ref=useRef<HTMLDetailsElement>(null);
 useEffect(()=>{const node=ref.current;if(!node)return;const doc=node.ownerDocument;
  const outside=(event:PointerEvent)=>{if(!node.contains(event.target as Node))node.open=false;};
  const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'&&node.open){event.stopPropagation();node.open=false;node.querySelector('summary')?.focus();}};
  doc.addEventListener('pointerdown',outside);node.addEventListener('keydown',escape);
  return()=>{doc.removeEventListener('pointerdown',outside);node.removeEventListener('keydown',escape);};
 },[]);
 return <details ref={ref} className="toolbar-disclosure" onToggle={event=>onOpenChange?.(event.currentTarget.open)} onChange={event=>{if(closeOnSelect&&event.target instanceof HTMLSelectElement&&event.target.value){event.currentTarget.open=false;event.currentTarget.querySelector('summary')?.focus();}}}><summary aria-label={label} title={label}>{icon}</summary><div className="toolbar-disclosure-body"><h3>{label}</h3>{children}</div></details>;
}
