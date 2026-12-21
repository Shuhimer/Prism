import {HeaderSummaryCell,useHeaderSummary} from './HeaderSummary';
import {summarizeHeader,type HeaderSummaryLoader} from './headerSummary';
import {columnActions, cellActions, type TableActionContext} from './tableActions';
import { useContextMenu } from '../context-menu/ContextMenu';
import { copyText } from '../context-menu/clipboard';
import { Search } from 'lucide-react';
import { TableControls } from './TableControls';
import { applyTableView, emptyTableView, nextTableSort, setHeaderSelection, tableSorts, tableColumnKinds, MAX_SORT_COLUMNS, type TableView } from './tableView';
import { t, tr, tx } from '../../i18n';
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from 'react';
import {formatNumber} from './numberFormat';
import {locale} from '../../i18n';
const number=(value:unknown)=>formatNumber(value,locale());
import type { Cell } from '../../types';
import { axisWindow, itemPosition } from './virtualGrid';

export type TableViewport = { rowStart: number; rowEnd: number; columnStart: number; columnEnd: number };
export type TableProps = {
  cellHighlight?:(column:string,row:Record<string,Cell>)=>string|undefined;
  cellText?:(column:string,value:Cell,row:Record<string,Cell>)=>string|undefined;
  compact?: boolean;
  loadHeaderSummary?:HeaderSummaryLoader;
  summaryRevision?:string;
  columnTypes?: Record<string, string>;
  errorMessage?: string;
  view?: TableView;
  onViewChange?: (view: TableView) => void;
  columns: string[];
  translateHeaders?: boolean | ((column: string) => string);
  rows: Record<string, Cell>[];
  /** Counts exclude the row-number column and header row. */
  totalRows?: number;
  totalColumns?: number;
  /** Absolute indexes represented by rows[0] and columns[0]. */
  rowOffset?: number;
  columnOffset?: number;
  /** End-exclusive requested window, including five rows/two columns of overscan. */
  onViewportChange?: (viewport: TableViewport) => void;
  label?: string;
  loading?: boolean;
  onCellClick?: (column: string, value: Cell, event: MouseEvent<HTMLTableCellElement> | KeyboardEvent<HTMLTableCellElement>) => void;
  onRowActivate?: (row:Record<string,Cell>)=>void;
  selectedCells?: { column: string; values: (string | null)[] };
};
const ROW = 32, COLUMN = 160, INDEX = 48, HEIGHT = 340;

/** A two-axis virtual grid. Existing Table rows/columns callers need no changes. */
const emptyColumnTypes:Record<string,string>={};
export function VirtualTable({ cellHighlight, cellText, compact=false, loadHeaderSummary, summaryRevision='', columnTypes=emptyColumnTypes, errorMessage, columns, rows: suppliedRows, view: controlledView, onViewChange, translateHeaders=false, totalRows: suppliedTotal = suppliedRows.length, totalColumns = columns.length, rowOffset = 0, columnOffset = 0, onViewportChange, label = t("데이터 표"), loading = false, onCellClick, onRowActivate, selectedCells }: TableProps) {
  const columnLabel = (column: string) => {
    if (!translateHeaders) return column;
    return t(typeof translateHeaders === 'function' ? translateHeaders(column) : column);
  };
  const contextMenu=useContextMenu();
  const [showSummary,setShowSummary]=useState(false);
  const HEADER=32+(showSummary?88:0);
  function headerActions(column:string,doc:Document){return [...columnActions(actionContext(column,doc)),...(!remote||loadHeaderSummary?[{label:showSummary?t('Hide header summary'):t('Show header summary'),separator:true,run:()=>setShowSummary(value=>!value)}]:[])];}
  function actionContext(column:string,doc:Document):TableActionContext {
    return {view,column,change:changeView,t,copy:text=>copyText(text,doc),filter:()=>setFilterRequest(previous=>({column,nonce:(previous?.nonce||0)+1}))};
  }
  const [filterRequest, setFilterRequest] = useState<{ column: string; nonce: number } | null>(null);
  const [localView, setLocalView] = useState<TableView>(emptyTableView);
  const view = controlledView || localView;
  const sorts = tableSorts(view);
  const kinds = useMemo(() => tableColumnKinds(columns, suppliedRows, columnTypes), [columns, suppliedRows, columnTypes]);
  const remote = !!onViewportChange;
  const rows = useMemo(() => remote ? suppliedRows : applyTableView(suppliedRows, view,columnTypes), [remote, suppliedRows, view,columnTypes]);
  const totalRows = remote ? suppliedTotal : rows.length;
  const viewKey = JSON.stringify(view);
  function changeView(next: TableView) { if (onViewChange) onViewChange(next); else setLocalView(next); }
  const scroller = useRef<HTMLDivElement>(null);
  const frame = useRef(0);
  const anchor = useRef<{ physical: number; logical: number } | null>(null);
  const [jumpText, setJumpText] = useState('1');
  const [focusedCell,setFocusedCell]=useState({row:0,column:0});
  const pendingFocus=useRef(false);
  const callback = useRef(onViewportChange); callback.current = onViewportChange;
  const [viewport, setViewport] = useState({ measured: false, width: 800, height: Math.min(HEIGHT, HEADER + totalRows * ROW), top: 0, left: 0, logicalTop: undefined as number | undefined });
  const contentHeight = HEADER + Math.max(0, totalRows) * ROW + (totalColumns * COLUMN + INDEX > viewport.width ? 16 : 0);
  const height = `min(${contentHeight}px, var(--table-viewport-limit, ${HEIGHT}px))`;
  function measure() {
    const node = scroller.current;
    if (!node) return;
    if (anchor.current && Math.abs(node.scrollTop - anchor.current.physical) > .25) anchor.current = null;
    const next = { measured: true, width: node.clientWidth, height: node.clientHeight, top: node.scrollTop, left: node.scrollLeft, logicalTop: anchor.current?.logical };
    setViewport(current => Object.keys(next).every(key => next[key as keyof typeof next] === current[key as keyof typeof next]) ? current : next);
  }
  useLayoutEffect(() => {
    const node = scroller.current;
    if (!node) return;
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => { observer.disconnect(); cancelAnimationFrame(frame.current); };
  }, []);
  useLayoutEffect(measure, [totalRows, totalColumns, height]);
  function scroll() {
    if (frame.current) cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => { frame.current = 0; measure(); });
  }
  function jumpLogical(requested: number) {
    const node = scroller.current;
    if (!node || !Number.isFinite(requested)) return;
    const logicalRange = Math.max(0, HEADER + totalRows * ROW - node.clientHeight);
    const logical = Math.max(0, Math.min(logicalRange, requested));
    const physicalRange = Math.max(0, axisWindow(totalRows, ROW, node.clientHeight, 0, HEADER, 5).extent - node.clientHeight);
    node.scrollTop = logicalRange ? logical * physicalRange / logicalRange : 0;
    // Browsers round scrollTop. Keep a logical anchor independent of that rounded
    // pixel so a direct row jump never skips hundreds of rows in a huge dataset.
    anchor.current = { physical: node.scrollTop, logical };
    measure();
  }
  useLayoutEffect(() => { setJumpText('1'); jumpLogical(0); }, [viewKey]);
  function keyboard(event: KeyboardEvent<HTMLDivElement>) {
    if (event.target !== event.currentTarget) return;
    const increments: Record<string, number> = { ArrowDown: ROW, ArrowUp: -ROW, PageDown: Math.max(ROW, viewport.height - HEADER), PageUp: -Math.max(ROW, viewport.height - HEADER) };
    if (event.key in increments) { event.preventDefault(); jumpLogical(vertical.logicalScroll + increments[event.key]); }
    else if (event.key === 'Home' || event.key === 'End') { event.preventDefault(); jumpLogical(event.key === 'Home' ? 0 : HEADER + totalRows * ROW); }
  }
  const vertical = axisWindow(totalRows, ROW, viewport.height, viewport.top, HEADER, 5, viewport.logicalTop);
  const horizontal = axisWindow(totalColumns, COLUMN, viewport.width, viewport.left, INDEX, 2);
  const { start: rowStart, end: rowEnd } = vertical;
  const { start: columnStart, end: columnEnd } = horizontal;
  useEffect(() => {
    if (!viewport.measured) return;
    callback.current?.({ rowStart, rowEnd, columnStart, columnEnd });
  }, [viewport.measured, rowStart, rowEnd, columnStart, columnEnd]);
  const visibleRows = Array.from({ length: Math.max(0, rowEnd - rowStart) }, (_, i) => rowStart + i);
  const visibleColumns = Array.from({ length: Math.max(0, columnEnd - columnStart) }, (_, i) => columnStart + i);
  const tabCell={row:Math.max(rowStart,Math.min(rowEnd-1,focusedCell.row)),column:Math.max(columnStart,Math.min(columnEnd-1,focusedCell.column))};
  useLayoutEffect(()=>{
    if(!pendingFocus.current)return;
    const cell=scroller.current?.querySelector<HTMLElement>(`[data-cell-row="${focusedCell.row}"][data-cell-column="${focusedCell.column}"]`);
    if(cell?.hasAttribute('tabindex')){cell.focus({preventScroll:true});pendingFocus.current=false;}
  },[focusedCell,rowStart,rowEnd,columnStart,columnEnd,suppliedRows]);
  function cellKeyboard(event:KeyboardEvent<HTMLTableCellElement>,row:number,column:number){
    let nextRow=row,nextColumn=column;
    if(event.key==='ArrowDown')nextRow++;
    else if(event.key==='ArrowUp')nextRow--;
    else if(event.key==='ArrowRight')nextColumn++;
    else if(event.key==='ArrowLeft')nextColumn--;
    else if(event.key==='PageDown')nextRow+=Math.max(1,Math.floor((viewport.height-HEADER)/ROW));
    else if(event.key==='PageUp')nextRow-=Math.max(1,Math.floor((viewport.height-HEADER)/ROW));
    else if(event.key==='Home'){nextColumn=0;if(event.ctrlKey)nextRow=0;}
    else if(event.key==='End'){nextColumn=totalColumns-1;if(event.ctrlKey)nextRow=totalRows-1;}
    else return;
    event.preventDefault();
    nextRow=Math.max(0,Math.min(totalRows-1,nextRow));nextColumn=Math.max(0,Math.min(totalColumns-1,nextColumn));
    pendingFocus.current=true;setFocusedCell({row:nextRow,column:nextColumn});
    const top=nextRow*ROW;
    if(top<vertical.logicalScroll||top+ROW>vertical.logicalScroll+viewport.height-HEADER)jumpLogical(top);
    const node=scroller.current;
    if(node){const left=nextColumn*COLUMN;if(left<node.scrollLeft)node.scrollLeft=left;else if(left+COLUMN>node.scrollLeft+viewport.width-INDEX)node.scrollLeft=left+COLUMN-viewport.width+INDEX;measure();}
  }
  const summaryColumns=visibleColumns.map(index=>columns[index-columnOffset]).filter(Boolean);
  const summaries=useHeaderSummary(showSummary&&remote,summaryColumns,view,loadHeaderSummary,summaryRevision);
  const localSummaries=useMemo(()=>showSummary&&!remote?Object.fromEntries(summaryColumns.map(column=>[column,{value:summarizeHeader(rows.map(row=>row[column]),kinds[column])}])):{},[showSummary,remote,rows,JSON.stringify(summaryColumns),kinds]);
  return <div className="virtual-table-container">
    <TableControls compact={compact} summaryEnabled={showSummary} onSummaryChange={setShowSummary} summaryAvailable={!remote||!!loadHeaderSummary} filterRequest={filterRequest} errorMessage={errorMessage} columns={columns} kinds={kinds} value={view} onChange={changeView} columnLabel={columnLabel} remote={remote}/>
    {totalRows > 0 && !compact && <form className="virtual-table-navigation" onSubmit={event => { event.preventDefault(); jumpLogical((Number(jumpText) - 1) * ROW); }}>
      <label><span>{t("행 이동")}</span><input aria-label={tr`${label} 이동할 행 번호`} type="number" min={1} max={totalRows} step={1} required value={jumpText} onChange={event => setJumpText(event.target.value)} /></label>
      <button type="submit" className="text-button">{t("행으로 이동")}</button><span className="small-note">{tx("총 {0}행 · 방향키 / Page Up·Down",[number(totalRows)])}</span>
    </form>}
    <div ref={scroller} className={`table-scroll virtual-table ${showSummary?'with-header-summary':''}`} style={{ height }} onScroll={scroll} onKeyDown={keyboard} tabIndex={0} role="region" aria-label={tr`${label} 스크롤 영역`}>
    <table role="grid" aria-label={label} aria-rowcount={totalRows + 1} aria-colcount={totalColumns + 1} aria-busy={loading} style={{ width: Math.max(INDEX, horizontal.extent), height: Math.max(HEADER, vertical.extent) }}>
      <thead role="rowgroup"><tr role="row" aria-rowindex={1}>
        <th role="columnheader" aria-colindex={1} className="virtual-index" style={{ width: INDEX }}>#</th>
        {visibleColumns.map(index => {
          const column = columns[index - columnOffset];
          const name = columnLabel(column) || tr`열 ${index + 1}`;
          const priority = sorts.findIndex(item => item.column === column);
          const sorted = priority >= 0 ? sorts[priority].direction : null;
          return <th onContextMenu={event=>column&&contextMenu(event,headerActions(column,event.currentTarget.ownerDocument))} key={index} role="columnheader" aria-colindex={index + 2} aria-sort={priority === 0 ? sorted === 'asc' ? 'ascending' : 'descending' : priority > 0 ? 'other' : 'none'} title={name} style={{ left: itemPosition(index, COLUMN, INDEX, horizontal), width: COLUMN }}>
            <div className="table-column-actions"><button type="button" className="table-sort-header" disabled={!column || (priority < 0 && sorts.length >= MAX_SORT_COLUMNS)} title={sorts.length >= MAX_SORT_COLUMNS && priority < 0 ? t("Up to 5 sort columns. Remove a sort to add another.") : tr`Sort by ${name}`} aria-label={tr`Sort by ${name}`} onClick={() => changeView(nextTableSort(view, column))}><span>{name}</span><span aria-hidden="true">{sorted ? `${priority + 1}${sorted === 'asc' ? '↑' : '↓'}` : '↕'}</span></button><button type="button" className={`table-column-filter ${view.table_filters.some(filter => filter.column === column) ? 'active' : ''}`} disabled={!column} aria-label={tr`Filter ${name}`} title={tr`Filter ${name}`} aria-haspopup="dialog" onClick={() => setFilterRequest(previous => ({ column, nonce: (previous?.nonce || 0) + 1 }))}><Search size={14} aria-hidden="true"/></button></div>
            {showSummary&&<div className="header-summary-cell"><HeaderSummaryCell column={name} entry={remote?summaries.get(column):localSummaries[column]} retry={()=>summaries.retry(column)} revision={JSON.stringify([summaryRevision,view.table_filters])} loadMore={(signal,options)=>remote?loadHeaderSummary!(column,view,signal,options):Promise.resolve(summarizeHeader(rows.map(row=>row[column]),kinds[column],options))} selected={view.table_filters.some(filter=>filter.column===column&&filter.source==='header_summary')} remaining={100-view.table_filters.filter(filter=>!(filter.column===column&&filter.source==='header_summary')).length} onSelect={filters=>{changeView(setHeaderSelection(view,column,filters));requestAnimationFrame(()=>scroller.current?.focus({preventScroll:true}));}} onClear={()=>{changeView(setHeaderSelection(view,column,[]));requestAnimationFrame(()=>scroller.current?.focus({preventScroll:true}));}}/></div>}
          </th>;
        })}
      </tr></thead>
      <tbody role="rowgroup">
        {visibleRows.map(index => {
          const row = rows[index - rowOffset];
          return <tr key={index} role="row" aria-rowindex={index + 2} style={{ top: itemPosition(index, ROW, HEADER, vertical), width: Math.max(INDEX, horizontal.extent) }}>
            <th role="rowheader" aria-colindex={1} scope="row" className="virtual-index" style={{ width: INDEX }}>{number(index + 1)}</th>
            {visibleColumns.map(columnIndex => {
              const column = columns[columnIndex - columnOffset];
              const value = row && column !== undefined ? row[column] : undefined;
              const pending = !row || column === undefined || !Object.hasOwn(row, column);
              const displayedText=pending?undefined:cellText?.(column!,value as Cell,row!);
              const highlight=pending?undefined:cellHighlight?.(column!,row!);
              const selectable = (!!onCellClick||!!onRowActivate) && !pending && column !== undefined;
              const chosen = selectable && selectedCells?.column === column && selectedCells.values.some(item => item === (value === null ? null : String(value)));
              return <td onContextMenu={event=>{if(pending)return;const doc=event.currentTarget.ownerDocument;contextMenu(event,cellActions(actionContext(column,doc),value as Cell,kinds[column]));}} key={columnIndex} data-changed={highlight?true:undefined} aria-description={highlight} role="gridcell" aria-colindex={columnIndex + 2} aria-selected={chosen || undefined} data-cell-row={index} data-cell-column={columnIndex} tabIndex={pending ? undefined : tabCell.row===index&&tabCell.column===columnIndex ? 0 : -1} onFocus={()=>setFocusedCell({row:index,column:columnIndex})} className={selectable ? 'selectable-cell' : undefined} onClick={selectable ? event => {onCellClick?.(column!,value as Cell,event);onRowActivate?.(row!);} : undefined} onKeyDown={event => { cellKeyboard(event,index,columnIndex); if (selectable && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); onCellClick?.(column!, value as Cell, event); onRowActivate?.(row!); } }} title={pending ? t("불러오는 중") : displayedText??String(value ?? '')} style={{ left: itemPosition(columnIndex, COLUMN, INDEX, horizontal), width: COLUMN }}>{pending ? '…' : displayedText??number(value)}</td>;
            })}
          </tr>;
        })}
      </tbody>
    </table>
    {totalRows === 0 && <span className="virtual-table-empty">{t("표시할 행이 없습니다.")}</span>}
  </div></div>;
}
