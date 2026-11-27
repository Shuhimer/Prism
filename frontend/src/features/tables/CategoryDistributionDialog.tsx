import {dialogHost} from '../inputs/dialogHost';
import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {X,ChevronLeft,ChevronRight} from 'lucide-react';
import {useDialogFocus} from '../../useDialogFocus';
import {t,tr,tx} from '../../i18n';
import type {HeaderSummary,HeaderSummaryOptions} from './headerSummary';
import type {TableFilter} from './tableView';
import {categoryValuePresentation,distributionBasis} from '../datasets/distribution';
import {categoryValueLabel} from '../datasets/categoryValueLabel';
import './headerSummary.css';

type Loader=(signal:AbortSignal,options:HeaderSummaryOptions)=>Promise<HeaderSummary>;
/** On-demand, cancellable category pages; never loads an entire source column. */
export function CategoryDistributionDialog({column,load,revision,close,apply,canApply=true,anchor}:{anchor?:Element|null;column:string;load:Loader;revision:string;close:()=>void;apply?:(filters:TableFilter[])=>void;canApply?:boolean}){
  const [host]=useState(()=>dialogHost(anchor));
  const focus=useDialogFocus(close),search=useRef<HTMLInputElement>(null),latest=useRef(load);latest.current=load;
  const [query,setQuery]=useState(''),[offset,setOffset]=useState(0),[retry,setRetry]=useState(0);
  const [data,setData]=useState<HeaderSummary|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState(false),[selected,setSelected]=useState<string[]>([]);
  useEffect(()=>{search.current?.focus();},[]);
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);setError(false);setData(null);
    const timer=setTimeout(()=>{latest.current(controller.signal,{offset,search:query}).then(value=>{if(!controller.signal.aborted)setData(value);}).catch(()=>{if(!controller.signal.aborted)setError(true);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});},150);
    return()=>{clearTimeout(timer);controller.abort();};
  },[query,offset,revision,retry]);
  function choose(value:string){setSelected(old=>old.includes(value)?old.filter(item=>item!==value):old.length<50?[...old,value]:old);}
  function commit(operator:'in'|'not_in'){apply?.([{column,operator,value:'',values:selected}]);}
  const maximum=Math.max(1,...(data?.categories||[]).map(item=>item.count));
  return createPortal(<div className="modal-backdrop category-distribution-backdrop" onPointerDown={event=>event.stopPropagation()} onClick={event=>event.stopPropagation()} onWheel={event=>event.stopPropagation()}><section ref={focus} tabIndex={-1} role="dialog" aria-modal="true" aria-label={tr`Category distribution: ${column}`} className="category-distribution-dialog panel">
    <header><h2>{tr`Category distribution: ${column}`}</h2><button type="button" className="icon-button" aria-label={t('닫기')} onClick={close}><X size={18}/></button></header>
    <div className="category-distribution-search"><input ref={search} type="search" maxLength={200} value={query} aria-label={t('Search categories')} placeholder={t('Search categories')} onChange={event=>{setQuery(event.target.value);setOffset(0);}}/><span className="small-note">{loading?t('Loading distribution…'):data?<>{t(distributionBasis(data))}{' · '}{data.analyzed_rows.toLocaleString()}{' · '}{tx('{0} categories',[data.category_total??data.categories.length])}</>:''}</span></div>
    <div className="category-distribution-body" aria-busy={loading}>
      {error?<p role="alert">{t('Distribution could not be loaded.')} <button type="button" className="text-button" onClick={()=>setRetry(n=>n+1)}>{t('다시 시도')}</button></p>:loading?<p role="status">{t('Loading distribution…')}</p>:!data?.categories.length?<p role="status">{t('검색 결과 없음')}</p>:<ul>{data.categories.map(item=>{const presentation=categoryValueLabel(categoryValuePresentation(item.value));return <li key={item.value}><label title={item.value}>{apply&&<input type="checkbox" checked={selected.includes(item.value)} disabled={(!selected.includes(item.value)&&selected.length>=50)||item.value.length>1000} onChange={()=>choose(item.value)}/>}<span className="category-distribution-label"><span aria-label={presentation.accessibleLabel}>{item.value?presentation.display:t('Empty text')}{presentation.note&&<small className="category-distribution-whitespace">{presentation.note}</small>}</span><span className="category-distribution-bar"><i style={{width:`${100*item.count/maximum}%`}}/></span></span><span className="category-distribution-count">{item.count.toLocaleString()} · {item.percentage.toFixed(1)}%</span></label></li>;})}</ul>}
    </div>
    <footer>{apply&&!canApply&&<p className="small-note" role="status">{t('Too many table filters. Remove a condition first.')}</p>}<div className="category-distribution-pages"><button type="button" className="icon-button" disabled={loading||offset===0} aria-label={t('Previous category page')} onClick={()=>setOffset(n=>Math.max(0,n-50))}><ChevronLeft size={16}/></button><span>{Math.floor(offset/50)+1}</span><button type="button" className="icon-button" disabled={loading||!data?.has_more_categories} aria-label={t('Next category page')} onClick={()=>setOffset(n=>n+50)}><ChevronRight size={16}/></button></div>{apply&&<><span className="small-note">{tx('{0} selected',[selected.length])}{selected.length>=50&&<span role="status"> · {t('Select up to 50 values.')}</span>}</span><button type="button" className="button" disabled={!selected.length||loading||!canApply} onClick={()=>commit('not_in')}>{t('Exclude selected values')}</button><button type="button" className="button primary" disabled={!selected.length||loading||!canApply} onClick={()=>commit('in')}>{t('Apply filter')}</button></>}</footer>
  </section></div>,host);
}
