import {useEffect,useState,useRef} from 'react';
import {CategoryDistributionDialog} from './CategoryDistributionDialog';
import {RotateCcw,X,Ellipsis} from 'lucide-react';
import type {DistributionEntry} from '../datasets/distributionPool';
import {t,tr} from '../../i18n';
import type {HeaderSummary,HeaderSummaryOptions} from './headerSummary';
import type {TableFilter} from './tableView';
import {HeaderSummaryPlot} from './HeaderSummaryPlot';
export {useHeaderSummary} from './useHeaderSummary';
import './headerSummary.css';
export function HeaderSummaryCell({column,entry,retry,onSelect,onClear,loadMore,revision,selected=false,remaining=100}:{column:string;entry?:DistributionEntry<HeaderSummary>;retry:()=>void;loadMore:(signal:AbortSignal,options:HeaderSummaryOptions)=>Promise<HeaderSummary>;revision:string;onSelect:(filters:TableFilter[])=>void;onClear:()=>void;selected?:boolean;remaining?:number}){
  const [more,setMore]=useState(false);
  const moreTrigger=useRef<HTMLButtonElement>(null);
  useEffect(()=>setMore(false),[revision]);
  if(entry?.error)return <button type="button" className="header-summary-retry" aria-label={tr`Retry summary: ${column}`} title={t('Distribution could not be loaded.')} onClick={retry}><RotateCcw size={14}/></button>;
  const data=entry?.value;
  if(!data)return <span className="header-summary-loading" aria-label={t('Loading distribution…')}/>;
  if(data.status==='unavailable')return <span className="header-summary-note" tabIndex={0} role="note" aria-label={t(data.reason||'Distribution unavailable for this column.')} title={t(data.reason||'Distribution unavailable for this column.')}>{t('Distribution unavailable for this column.')}</span>;
  return <div className="header-summary-content">{data.valid_count&&data.status==='ready'?<HeaderSummaryPlot column={column} data={data} onSelect={onSelect} disabled={remaining<(data.kind==='numeric'?2:1)}/>:<span className="header-summary-note">{t('No valid values')}</span>}{selected&&<button type="button" className="header-summary-clear" aria-label={tr`Clear distribution filter: ${column}`} title={t('Clear distribution filter')} onPointerDown={event=>event.stopPropagation()} onClick={event=>{event.stopPropagation();onClear();}}><X size={12}/></button>}{data.kind==='categorical'&&(data.other_count>0||(data.category_total??0)>10)&&<button type="button" ref={moreTrigger} className="header-summary-more" aria-label={tr`More distribution: ${column}`} title={t('More distribution')} onPointerDown={event=>event.stopPropagation()} onClick={event=>{event.stopPropagation();setMore(true);}}><Ellipsis size={14}/></button>}{more&&<CategoryDistributionDialog anchor={moreTrigger.current} column={column} revision={revision} load={loadMore} canApply={remaining>=1} close={()=>setMore(false)} apply={filters=>{setMore(false);onSelect(filters);}}/>}</div>;
}
