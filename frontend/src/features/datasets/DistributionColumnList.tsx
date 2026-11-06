import {useEffect,useRef,useState,type CSSProperties} from 'react';
import {Search} from 'lucide-react';
import {t,tx} from '../../i18n';
import type {Column} from '../../types';
import type {Distribution} from './distribution';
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
  const [query,setQuery]=useState('');const [scrollTop,setScrollTop]=useState(0),[height,setHeight]=useState(480);
  const root=useRef<HTMLDivElement>(null);
  const filtered=columns.filter(column=>`${column.name} ${column.dtype}`.toLocaleLowerCase().includes(query.toLocaleLowerCase().trim()));
  const window=distributionWindow(filtered.length,scrollTop,height);
  const visible=JSON.stringify(filtered.slice(window.first,window.end).map(column=>column.name));
  useEffect(()=>{onVisible(JSON.parse(visible));},[visible]);
  useEffect(()=>{const node=root.current;if(!node)return;const observer=new ResizeObserver(()=>setHeight(node.clientHeight));observer.observe(node);return()=>observer.disconnect();},[]);
  function choose(index:number,focus=false){
    const column=filtered[index];if(!column)return;onSelect(column.name,!focus);
    const node=root.current;if(node){const top=index*DISTRIBUTION_ROW_HEIGHT;if(top<node.scrollTop)node.scrollTop=top;else if(top+DISTRIBUTION_ROW_HEIGHT>node.scrollTop+node.clientHeight)node.scrollTop=top+DISTRIBUTION_ROW_HEIGHT-node.clientHeight;}
    if(focus)requestAnimationFrame(()=>root.current?.querySelector<HTMLButtonElement>(`[data-column-index="${index}"]`)?.focus());
  }
  return <aside className="distribution-browser-list" aria-label={t('Browse column distributions')}>
    <label className="distribution-column-search"><Search size={15}/><input type="search" aria-label={t('Search columns')} placeholder={t('Search columns')} value={query} onChange={event=>{setQuery(event.target.value);setScrollTop(0);if(root.current)root.current.scrollTop=0;}}/></label>
    <p className="distribution-column-count">{tx('{0} of {1} columns',[filtered.length,columns.length])}</p>
    <div ref={root} className="distribution-column-list" style={{'--distribution-content-height':`${Math.max(1,filtered.length)*DISTRIBUTION_ROW_HEIGHT}px`} as CSSProperties} onScroll={event=>setScrollTop(event.currentTarget.scrollTop)}>
      {!filtered.length?<p role="status" className="small-note">{t('No matching columns.')}</p>:<div className="distribution-column-spacer" style={{height:filtered.length*DISTRIBUTION_ROW_HEIGHT}}>{filtered.slice(window.start,window.stop).map((column,offset)=>{
        const index=window.start+offset,entry=get(column.name),result=entry?.value;
        return <button key={column.name} className="distribution-column-card" data-column-index={index} style={{top:index*DISTRIBUTION_ROW_HEIGHT,height:DISTRIBUTION_ROW_HEIGHT-6}} aria-pressed={selected===column.name} title={`${column.name} · ${column.dtype}`} onClick={()=>choose(index)} onKeyDown={event=>{const next=event.key==='ArrowDown'?index+1:event.key==='ArrowUp'?index-1:event.key==='Home'?0:event.key==='End'?filtered.length-1:null;if(next!==null){event.preventDefault();choose(Math.max(0,Math.min(filtered.length-1,next)),true);}}}>
          <span className="distribution-column-label"><strong>{column.name}</strong><small>{column.dtype}</small></span><MiniDistribution entry={entry}/><small>{result?.status==='ready'?t(result.coverage==='full'?'All rows':'First-row preview'):t('Select for details')}</small>
        </button>;
      })}</div>}
    </div>
  </aside>;
}
