import {copyText} from '../context-menu/clipboard';
import {useContextMenu} from '../context-menu/ContextMenu';
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { FileSpreadsheet, LayoutDashboard, Plus, Search, Upload, Maximize2, Minimize2, Trash2 } from 'lucide-react';
import { t, tx, locale } from '../../i18n';
import type { Board, DatasetInfo } from '../../types';
import './sidebarLibrary.css';

/** One flexible, virtualized library replaces two height-capped lists. */
export function SidebarLibrary({datasets,boards,page,selectedId,boardId,disabled,onDataset,onBoard,onUpload,onCreate,onDelete,onDeleteBoard,canDelete,onOpenDataset}:{datasets:DatasetInfo[];boards:Board[];page:string;selectedId:string;boardId:string;disabled:boolean;onDataset:(id:string)=>void;onBoard:(id:string)=>void;onUpload:()=>void;onCreate:()=>void;onDelete:(id?:string)=>void;onDeleteBoard:(id:string)=>void;canDelete:boolean;onOpenDataset:(id:string,page:'data'|'builder'|'modeler')=>void}){
  const contextMenu=useContextMenu();
  const [layout,setLayout]=useState<{collapsed:boolean;height:number|null}>(()=>{try{const value=JSON.parse(localStorage.getItem('prism.library.layout')||'{}');return {collapsed:value.collapsed===true,height:Number.isFinite(value.height)?Math.max(260,Math.min(800,value.height)):null};}catch{return {collapsed:false,height:null};}});
  const root=useRef<HTMLElement>(null),drag=useRef<{y:number;height:number}|null>(null);
  useEffect(()=>{try{localStorage.setItem('prism.library.layout',JSON.stringify(layout));}catch{/* Optional preference. */}},[layout]);
  const resize=(height:number)=>{setExpanded(false);setLayout({collapsed:false,height:Math.max(260,Math.min(window.innerHeight*.65,height))});};

  const [kind,setKind]=useState<'data'|'boards'>(page==='dashboard'?'boards':'data');
  const [expanded,setExpanded]=useState(false);
  const [query,setQuery]=useState(''),[sort,setSort]=useState('default');
  const [viewport,setViewport]=useState({top:0,height:240});
  const scroll=useRef<HTMLDivElement>(null);
  useEffect(()=>{setKind(page==='dashboard'?'boards':'data');},[page]);
  const items=useMemo(()=>{
    const values=(kind==='data'?datasets:boards).filter(item=>item.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
    return sort==='name'?[...values].sort((a,b)=>a.name.localeCompare(b.name,locale(),{numeric:true})):values;
  },[datasets,boards,kind,query,sort]);
  useLayoutEffect(()=>{const node=scroll.current;if(!node)return;const measure=()=>setViewport({top:node.scrollTop,height:node.clientHeight});measure();const observer=new ResizeObserver(measure);observer.observe(node);return()=>observer.disconnect();},[]);
  useLayoutEffect(()=>{if(scroll.current)scroll.current.scrollTop=0;setViewport(value=>({...value,top:0}));},[kind,query,sort]);
  const row=kind==='data'?56:44;
  const start=Math.max(0,Math.floor(viewport.top/row)-3),end=Math.min(items.length,Math.ceil((viewport.top+viewport.height)/row)+3);
  const total=kind==='data'?datasets.length:boards.length;
  return <section ref={root} className="sidebar-library" data-collapsed={layout.collapsed} data-sized={layout.height!==null} style={!layout.collapsed&&layout.height!==null?{flex:`0 1 ${layout.height}px`}:undefined} data-expanded={expanded} aria-label={t('Workspace library')}>
    {!layout.collapsed&&<div className="library-resize" role="separator" aria-label={t('Resize library')} aria-orientation="horizontal" aria-valuemin={260} aria-valuemax={Math.max(260,Math.floor(window.innerHeight*.65))} aria-valuenow={Math.round(layout.height||root.current?.clientHeight||220)} tabIndex={0} onPointerDown={event=>{if(event.button!==0)return;event.preventDefault();drag.current={y:event.clientY,height:root.current?.clientHeight||220};event.currentTarget.setPointerCapture(event.pointerId);}} onPointerMove={event=>{if(drag.current)resize(drag.current.height+drag.current.y-event.clientY);}} onPointerUp={event=>{drag.current=null;if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId);}} onPointerCancel={()=>{drag.current=null;}} onKeyDown={event=>{if(event.key==='ArrowUp'||event.key==='ArrowDown'){event.preventDefault();resize((root.current?.clientHeight||220)+(event.key==='ArrowUp'?20:-20));}else if(event.key==='Home'){event.preventDefault();resize(260);}}}/>}
    <button className="library-toggle" aria-expanded={!layout.collapsed} aria-controls="library-body" onClick={()=>{setExpanded(false);setLayout(previous=>({...previous,collapsed:!previous.collapsed}));}}>{layout.collapsed?t('Show dataset and dashboard lists'):t('Hide library')}</button>
    <div id="library-body" className="library-body" hidden={layout.collapsed}>
    <div className="library-tabs" onKeyDown={event=>{if(event.key==='ArrowLeft'||event.key==='ArrowRight'){event.preventDefault();const next=kind==='data'?'boards':'data';setKind(next);document.getElementById(next==='data'?'library-data-tab':'library-boards-tab')?.focus();}}} role="tablist" aria-label={t('Workspace library')}>
      <button role="tab" tabIndex={kind==='data'?0:-1} id="library-data-tab" aria-selected={kind==='data'} aria-controls="sidebar-library-content" onClick={()=>setKind('data')}>{t('데이터 목록')} <small>{datasets.length}</small></button>
      <button role="tab" tabIndex={kind==='boards'?0:-1} id="library-boards-tab" aria-selected={kind==='boards'} aria-controls="sidebar-library-content" onClick={()=>setKind('boards')}>{t('대시보드 목록')} <small>{boards.length}</small></button>
    </div>
    <div className="library-toolbar"><label className="library-search"><Search size={14} aria-hidden="true"/><input type="search" aria-label={kind==='data'?t('Search datasets'):t('Search dashboards')} placeholder={t('이름 검색')} value={query} onChange={event=>setQuery(event.target.value)}/></label><button className="icon-button" disabled={disabled} aria-label={kind==='data'?t('데이터 추가'):t('새 대시보드')} onClick={kind==='data'?onUpload:onCreate}><Plus size={16}/></button></div>
    <div className="library-sort"><button className="icon-button" aria-label={expanded?t('Restore navigation'):t('Expand library')} title={expanded?t('Restore navigation'):t('Expand library')} aria-pressed={expanded} onClick={()=>{setLayout(value=>({...value,height:null}));setExpanded(value=>!value);}}>{expanded?<Minimize2 size={14}/>:<Maximize2 size={14}/>}</button><span>{tx('{0} / {1}',[items.length,total])}</span><select aria-label={t('List order')} value={sort} onChange={event=>setSort(event.target.value)}><option value="default">{t('Default order')}</option><option value="name">{t('Name order')}</option></select></div>
    <div ref={scroll} id="sidebar-library-content" role="tabpanel" aria-labelledby={kind==='data'?'library-data-tab':'library-boards-tab'} tabIndex={0} className={kind==='data'?'dataset-list':'board-list'} onScroll={event=>{const top=event.currentTarget.scrollTop;setViewport(value=>({...value,top}));}}>
      <div className="library-items" style={{height:items.length*row}}>{items.slice(start,end).map((item,offset)=>{
        const active=kind==='data'?item.id===selectedId:page==='dashboard'&&item.id===boardId;
        return <button onContextMenu={event=>contextMenu(event,kind==='data'?[{label:t('데이터 탐색'),disabled,run:()=>onOpenDataset(item.id,'data')},{label:t('차트 빌더'),disabled,run:()=>onOpenDataset(item.id,'builder')},{label:t('데이터 연결·준비'),disabled,run:()=>onOpenDataset(item.id,'modeler')},{label:t('Copy name'),separator:true,run:()=>copyText(item.name,(event.target as HTMLElement).ownerDocument)},{label:t('데이터셋 선택'),disabled,run:()=>onDataset(item.id)},{label:t('Delete dataset'),separator:true,disabled:disabled||!canDelete,danger:true,run:()=>onDelete(item.id)}]:[{label:t('대시보드 열기'),disabled,run:()=>onBoard(item.id)},{label:t('새 대시보드'),disabled,run:onCreate},{label:t('Copy name'),run:()=>copyText(item.name,(event.target as HTMLElement).ownerDocument)},{label:t('Delete dashboard'),danger:true,disabled:disabled||!!(item as Board).shared||!!((item as Board).role&&(item as Board).role!=='owner'),run:()=>onDeleteBoard(item.id)}])} key={item.id} style={{position:'absolute',top:(start+offset)*row,height:row}} className={kind==='data'?`dataset-item ${active?'active':''}`:active?'selected':''} title={item.name} aria-current={active?'true':undefined} disabled={disabled} onClick={()=>kind==='data'?onDataset(item.id):onBoard(item.id)}>{kind==='data'?<FileSpreadsheet size={16}/>:<LayoutDashboard size={16}/>}<span><strong>{item.name||t('제목 없는 대시보드')}</strong><small>{'rows' in item?tx('{0}행 · {1}개 컬럼',[item.rows.toLocaleString(locale()),item.column_count]):tx('{0} widgets',[item.widgets.length])}</small></span></button>;
      })}</div>
      {!items.length&&<p className="sidebar-hint">{query?t('No matching items.'):t('No items yet.')}</p>}
    </div>
    {kind==='boards'&&<div className="library-data-actions"><button className="button" disabled={disabled||!boards.some(b=>b.id===boardId&&!b.shared&&(!b.role||b.role==='owner'))} onClick={()=>onDeleteBoard(boardId)}><Trash2 size={16}/>{t('Delete dashboard')}</button></div>}
    {kind==='data'&&<div className="library-data-actions"><button className="upload-sidebar" disabled={disabled} onClick={onUpload}><Upload size={16}/>{t('데이터 불러오기')}</button><button className="icon-button" aria-label={t('Delete dataset')} title={canDelete?t('Delete selected dataset'):t('Dataset deletion requires an administrator.')} disabled={disabled||!canDelete||!selectedId} onClick={()=>onDelete()}><Trash2 size={16}/></button></div>}
    </div>
  </section>;
}
