import {useState} from 'react';
import {Database} from 'lucide-react';
import {Handle,Position,type Node,type NodeProps} from '@xyflow/react';
import {t} from '../../i18n';
export type DatasetCard=Node<{name:string;columns:{name:string;dtype:string}[];unavailable:boolean;loading:boolean;error:string;retry:()=>void},'dataset'>;
const ROW_HEIGHT=28;
export function DatasetNode({data,selected}:NodeProps<DatasetCard>){
 const [search,setSearch]=useState(''),[scroll,setScroll]=useState(0);
 const visible=data.columns.filter(column=>column.name.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()));
 const start=Math.max(0,Math.min(Math.floor(scroll/ROW_HEIGHT)-3,Math.max(0,visible.length-6)));
 return <section className={`relation-node ${selected?'selected':''}`}>
  {[Position.Left,Position.Right].map(side=><span key={side}><Handle id={`target-${side}`} type="target" position={side} className="relation-handle relation-handle-target" title={t('Connection target')} style={{top:'60%'}}/><Handle id={`source-${side}`} type="source" position={side} className="relation-handle relation-handle-source" title={t('Start connection')} style={{top:'40%'}}/></span>)}
  <header><Database size={16}/><strong title={data.name}>{data.name}</strong></header>
  {data.unavailable?<p role="status">{t('Dataset unavailable')}</p>:data.loading?<p role="status">{t('Loading columns…')}</p>:data.error?<div className="relation-node-error"><p role="alert">{t('Unable to load dataset columns.')}</p><button type="button" className="text-button nodrag" onClick={data.retry}>{t('다시 조회')}</button></div>:<>
   <input className="nodrag" aria-label={`${data.name} ${t('Search columns')}`} placeholder={t('Search columns')} value={search} onChange={event=>{setSearch(event.target.value);setScroll(0);event.currentTarget.nextElementSibling?.scrollTo(0,0);}}/>
   <div className="relation-columns nodrag nowheel" aria-label={`${data.name} ${t('컬럼 목록')}`} tabIndex={0} onScroll={event=>setScroll(event.currentTarget.scrollTop)}>
    <div className="relation-column-spacer" style={{height:visible.length*ROW_HEIGHT}}><div className="relation-column-window" style={{top:start*ROW_HEIGHT}}>{visible.slice(start,start+12).map(column=><div className="relation-column-row" key={column.name}><span title={column.name}>{column.name}</span><small>{column.dtype}</small></div>)}</div></div>
    {!visible.length&&<p role="status">{t('No matching columns.')}</p>}
   </div><small className="relation-column-count">{visible.length} / {data.columns.length} {t('컬럼')}</small>
  </>}
 </section>;
}
