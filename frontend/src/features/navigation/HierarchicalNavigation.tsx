import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { createPortal } from 'react-dom';
import { BarChart3, Database, FlaskConical, LayoutDashboard, ChevronDown, ChevronRight } from 'lucide-react';
import { t } from '../../i18n';
import type { AnalysisCategory } from './WorkspaceNavigation';

import { pageNames, navigationGroups, type WorkspacePage } from './navigationModel';
type Item={id:string;label:string;run:()=>void;active:boolean};
/** One navigation instance is mounted, in the position chosen in account preferences. */
export function HierarchicalNavigation({position,page,category,categories,onPage,onAnalysis,error,retry}:{position:'left'|'top';page:WorkspacePage;category:string;categories:AnalysisCategory[];onPage:(page:WorkspacePage)=>void;onAnalysis:(id:string)=>void;error:string;retry:()=>void}){
  const [open,setOpen]=useState<number|null>(null),[anchor,setAnchor]=useState({left:0,top:0});
  const roots=useRef<(HTMLButtonElement|null)[]>([]),popup=useRef<HTMLDivElement>(null),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const item=(id:WorkspacePage,label:string):Item=>({id,label:t(label),run:()=>onPage(id),active:page===id});
  const groups=[
    {label:t('데이터'),icon:Database,items:navigationGroups[0].pages.map(id=>item(id,pageNames[id]))},
    {label:t('Visualization'),icon:BarChart3,items:[item('builder',pageNames.builder)]},
    {label:t('분석'),icon:FlaskConical,items:[{id:'guide',label:t('Analysis guide'),run:()=>onAnalysis('guide'),active:page==='statistics'&&category==='guide'},...categories.map(c=>({id:c.id,label:t(c.label),run:()=>onAnalysis(c.id),active:(page==='statistics'||page==='mining')&&category===c.id})),{id:'history',label:t('Analysis history & comparison'),run:()=>onAnalysis('history'),active:page==='statistics'&&category==='history'},...(error?[{id:'retry',label:t('Retry analysis menu'),run:retry,active:false}]:[])]},
    {label:t('보고'),icon:LayoutDashboard,items:[item('dashboard',pageNames.dashboard)]},
  ];
  const interaction=useRef<'hover'|'explicit'>('hover');
  const cancel=()=>{clearTimeout(timer.current);};
  const closeSoon=()=>{cancel();if(interaction.current==='explicit'||popup.current?.contains(document.activeElement))return;timer.current=setTimeout(()=>{if(interaction.current==='hover'&&!popup.current?.contains(document.activeElement))setOpen(null);},180);};
  const show=(index:number,focus=false)=>{cancel();if(focus)interaction.current='explicit';else if(open!==index)interaction.current='hover';const box=roots.current[index]?.getBoundingClientRect();if(!box)return;setAnchor({left:Math.max(8,Math.min(position==='top'?box.left:box.right+6,window.innerWidth-296)),top:Math.max(8,Math.min(position==='top'?box.bottom+4:box.top,window.innerHeight-200))});setOpen(index);if(focus)requestAnimationFrame(()=>popup.current?.querySelector('button')?.focus());};
  useEffect(()=>{setOpen(null);},[page,category,position]);
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  useEffect(()=>{if(open===null)return;const dismiss=(event:PointerEvent)=>{if(!popup.current?.contains(event.target as Node)&&!roots.current.some(node=>node?.contains(event.target as Node)))setOpen(null);};const reposition=()=>setOpen(null);document.addEventListener('pointerdown',dismiss);window.addEventListener('resize',reposition);return()=>{document.removeEventListener('pointerdown',dismiss);window.removeEventListener('resize',reposition);};},[open]);
  const keys=(event:KeyboardEvent<HTMLDivElement>)=>{const buttons=Array.from(popup.current?.querySelectorAll('button')||[]);const current=buttons.indexOf(document.activeElement as HTMLButtonElement);if(event.key==='Escape'){event.preventDefault();event.stopPropagation();setOpen(null);roots.current[open!]?.focus();}else if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)){event.preventDefault();buttons[event.key==='Home'?0:event.key==='End'?buttons.length-1:(current+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length]?.focus();}else if(event.key==='Tab'){roots.current[open!]?.focus();setOpen(null);}};
  return <nav className={`hierarchical-navigation navigation-${position}`} aria-label={t('기능 메뉴')}>
    {groups.map((group,index)=><button key={group.label} ref={el=>{roots.current[index]=el;}} className={`navigation-category ${group.items.some(i=>i.active)?'active':''}`} aria-expanded={open===index} aria-controls={open===index?'workspace-navigation-popup':undefined} onMouseEnter={()=>show(index)} onMouseLeave={closeSoon} onClick={()=>{if(open===index&&interaction.current==='explicit'){cancel();setOpen(null);roots.current[index]?.focus();}else show(index,true);}} onKeyDown={event=>{if(event.key==='ArrowDown'||event.key==='ArrowRight'){event.preventDefault();show(index,true);}if(event.key==='Escape'&&open!==null){event.stopPropagation();setOpen(null);}}}><group.icon size={17}/><span>{group.label}</span>{position==='top'?<ChevronDown size={12}/>:<ChevronRight size={12}/>}</button>)}
    {open!==null&&createPortal(<div id="workspace-navigation-popup" ref={popup} className="workspace-navigation-popup" style={{left:anchor.left,top:anchor.top,maxHeight:`calc(100dvh - ${anchor.top+8}px)`}} aria-label={groups[open].label} onMouseEnter={cancel} onMouseLeave={closeSoon} onKeyDown={keys} onBlur={event=>{if(!event.currentTarget.contains(event.relatedTarget)&&!roots.current.some(node=>node?.contains(event.relatedTarget as Node)))setOpen(null);}}>{groups[open].items.map(entry=><button key={entry.id} aria-current={entry.active?'page':undefined} onClick={()=>{entry.run();setOpen(null);requestAnimationFrame(()=>{document.getElementById('main-content')?.focus({preventScroll:true});window.scrollTo({top:0,left:0,behavior:'instant'});});}}>{entry.label}</button>)}</div>,document.body)}
  </nav>;
}
