import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { createPortal } from 'react-dom';
import { BarChart3, Database, FlaskConical, LayoutDashboard, ChevronDown, ChevronRight } from 'lucide-react';
import { t } from '../../i18n';
import type { AnalysisCategory } from './WorkspaceNavigation';

import { workspaceSections, type WorkspacePage } from './navigationModel';
type Item={id:string;label:string;run:()=>void;active:boolean};
/** One navigation instance is mounted, in the position chosen in account preferences. */
export function HierarchicalNavigation({position,page,category,categories,onPage,onPreviewPage,onAnalysis,error,retry}:{position:'left'|'top';page:WorkspacePage;category:string;categories:AnalysisCategory[];onPage:(page:WorkspacePage)=>void;onPreviewPage?:(id:string)=>void;onAnalysis:(id:string)=>void;error:string;retry:()=>void}){
  const [open,setOpen]=useState<number|null>(null),[anchor,setAnchor]=useState({left:0,top:0});
  const roots=useRef<(HTMLButtonElement|null)[]>([]),popup=useRef<HTMLDivElement>(null),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const icons = [Database, BarChart3, FlaskConical, LayoutDashboard];
  const groups = workspaceSections(categories).map((group, index) => {
    const items: Item[] = group.items.map(({ label, destination }) => ({
      id: destination.id,
      label: t(label),
      run: () => destination.kind === 'analysis' ? onAnalysis(destination.id) : onPage(destination.id),
      active: destination.kind === 'analysis'
        ? (page === 'statistics' || page === 'mining') && category === destination.id
        : page === destination.id,
    }));
    if (group.label === '분석' && error) items.push({ id: 'retry', label: t('Retry analysis menu'), run: retry, active: false });
    return { label: t(group.label), icon: icons[index], items };
  });
  const interaction=useRef<'hover'|'explicit'>('hover');
  const cancel=()=>{clearTimeout(timer.current);};
  const closeSoon=()=>{cancel();if(interaction.current==='explicit'||popup.current?.contains(document.activeElement))return;timer.current=setTimeout(()=>{if(interaction.current==='hover'&&!popup.current?.contains(document.activeElement))setOpen(null);},180);};
  function show(index: number, focus?: 'first' | 'last') {
    cancel();
    if (focus) interaction.current = 'explicit';
    else if (open !== index) interaction.current = 'hover';
    const box = roots.current[index]?.getBoundingClientRect();
    if (!box) return;
    const width = 280, rtl = document.documentElement.dir === 'rtl';
    const left = position === 'top' ? (rtl ? box.right - width : box.left) : (rtl ? box.left - width - 6 : box.right + 6);
    setAnchor({
      left: Math.max(8, Math.min(left, window.innerWidth - width - 8)),
      top: Math.max(8, Math.min(position === 'top' ? box.bottom + 4 : box.top, window.innerHeight - 200)),
    });
    setOpen(index);
    const items=groups[index].items;
    if(items.length===1)onPreviewPage?.(items[0].id);
    if (focus) requestAnimationFrame(() => {
      const items = popup.current?.querySelectorAll('button');
      items?.[focus === 'first' ? 0 : items.length - 1]?.focus();
    });
  }
  useEffect(()=>{setOpen(null);},[page,category,position]);
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  useEffect(()=>{if(open===null)return;const dismiss=(event:PointerEvent)=>{if(!popup.current?.contains(event.target as Node)&&!roots.current.some(node=>node?.contains(event.target as Node)))setOpen(null);};const reposition=()=>setOpen(null);document.addEventListener('pointerdown',dismiss);window.addEventListener('resize',reposition);return()=>{document.removeEventListener('pointerdown',dismiss);window.removeEventListener('resize',reposition);};},[open]);
  const forward = document.documentElement.dir === 'rtl' ? 'ArrowLeft' : 'ArrowRight';
  const backward = forward === 'ArrowLeft' ? 'ArrowRight' : 'ArrowLeft';
  const adjacent = (index: number, direction: number) => (index + direction + groups.length) % groups.length;
  function closeAt(index: number) {
    cancel();
    roots.current[index]?.focus();
    setOpen(null);
  }
  function categoryKeys(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const key = event.key;
    const next = position === 'top' ? forward : 'ArrowDown';
    const previous = position === 'top' ? backward : 'ArrowUp';
    if (key === next || key === previous || key === 'Home' || key === 'End') {
      event.preventDefault();
      const target = key === 'Home' ? 0 : key === 'End' ? groups.length - 1 : adjacent(index, key === next ? 1 : -1);
      closeAt(target);
    } else if (key === (position === 'top' ? 'ArrowDown' : forward) || (position === 'top' && key === 'ArrowUp')) {
      event.preventDefault();
      show(index, key === 'ArrowUp' ? 'last' : 'first');
    } else if (key === 'Escape' && open !== null) {
      event.stopPropagation();
      closeAt(index);
    }
  }
  function keys(event: KeyboardEvent<HTMLDivElement>) {
    if (open === null) return;
    const key = event.key;
    if (key === 'Escape' || (position === 'left' && key === backward)) {
      event.preventDefault();
      event.stopPropagation();
      closeAt(open);
    } else if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(key)) {
      event.preventDefault();
      const buttons = Array.from(popup.current?.querySelectorAll('button') || []);
      const current = buttons.indexOf(document.activeElement as HTMLButtonElement);
      const index = key === 'Home' ? 0 : key === 'End' ? buttons.length - 1 : (current + (key === 'ArrowDown' ? 1 : -1) + buttons.length) % buttons.length;
      buttons[index]?.focus();
    } else if (position === 'top' && (key === forward || key === backward)) {
      event.preventDefault();
      show(adjacent(open, key === forward ? 1 : -1), 'first');
    } else if (key === 'Tab') {
      closeAt(open);
    }
  }
  return <nav className={`hierarchical-navigation navigation-${position}`} aria-label={t('기능 메뉴')}>
    {groups.map((group,index)=><button key={group.label} ref={el=>{roots.current[index]=el;}} className={`navigation-category ${group.items.some(i=>i.active)?'active':''}`} aria-expanded={open===index} aria-controls={open===index?'workspace-navigation-popup':undefined} onMouseEnter={()=>show(index)} onMouseLeave={closeSoon} onClick={()=>{if(open===index&&interaction.current==='explicit'){cancel();setOpen(null);roots.current[index]?.focus();}else show(index,'first');}} onKeyDown={event=>categoryKeys(event,index)}><group.icon size={17}/><span>{group.label}</span>{position==='top'?<ChevronDown size={12}/>:<ChevronRight size={12}/>}</button>)}
    {open!==null&&createPortal(<div id="workspace-navigation-popup" ref={popup} className="workspace-navigation-popup" style={{left:anchor.left,top:anchor.top,maxHeight:`calc(100dvh - ${anchor.top+8}px)`}} aria-label={groups[open].label} onMouseEnter={cancel} onMouseLeave={closeSoon} onKeyDown={keys} onBlur={event=>{if(!event.currentTarget.contains(event.relatedTarget)&&!roots.current.some(node=>node?.contains(event.relatedTarget as Node)))setOpen(null);}}>{groups[open].items.map(entry=><button key={entry.id} aria-current={entry.active?'page':undefined} onClick={()=>{entry.run();setOpen(null);requestAnimationFrame(()=>{document.getElementById('main-content')?.focus({preventScroll:true});window.scrollTo({top:0,left:0,behavior:'instant'});});}}>{entry.label}</button>)}</div>,document.body)}
  </nav>;
}
