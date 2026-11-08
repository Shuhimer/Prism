import {useEffect,useRef,useState,type PointerEvent,type KeyboardEvent} from 'react';
import {t,tr,locale} from '../../i18n';
import {summarySelection,summaryTick,categoryTick,type HeaderSummary} from './headerSummary';
import type {TableFilter} from './tableView';

/** Compact value axis plus pointer/keyboard brushing; never performs network work. */
export function HeaderSummaryPlot({column,data,onSelect,disabled}:{column:string;data:HeaderSummary;onSelect:(filters:TableFilter[])=>void;disabled:boolean}){
  const numeric=data.kind==='numeric';
  const categories=data.categories.slice(0,10);
  const items=numeric?data.bins.map(bin=>({label:`[${bin.filter_lower??bin.lower}, ${bin.filter_upper??bin.upper}${bin.upper_inclusive?']':')'}`,count:bin.count})):categories.map(item=>({label:item.value,count:item.count}));
  const [active,setActive]=useState(0),[selection,setSelection]=useState<[number,number]|null>(null);
  const drag=useRef<{id:number;start:number}|null>(null);
  useEffect(()=>{setActive(0);setSelection(null);drag.current=null;},[data]);
  const maximum=Math.max(1,...items.map(item=>item.count));
  const low=data.bins[0]?.lower??0,high=data.bins.at(-1)?.upper??low;
  const span=high-low;
  const indexed=numeric&&(high===low||data.bins.some(bin=>bin.upper<=bin.lower));
  const position=(value:number)=>high===low?0:Number.isFinite(span)&&span>0?(value-low)/span:(value/2-low/2)/(high/2-low/2);
  const bounds=(index:number)=>numeric&&!indexed?{left:8+120*position(data.bins[index].lower),right:8+120*position(data.bins[index].upper)}:{left:8+120*index/items.length,right:8+120*(index+1)/items.length};
  const indexAt=(event:PointerEvent<HTMLButtonElement>)=>{
    const rect=event.currentTarget.getBoundingClientRect(),fraction=Math.max(0,Math.min(1,(136*(event.clientX-rect.left)/rect.width-8)/120));
    return numeric&&!indexed?Math.max(0,data.bins.findIndex((bin,i)=>fraction<position(bin.upper)||i===data.bins.length-1)):Math.min(items.length-1,Math.floor(fraction*items.length));
  };
  const choose=(first:number,last:number)=>{if(!disabled)onSelect(summarySelection(column,data,first,last));};
  function down(event:PointerEvent<HTMLButtonElement>){
    if(event.button!==0||disabled)return;event.preventDefault();event.stopPropagation();
    const index=indexAt(event);drag.current={id:event.pointerId,start:index};setActive(index);setSelection([index,index]);event.currentTarget.setPointerCapture(event.pointerId);event.currentTarget.focus({preventScroll:true});
  }
  function up(event:PointerEvent<HTMLButtonElement>){
    const current=drag.current;if(!current||current.id!==event.pointerId)return;event.stopPropagation();drag.current=null;
    const last=indexAt(event);setSelection(null);if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId);choose(current.start,last);
  }
  function keyboard(event:KeyboardEvent<HTMLButtonElement>){
    if(event.key==='Escape'){if(selection||drag.current){event.preventDefault();event.stopPropagation();drag.current=null;setSelection(null);}return;}
    if(event.key==='Enter'||event.key===' '){event.preventDefault();event.stopPropagation();choose(selection?.[0]??active,selection?.[1]??active);return;}
    const next=event.key==='ArrowLeft'?Math.max(0,active-1):event.key==='ArrowRight'?Math.min(items.length-1,active+1):event.key==='Home'?0:event.key==='End'?items.length-1:null;
    if(next===null)return;event.preventDefault();event.stopPropagation();setActive(next);setSelection(event.shiftKey?[selection?.[0]??active,next]:[next,next]);
  }
  const selected=selection?{left:bounds(Math.min(...selection)).left,right:bounds(Math.max(...selection)).right}:null;
  const basis=data.coverage==='full'?t('All rows'):t('Random sample');
  const description=`${column} · ${basis} · ${data.analyzed_rows}\n${items.map(item=>`${item.label}: ${item.count}`).join('\n')}`;
  const item=items[Math.min(active,items.length-1)];
  return <div className="header-summary-plot"><svg viewBox="0 0 136 76" role="img" aria-label={description}>
    {items.map((item,index)=>{const box=bounds(index);return <rect key={index} x={box.left} width={Math.max(.5,box.right-box.left-1.5)} y={46-item.count/maximum*44} height={item.count/maximum*44}/>;})}
    <g className="header-summary-axis"><line x1={8} x2={128} y1={46} y2={46}/>{numeric?(high===low?[{x:68,value:low,anchor:'middle' as const}]:[{x:8,value:low,anchor:'start' as const},{x:68,value:low/2+high/2,anchor:'middle' as const},{x:128,value:high,anchor:'end' as const}]).map((tick,i)=><g key={i}><line x1={tick.x} x2={tick.x} y1={46} y2={49}/><text x={tick.x} y={64} textAnchor={tick.anchor}>{summaryTick(tick.value,locale())}</text></g>):items.map((item,index)=>{const x=8+120*(index+.5)/items.length;return <text key={index} x={x} y={51} textAnchor="end" transform={`rotate(-65 ${x} 51)`}>{categoryTick(item.label)}</text>;})}</g>
    {selected&&<rect className="header-summary-brush" x={selected.left} y={1} width={Math.max(1,selected.right-selected.left)} height={46}/>}
  </svg><button type="button" className="header-summary-hit" aria-label={tr`Filter distribution: ${column}`} disabled={disabled} title={disabled?t('Too many table filters. Remove a condition first.'):`${item?.label}: ${item?.count}\n${t('Click or drag to filter. Arrow keys select bins; Shift extends; Enter applies.')}`} onPointerDown={down} onPointerMove={event=>{const index=indexAt(event);setActive(index);if(drag.current)setSelection([drag.current.start,index]);}} onPointerUp={up} onPointerCancel={()=>{drag.current=null;setSelection(null);}} onKeyDown={keyboard}/></div>;
}
