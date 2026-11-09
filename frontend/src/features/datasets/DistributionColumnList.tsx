import {useEffect,useLayoutEffect,useMemo,useRef,useState,type CSSProperties} from 'react';
import {Check,LocateFixed,Search} from 'lucide-react';
import {t,tr,tx} from '../../i18n';
import type {Column} from '../../types';
import {distributionBasis,distributionMissingPercent,filterDistributionColumns,type DistributionColumnType,type Distribution} from './distribution';
import type {DistributionEntry} from './distributionPool';
import {distributionWindow,DISTRIBUTION_ROW_HEIGHT} from './distributionWindow';
function MiniDistribution({entry}:{entry?:DistributionEntry<Distribution>}){
  if(entry?.error)return <span className="distribution-mini-note">{t('Distribution could not be loaded.')}</span>;
  const result=entry?.value;
  if(!result)return <span className="distribution-mini-placeholder" aria-hidden="true"/>;
  if(result.status!=='ready')return <span className="distribution-mini-note">{t('Distribution unavailable for this column.')}</span>;
  if(!result.valid_count)return <span className="distribution-mini-note">{t('No valid values are available for this distribution.')}</span>;
  const counts=result.kind==='numeric'?result.bins.map(bin=>bin.count):result.categories.slice(0,6).map(item=>item.count);
  const peak=Math.max(1,...counts);
  return <svg className="distribution-mini" viewBox="0 0 160 28" preserveAspectRatio="none" aria-hidden="true">{counts.map((count,index)=><rect key={index} x={index*160/counts.length} y={28-count/peak*26} width={Math.max(1,160/counts.length-2)} height={count/peak*26}/>)}</svg>;
}
export function DistributionColumnList({columns,selected,onSelect,onVisible,get}:{columns:Column[];selected:string;onSelect:(name:string,reveal?:boolean)=>void;onVisible:(names:string[])=>void;get:(name:string)=>DistributionEntry<Distribution>|undefined}){
  const [query,setQuery]=useState('');const [type,setType]=useState<DistributionColumnType|'all'>('all');const [scrollTop,setScrollTop]=useState(0),[height,setHeight]=useState(480);
  const root=useRef<HTMLDivElement>(null);
  const pendingFocus=useRef<string|null>(null);
  const filtered=useMemo(()=>filterDistributionColumns(columns,query,type),[columns,query,type]);
  function focusPending(){
    if(pendingFocus.current===null)return;
    const index=filtered.findIndex(item=>item.column.name===pendingFocus.current);
    const card=root.current?.querySelector<HTMLButtonElement>(`[data-column-index="${index}"]`);
    if(card){card.focus({preventScroll:true});pendingFocus.current=null;}
  }
  useLayoutEffect(focusPending);
  function resetPosition(){setScrollTop(0);if(root.current)root.current.scrollTop=0;}
  function locate(){const index=columns.findIndex(item=>item.name===selected);if(index<0)return;pendingFocus.current=selected;setQuery('');setType('all');requestAnimationFrame(()=>{if(root.current){root.current.scrollTop=index*DISTRIBUTION_ROW_HEIGHT;setScrollTop(root.current.scrollTop);}});}
  const window=distributionWindow(filtered.length,scrollTop,height);
  const visible=JSON.stringify(filtered.slice(window.first,window.end).map(({column})=>column.name));
  useEffect(()=>{onVisible(JSON.parse(visible));},[visible]);
  useEffect(()=>{const node=root.current;if(!node)return;const observer=new ResizeObserver(()=>setHeight(node.clientHeight));observer.observe(node);return()=>observer.disconnect();},[]);
  function choose(index:number,focus=false){
    const column=filtered[index]?.column;if(!column)return;if(focus)pendingFocus.current=column.name;onSelect(column.name,!focus);
    const node=root.current;if(node){const top=index*DISTRIBUTION_ROW_HEIGHT;if(top<node.scrollTop)node.scrollTop=top;else if(top+DISTRIBUTION_ROW_HEIGHT>node.scrollTop+node.clientHeight)node.scrollTop=top+DISTRIBUTION_ROW_HEIGHT-node.clientHeight;}
    if(node)setScrollTop(node.scrollTop);
  }
  return <aside className="distribution-browser-list" aria-label={t('Browse column distributions')}>
    <label className="distribution-column-search"><Search size={15}/><input type="search" aria-label={t('Search columns')} placeholder={t('Search columns')} value={query} onChange={event=>{setQuery(event.target.value);resetPosition();}}/></label>
    <label className="field distribution-type-filter"><span>{t('Column type')}</span><select aria-label={t('Column type')} value={type} onChange={event=>{setType(event.target.value as typeof type);resetPosition();}}><option value="all">{t('All types')}</option><option value="numeric">{t('Numeric')}</option><option value="categorical">{t('Text / category')}</option><option value="temporal">{t('Date / time')}</option><option value="other">{t('Other types')}</option></select></label>
    <div className="distribution-column-count"><span>{tx('{0} of {1} columns',[filtered.length,columns.length])}</span><button type="button" className="icon-button" disabled={!selected} aria-label={t('Locate selected column')} title={t('Locate selected column')} onClick={locate}><LocateFixed size={15}/></button></div>
    <div ref={root} className="distribution-column-list" style={{'--distribution-content-height':`${Math.max(1,filtered.length)*DISTRIBUTION_ROW_HEIGHT}px`} as CSSProperties} onScroll={event=>setScrollTop(event.currentTarget.scrollTop)}>
      {!filtered.length?<div role="status" className="small-note"><span>{t('No matching columns.')}</span> <button type="button" className="text-button" onClick={()=>{setQuery('');setType('all');resetPosition();}}>{t('Clear filters')}</button></div>:<div className="distribution-column-spacer" style={{height:filtered.length*DISTRIBUTION_ROW_HEIGHT}}>{filtered.slice(window.start,window.stop).map(({column,index:sourceIndex},offset)=>{
        const index=window.start+offset,entry=get(column.name),result=entry?.value;
        return <button key={column.name} className="distribution-column-card" data-column-index={index} style={{top:index*DISTRIBUTION_ROW_HEIGHT,height:DISTRIBUTION_ROW_HEIGHT-6}} aria-pressed={selected===column.name} title={`${column.name} · ${column.dtype}`} onClick={()=>choose(index)} onKeyDown={event=>{const next=event.key==='ArrowDown'?index+1:event.key==='ArrowUp'?index-1:event.key==='Home'?0:event.key==='End'?filtered.length-1:null;if(next!==null){event.preventDefault();choose(Math.max(0,Math.min(filtered.length-1,next)),true);}}}>
          <span className="distribution-column-label"><strong>{column.name}</strong><small>{column.dtype}</small>{selected===column.name&&<Check size={13} aria-hidden="true"/>}</span><MiniDistribution entry={entry}/><small className="distribution-card-meta"><span>{sourceIndex+1} · {result?.status==='ready'?t(distributionBasis(result)):t('Select for details')}</span>{result?.status==='ready'&&distributionMissingPercent(result)!==null&&<span title={tr`Missing values in the analyzed rows: ${result.missing_count} / ${result.denominator}`}>{tx('Missing {0}%',[Number(distributionMissingPercent(result)!.toFixed(1))])}</span>}</small>
        </button>;
      })}</div>}
    </div>
  </aside>;
}
