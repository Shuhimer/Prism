import {ArrowDownWideNarrow,RotateCcw,X} from 'lucide-react';
import {t,tr,tx} from '../../i18n';
import {tableSorts,tableFilterValue,tableFilterDisplayValue, type TableFilter, type TableView} from './tableView';
import './tableConditions.css';
export function TableConditionBar({value,filterLabel,columnLabel,remove,clearSort,reset,expand}:{value:TableView;filterLabel:(filter:TableFilter)=>string;columnLabel:(column:string)=>string;remove:(index:number)=>void;clearSort:(column:string)=>void;reset:()=>void;expand:()=>void}){
 return <div className="table-condition-bar" role="group" aria-label={t('Applied table conditions')}>
  {value.table_filters.slice(0,3).map((filter,index)=>{
   const text=`${columnLabel(filter.column)} · ${filterLabel(filter)}${['is_null','not_null'].includes(filter.operator)?'':` ${tableFilterValue(filter)}`}`;
   const display=`${columnLabel(filter.column)} · ${filterLabel(filter)}${['is_null','not_null'].includes(filter.operator)?'':` ${tableFilterDisplayValue(filter)}`}`;
   return <button type="button" className="table-condition-chip" key={`${filter.column}-${index}`} title={text} aria-label={tr`Remove condition: ${text}`} onClick={()=>remove(index)}><span>{display}</span><X size={13} aria-hidden="true"/></button>;
  })}
  {value.table_filters.length>3&&<button type="button" className="text-button" aria-label={t('Show all table conditions')} onClick={expand}>{tx('+{0} more',[value.table_filters.length-3])}</button>}
  {tableSorts(value).map((sort,index)=><button key={sort.column} type="button" className="table-condition-chip table-sort-chip" title={t('Clear sort')} aria-label={`${t('Clear sort')}: ${columnLabel(sort.column)}`} onClick={()=>clearSort(sort.column)}><ArrowDownWideNarrow size={14} aria-hidden="true"/><span>{index+1}. {columnLabel(sort.column)} · {t(sort.direction==='asc'?'Ascending':'Descending')}</span><X size={13} aria-hidden="true"/></button>)}
  <button type="button" className="icon-button table-condition-reset" title={t('Reset table view')} aria-label={t('Reset table view')} onClick={reset}><RotateCcw size={14} aria-hidden="true"/></button>
 </div>;
}
