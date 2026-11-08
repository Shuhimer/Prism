import {dialogHost} from '../inputs/dialogHost';
import {HelpTip} from '../inputs/HelpTip';
import {filterLabels} from './tableLabels';
import {TableSortEditor} from './TableSortEditor';
import {TableConditionBar} from './TableConditionBar';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { useDialogFocus } from '../../useDialogFocus';
import { Filter, ChartNoAxesColumn, X } from 'lucide-react';
import { t, tr } from '../../i18n';
import { SelectField } from '../inputs/SelectField';
import { emptyTableView, tableFilterValue, tableSorts, filterOperators, type TableColumnKind, type TableFilter, type TableView } from './tableView';
function TableViewDialog({ close, children, focusValue, anchor }: {anchor?:Element|null; close: () => void; children: ReactNode; focusValue: boolean }) {
  const [host]=useState(()=>dialogHost(anchor));
  const focus = useDialogFocus(close);
  useEffect(() => { if (focusValue) focus.current?.querySelector<HTMLInputElement>('[data-filter-value]')?.focus(); }, [focusValue]);
  return createPortal(<div className="modal-backdrop table-view-backdrop"><section ref={focus} tabIndex={-1} role="dialog" aria-modal="true" aria-label={t("Filter and sort")} className="job-dialog table-view-dialog">
    <header><h2>{t("Filter and sort")}</h2><button className="icon-button" type="button" aria-label={t("닫기")} onClick={close}><X size={20}/></button></header>
    {children}
  </section></div>, host);
}
export function TableControls({ compact=false, summaryEnabled=false, onSummaryChange, summaryAvailable=false, kinds={}, columns, value, onChange, translateHeaders, remote, errorMessage, filterRequest }: {
  summaryEnabled?:boolean;onSummaryChange?:(enabled:boolean)=>void;summaryAvailable?:boolean;
  kinds?: Record<string, TableColumnKind>; compact?: boolean; filterRequest?: { column: string; nonce: number } | null;
  columns: string[]; value: TableView; onChange: (view: TableView) => void; translateHeaders: boolean; remote: boolean; errorMessage?: string;
}) {
  const resetButton = useRef<HTMLButtonElement>(null),trigger=useRef<HTMLButtonElement>(null),root=useRef<HTMLDivElement>(null);
  function change(next:TableView){onChange(next);requestAnimationFrame(()=>trigger.current?.focus({preventScroll:true}));}
  const [open, setOpen] = useState(false);
  const [column, setColumn] = useState(''), [operator, setOperator] = useState<TableFilter['operator']>('contains'), [text, setText] = useState('');
  useEffect(() => { if (filterRequest) { setColumn(filterRequest.column); setOperator(filterOperators(kinds[filterRequest.column]||'text')[0]); setText(''); setOpen(true); } }, [filterRequest]);

  const options = columns.map(name => ({ value: name, label: translateHeaders ? t(name) : name }));
  const sorts=tableSorts(value), kind=kinds[column]||'text', operators=filterOperators(kind);
  useEffect(()=>{setOperator(current=>filterOperators(kind).includes(current)?current:filterOperators(kind)[0]);},[kind]);
  const labels=filterLabels(kind,t);
  const labelFor=(filter:TableFilter)=>filterLabels(kinds[filter.column]||'text',t)[filter.operator];
  const active = value.table_filters.length > 0 || sorts.length>0;
  return <div ref={root} className="table-controls" data-export-ignore="true">
    <div className="table-controls-toolbar">{(!compact || active || summaryEnabled) && <button ref={trigger} type="button" className="table-controls-trigger" aria-label={t("Filter and sort")} aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}><Filter size={14} aria-hidden="true"/><span>{t("Filter and sort")}</span>{active && <span className="table-view-indicator">{value.table_filters.length} {t("Filters")}{sorts.length>0 && <> · {sorts.map((item,i)=>`${i+1}. ${translateHeaders?t(item.column):item.column} ${item.direction==='asc'?'↑':'↓'}`).join(' · ')}</>}</span>}</button>}
    {(!compact||active||summaryEnabled)&&onSummaryChange&&summaryAvailable&&<button type="button" className="table-header-summary-toggle" aria-pressed={summaryEnabled} onClick={()=>onSummaryChange(!summaryEnabled)}><ChartNoAxesColumn size={14} aria-hidden="true"/>{t('Header summary')}</button>}{!compact&&remote&&<HelpTip label={t('Table navigation')}>{t('Scroll to explore. Only visible rows and columns are fetched.')}</HelpTip>}</div>
    {!compact&&active&&<TableConditionBar value={value} filterLabel={labelFor} columnLabel={column=>translateHeaders?t(column):column} remove={index=>change({...value,table_filters:value.table_filters.filter((_,i)=>i!==index)})} clearSort={column=>change({...value,sort:sorts.length>1?sorts.filter(item=>item.column!==column):null})} reset={()=>change(emptyTableView)} expand={()=>setOpen(true)}/>}
    {open && <TableViewDialog anchor={root.current} focusValue={!!column} close={() => setOpen(false)}>
    <div className="table-controls-body">{errorMessage && <p className="context-status error" role="alert">{errorMessage}</p>}<p className="small-note">{remote ? t("Applies to all matching dataset rows on the server.") : t("Applies to the complete result shown by this table.")}</p>
      <form className="table-filter-form" onSubmit={event => { event.preventDefault(); if (!columns.includes(column)) return; onChange({ ...value, table_filters: [...value.table_filters, { column, operator, value: kind==='boolean'?(text||'true'):text }] }); setText(''); }}>
        <SelectField searchable label={t("Filter column")} value={column} onChange={column=>{setColumn(column);setOperator(filterOperators(kinds[column]||'text')[0]);setText('');}} options={options}/>
        <SelectField label={t("Filter condition")} value={operator} onChange={v => setOperator((v || filterOperators(kind)[0]) as TableFilter['operator'])} options={operators.map(value=>({value,label:labels[value]}))}/>
        {!['is_null', 'not_null'].includes(operator) && (kind==='boolean'?<SelectField label={t('Filter value')} value={text||'true'} onChange={setText} options={[{value:'true',label:t('True')},{value:'false',label:t('False')}]}/>:<label className="field"><span>{t("Filter value")}</span><input data-filter-value type={kind==='numeric'?'number':kind==='date'?'date':kind==='datetime'?'datetime-local':'text'} step={kind==='numeric'?'any':kind==='datetime'?'0.001':undefined} maxLength={1000} required={kind!=='text'} value={text} onChange={event => setText(event.target.value)} /></label>)}
        <button className="button" type="submit" disabled={!columns.includes(column) || value.table_filters.length >= 100}>{t("Add filter")}</button>
      </form>
      <TableSortEditor value={value} columns={columns} columnLabel={column=>translateHeaders?t(column):column} onChange={onChange}/>
      <div className="table-active-filters">{value.table_filters.map((filter, i) => <button type="button" className="button" key={i} aria-label={tr`Remove filter: ${filter.column}`} onClick={() => { onChange({ ...value, table_filters: value.table_filters.filter((_, n) => n !== i) }); resetButton.current?.focus(); }}><span>{translateHeaders ? t(filter.column) : filter.column} · {labelFor(filter)} {['is_null', 'not_null'].includes(filter.operator) ? '' : tableFilterValue(filter)}</span><X size={12}/></button>)}<button ref={resetButton} type="button" className="text-button" onClick={() => onChange(emptyTableView)}>{t("Reset table view")}</button></div>
    </div></TableViewDialog>}
  </div>;
}
