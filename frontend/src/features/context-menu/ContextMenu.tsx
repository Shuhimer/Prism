import {editableSelection,replaceSelection} from './editing';
import {copyText} from './clipboard';
import {createContext,useContext,useEffect,useLayoutEffect,useRef,useState,type ReactNode,type MouseEvent} from 'react';
import {createPortal} from 'react-dom';
import {t} from '../../i18n';
import './contextMenu.css';
export type ContextAction={label:string;run:()=>void|Promise<void>;disabled?:boolean;danger?:boolean;separator?:boolean;hint?:string;shortcut?:string};
type Open=(event:MouseEvent,actions:ContextAction[])=>void;
const Context=createContext<Open>(()=>{});
export const useContextMenu=()=>useContext(Context);
/** Single portal, explicit object actions, keyboard navigation and focus restoration. */
export function ContextMenuProvider({children}:{children:ReactNode}){
 const [menu,setMenu]=useState<{doc:Document;x:number;y:number;trigger:HTMLElement|null;actions:ContextAction[]}|null>(null);
 const [error,setError]=useState('');
 const element=useRef<HTMLDivElement>(null),origin=useRef<HTMLElement|null>(null);
 const close=()=>{setMenu(null);origin.current?.focus({preventScroll:true});};
 const open:Open=(event,actions)=>{setError('');if((event.target as HTMLElement).closest('input,textarea')&&actions[0]?.label!==t('Copy selected text')){fallback(event);return;}event.preventDefault();event.stopPropagation();origin.current=(event.target as HTMLElement).closest<HTMLElement>('button,input,textarea,[tabindex]')||event.currentTarget as HTMLElement;
  const rect=origin.current.getBoundingClientRect();
  const trigger=event.type==='click'&&origin.current.matches('[aria-haspopup="menu"]')?origin.current:null;
  setMenu({doc:origin.current.ownerDocument,x:trigger?rect.left:event.clientX||rect.left,y:trigger?rect.bottom+4:event.clientY||rect.bottom,trigger,actions});
 };
 useLayoutEffect(()=>{
  const trigger=menu?.trigger;
  if(!trigger)return;
  trigger.setAttribute('aria-expanded','true');
  return ()=>trigger.setAttribute('aria-expanded','false');
 },[menu]);
 useLayoutEffect(()=>{if(!menu||!element.current)return;const node=element.current;node.style.left=`${Math.max(8,Math.min(menu.x,(menu.doc.defaultView?.innerWidth||window.innerWidth)-node.offsetWidth-8))}px`;node.style.top=`${Math.max(8,Math.min(menu.y,(menu.doc.defaultView?.innerHeight||window.innerHeight)-node.offsetHeight-8))}px`;(node.querySelector<HTMLButtonElement>('button:not(:disabled)')||node).focus({preventScroll:true});},[menu]);
 useEffect(()=>{if(!menu)return;const dismiss=(event:Event)=>{if(!element.current?.contains(event.target as Node))setMenu(null);};const reset=(event:Event)=>{if(event.type==='resize'||!element.current?.contains(event.target as Node))setMenu(null);};menu.doc.addEventListener('pointerdown',dismiss,true);menu.doc.defaultView?.addEventListener('resize',reset);menu.doc.defaultView?.addEventListener('scroll',reset,true);return()=>{menu.doc.removeEventListener('pointerdown',dismiss,true);menu.doc.defaultView?.removeEventListener('resize',reset);menu.doc.defaultView?.removeEventListener('scroll',reset,true);};},[menu]);
 function fallback(event:MouseEvent){
  const target=event.target as HTMLElement;const doc=target.ownerDocument;
  const input=target.closest('input,textarea') as HTMLInputElement|HTMLTextAreaElement|null;
  const selection=input?input.value.slice(input.selectionStart||0,input.selectionEnd||0):doc.getSelection()?.toString()||'';
  const copy=()=>copyText(selection,doc);
  const canEdit=input&&editableSelection(input),start=input?.selectionStart??0,end=input?.selectionEnd??0;
  const clipboard=doc.defaultView?.navigator.clipboard;
  const mac=/Mac|iPhone|iPad/.test(doc.defaultView?.navigator.platform||'');const key=mac?'⌘':'Ctrl+';
  const nativeEdit=(command:string)=>{input?.focus({preventScroll:true});if(!doc.execCommand(command))throw new Error(t('Use the keyboard shortcut to edit this field.'));};
  open(event,[{label:t('Copy selected text'),disabled:!selection,run:copy,shortcut:key+'C'},...(input?[
    {label:t('Cut'),disabled:!canEdit||!selection,shortcut:key+'X',run:async()=>{const before=input.value;await copy();if(input.value===before)replaceSelection(input,'',start,end);}},
    {label:t('Paste'),disabled:!canEdit||!clipboard?.readText,shortcut:key+'V',hint:!clipboard?.readText?t('Paste with Ctrl/Cmd+V. Browser clipboard access requires HTTPS and permission.'):undefined,run:async()=>{const before=input.value;try{const text=await clipboard!.readText();if(input.value===before)replaceSelection(input,text,start,end);}catch{throw new Error(t('Paste with Ctrl/Cmd+V. Browser clipboard access requires HTTPS and permission.'));}}},
    {label:t('Undo'),disabled:!canEdit||!doc.queryCommandEnabled?.('undo'),shortcut:key+'Z',separator:true,run:()=>nativeEdit('undo')},
    {label:t('Redo'),disabled:!canEdit||!doc.queryCommandEnabled?.('redo'),shortcut:mac?'⌘⇧Z':'Ctrl+Y',run:()=>nativeEdit('redo')},
    {label:t('Select all'),shortcut:key+'A',separator:true,run:()=>{input.focus();input.select();}}
  ]:[])]);
 }
 return <Context.Provider value={open}>{error&&<div className="context-action-error" role="alert">{t(error)}<button onClick={()=>setError('')} aria-label={t('닫기')}>×</button></div>}<div style={{display:'contents'}} onContextMenu={fallback} onKeyDown={event=>{if(event.key==='ContextMenu'||(event.shiftKey&&event.key==='F10')){event.preventDefault();const target=event.target as HTMLElement,rect=target.getBoundingClientRect();target.dispatchEvent(new globalThis.MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:rect.left+8,clientY:rect.top+8}));}}}>{children}</div>{menu&&createPortal(<div ref={element} tabIndex={-1} className="app-context-menu" role="menu" aria-label={t('Object actions')} style={{left:menu.x,top:menu.y}} onContextMenu={event=>event.preventDefault()} onKeyDown={event=>{const items=[...event.currentTarget.querySelectorAll<HTMLButtonElement>('button:not(:disabled)')];const index=items.indexOf(menu.doc.activeElement as HTMLButtonElement);if(event.key==='Escape'||event.key==='Tab'){event.preventDefault();close();}else if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)){event.preventDefault();items[event.key==='Home'?0:event.key==='End'?items.length-1:(index+(event.key==='ArrowUp'?-1:1)+items.length)%items.length]?.focus();}}}>{menu.actions.map((action,index)=><button role="menuitem" key={index} disabled={action.disabled} title={action.hint} className={[action.danger?'danger':'',action.separator?'context-separator':''].join(' ')} onClick={()=>{close();try{Promise.resolve(action.run()).catch(reason=>setError(reason instanceof Error?reason.message:String(reason)));}catch(reason){setError(reason instanceof Error?reason.message:String(reason));}}}><span>{action.label}</span>{action.shortcut&&<small>{action.shortcut}</small>}</button>)}</div>,menu.doc.body)}</Context.Provider>;
}
