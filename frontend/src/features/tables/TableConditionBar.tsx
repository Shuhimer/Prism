import {ArrowDownWideNarrow,RotateCcw,X} from 'lucide-react';
import {t,tr,tx} from '../../i18n';
import type {TableFilter,TableView} from './tableView';
import './tableConditions.css';
export function TableConditionBar({value,labels,columnLabel,remove,clearSort,reset,expand}:{value:TableView;labels:Record<TableFilter['operator'],string>;columnLabel:(column:string)=>string;remove:(index:number)=>void;clearSort:()=>void;reset:()=>void;expand:()=>void}){
 return <div className="table-condition-bar" role="group" aria-label={t('Applied table conditions')}>
  {value.table_filters.slice(0,3).map((filter,index)=>{
   const text=`${columnLabel(filter.column)} · ${labels[filter.operator]}${['is_null','not_null'].includes(filter.operator)?'':` ${filter.value}`}`;
   return <button type="button" className="table-condition-chip" key={`${filter.column}-${index}`} title={text} aria-label={tr`Remove condition: ${text}`} onClick={()=>remove(index)}><span>{text}</span><X size={13} aria-hidden="true"/></button>;
  })}
  {value.table_filters.length>3&&<button type="button" className="text-button" aria-label={t('Show all table conditions')} onClick={expand}>{tx('+{0} more',[value.table_filters.length-3])}</button>}
  {value.sort&&<button type="button" className="table-condition-chip table-sort-chip" title={t('Clear sort')} aria-label={`${t('Clear sort')}: ${columnLabel(value.sort.column)}`} onClick={clearSort}><ArrowDownWideNarrow size={14} aria-hidden="true"/><span>{columnLabel(value.sort.column)} · {t(value.sort.direction==='asc'?'Ascending':'Descending')}</span><X size={13} aria-hidden="true"/></button>}
  <button type="button" className="icon-button table-condition-reset" title={t('Reset table view')} aria-label={t('Reset table view')} onClick={reset}><RotateCcw size={14} aria-hidden="true"/></button>
 </div>;
}
