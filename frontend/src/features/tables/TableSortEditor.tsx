import {useRef} from 'react';
import {ArrowUp, ArrowDown, X} from 'lucide-react';
import {SelectField} from '../inputs/SelectField';
import {t, tr} from '../../i18n';
import {MAX_SORT_COLUMNS, tableSorts, setTableSort, type TableView} from './tableView';

/** Controlled editor: no fetching, persistence or dataset-specific state. */
export function TableSortEditor({value, columns, columnLabel, onChange}: {
  value: TableView; columns: string[]; columnLabel: (column: string) => string; onChange: (view: TableView) => void;
}) {
  const sorts = tableSorts(value);
  const root=useRef<HTMLElement>(null), rows=useRef(new Map<string,HTMLDivElement>());
  function focusRow(column?:string) {
    requestAnimationFrame(()=>{
      const target=column?rows.current.get(column):root.current?.querySelector<HTMLElement>('.table-sort-add');
      target?.querySelector<HTMLElement>('select:not(:disabled),input:not(:disabled),button:not(:disabled)')?.focus({preventScroll:true});
    });
  }
  function remove(index:number) {
    const column=sorts[index].column;
    onChange(setTableSort(value,column,null));
    focusRow(sorts[index+1]?.column||sorts[index-1]?.column);
  }
  function move(index: number, offset: number) {
    const next = [...sorts];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    onChange({...value, sort: next});
    focusRow(sorts[index].column);
  }
  return <section ref={root} className="table-sort-editor" aria-label={t('Sort priority')}>
    <h3>{t('Sort priority')}</h3>
    <p className="small-note">{t('Sort in order, up to 5 columns. Nulls appear last.')}</p>
    {sorts.map((item, index) => <div className="table-sort-level" key={item.column} ref={node=>{if(node)rows.current.set(item.column,node);else rows.current.delete(item.column);}}>
      <span className="table-sort-priority">{index + 1}</span><span className="table-sort-name" title={columnLabel(item.column)}>{columnLabel(item.column)}</span>
      <SelectField label={tr`Sort direction: ${columnLabel(item.column)}`} value={item.direction} onChange={direction=>onChange(setTableSort(value,item.column,direction==='desc'?'desc':'asc'))} options={[{value:'asc',label:t('Ascending')},{value:'desc',label:t('Descending')}]}/>
      <div className="table-sort-level-actions"><button type="button" className="icon-button" disabled={index===0} aria-label={tr`Increase sort priority: ${columnLabel(item.column)}`} onClick={()=>move(index,-1)}><ArrowUp size={14}/></button><button type="button" className="icon-button" disabled={index===sorts.length-1} aria-label={tr`Decrease sort priority: ${columnLabel(item.column)}`} onClick={()=>move(index,1)}><ArrowDown size={14}/></button><button type="button" className="icon-button" aria-label={tr`Remove sort: ${columnLabel(item.column)}`} onClick={()=>remove(index)}><X size={14}/></button></div>
    </div>)}
    <div className="table-sort-add"><SelectField searchable label={t('Add sort column')} empty={t('Choose a column')} value="" disabled={sorts.length>=MAX_SORT_COLUMNS} onChange={column=>{if(column){onChange(setTableSort(value,column,'asc'));if(sorts.length+1>=MAX_SORT_COLUMNS)focusRow(column);}}} options={columns.filter(column=>!sorts.some(item=>item.column===column)).map(column=>({value:column,label:columnLabel(column)}))}/></div>
    {sorts.length>=MAX_SORT_COLUMNS&&<p className="small-note" role="status">{t('Up to 5 sort columns. Remove a sort to add another.')}</p>}
    {sorts.length>0&&<button type="button" className="text-button" onClick={()=>{onChange({...value,sort:null});focusRow();}}>{t('Clear all sorts')}</button>}
  </section>;
}
