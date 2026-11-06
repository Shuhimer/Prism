import {TableConditionBar} from './TableConditionBar';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { useDialogFocus } from '../../useDialogFocus';
import { ArrowDownWideNarrow, Filter, X } from 'lucide-react';
import { t, tr } from '../../i18n';
import { SelectField } from '../../components';
import { emptyTableView, type TableFilter, type TableView } from './tableView';
function TableViewDialog({ close, children, focusValue }: { close: () => void; children: ReactNode; focusValue: boolean }) {
  const focus = useDialogFocus(close);
  useEffect(() => { if (focusValue) focus.current?.querySelector<HTMLInputElement>('[data-filter-value]')?.focus(); }, [focusValue]);
  return createPortal(<div className="modal-backdrop table-view-backdrop"><section ref={focus} tabIndex={-1} role="dialog" aria-modal="true" aria-label={t("Filter and sort")} className="job-dialog table-view-dialog">
    <header><h2>{t("Filter and sort")}</h2><button className="icon-button" type="button" aria-label={t("닫기")} onClick={close}><X size={20}/></button></header>
    {children}
  </section></div>, document.body);
}
export function TableControls({ compact=false, columns, value, onChange, translateHeaders, remote, errorMessage, filterRequest }: {
  compact?: boolean; filterRequest?: { column: string; nonce: number } | null;
  columns: string[]; value: TableView; onChange: (view: TableView) => void; translateHeaders: boolean; remote: boolean; errorMessage?: string;
}) {
  const resetButton = useRef<HTMLButtonElement>(null),trigger=useRef<HTMLButtonElement>(null);
  function change(next:TableView){onChange(next);requestAnimationFrame(()=>trigger.current?.focus({preventScroll:true}));}
  const [open, setOpen] = useState(false);
  const [column, setColumn] = useState(''), [operator, setOperator] = useState<TableFilter['operator']>('contains'), [text, setText] = useState('');
  useEffect(() => { if (filterRequest) { setColumn(filterRequest.column); setOperator('contains'); setText(''); setOpen(true); } }, [filterRequest]);
  const labels = { contains: t("Contains text"), eq: t("Equals"), neq: t("Does not equal"), gt: t("Greater than"), lt: t("Less than"), is_null: t("Is empty (null)"), not_null: t("Is not empty") };
  const options = columns.map(name => ({ value: name, label: translateHeaders ? t(name) : name }));
  const active = value.table_filters.length > 0 || !!value.sort;
  return <div className="table-controls" data-export-ignore="true">
    {(!compact || active) && <button ref={trigger} type="button" className="table-controls-trigger" aria-label={t("Filter and sort")} aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}><Filter size={14} aria-hidden="true"/><span>{t("Filter and sort")}</span>{active && <span className="table-view-indicator">{value.table_filters.length} {t("Filters")}{value.sort && <> · {translateHeaders ? t(value.sort.column) : value.sort.column} {value.sort.direction === 'asc' ? '↑' : '↓'}</>}</span>}</button>}
    {!compact&&active&&<TableConditionBar value={value} labels={labels} columnLabel={column=>translateHeaders?t(column):column} remove={index=>change({...value,table_filters:value.table_filters.filter((_,i)=>i!==index)})} clearSort={()=>change({...value,sort:null})} reset={()=>change(emptyTableView)} expand={()=>setOpen(true)}/>}
    {open && <TableViewDialog focusValue={!!column} close={() => setOpen(false)}>
    <div className="table-controls-body">{errorMessage && <p className="context-status error" role="alert">{errorMessage}</p>}<p className="small-note">{remote ? t("Applies to all matching dataset rows on the server.") : t("Applies to the complete result shown by this table.")}</p>
      <form className="table-filter-form" onSubmit={event => { event.preventDefault(); if (!columns.includes(column)) return; onChange({ ...value, table_filters: [...value.table_filters, { column, operator, value: text }] }); setText(''); }}>
        <SelectField searchable label={t("Filter column")} value={column} onChange={setColumn} options={options}/>
        <SelectField label={t("Filter condition")} value={operator} onChange={v => setOperator((v || 'contains') as TableFilter['operator'])} options={Object.entries(labels).map(([value, label]) => ({ value, label }))}/>
        {!['is_null', 'not_null'].includes(operator) && <label className="field"><span>{t("Filter value")}</span><input data-filter-value maxLength={1000} value={text} onChange={event => setText(event.target.value)} /></label>}
        <button className="button" type="submit" disabled={!columns.includes(column) || value.table_filters.length >= 100}>{t("Add filter")}</button>
      </form>
      <div className="table-sort-form"><ArrowDownWideNarrow size={16} aria-hidden="true"/><SelectField searchable label={t("Sort column")} empty={t("Original order")} value={value.sort?.column || ''} onChange={column => onChange({ ...value, sort: column ? { column, direction: value.sort?.direction || 'asc' } : null })} options={options}/><SelectField label={t("Sort direction")} value={value.sort?.direction || 'asc'} disabled={!value.sort} onChange={direction => value.sort && onChange({ ...value, sort: { ...value.sort, direction: direction === 'desc' ? 'desc' : 'asc' } })} options={[{ value: 'asc', label: t("Ascending") }, { value: 'desc', label: t("Descending") }]}/></div>
      <div className="table-active-filters">{value.table_filters.map((filter, i) => <button type="button" className="button" key={i} aria-label={tr`Remove filter: ${filter.column}`} onClick={() => { onChange({ ...value, table_filters: value.table_filters.filter((_, n) => n !== i) }); resetButton.current?.focus(); }}><span>{translateHeaders ? t(filter.column) : filter.column} · {labels[filter.operator]} {['is_null', 'not_null'].includes(filter.operator) ? '' : filter.value}</span><X size={12}/></button>)}<button ref={resetButton} type="button" className="text-button" onClick={() => onChange(emptyTableView)}>{t("Reset table view")}</button></div>
    </div></TableViewDialog>}
  </div>;
}
