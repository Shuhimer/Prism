import { containsViewport, type RetainedWindow } from './retainedWindow';
import type {HeaderSummary,HeaderSummaryOptions} from './headerSummary';
import type {RelatedFilter} from '../relationships/model';
import { WidgetHeading } from '../dashboards/WidgetHeading';
import { deferredRequest } from '../../lib/async/deferredRequest';
import { emptyTableView, type TableView } from './tableView';
import type { ResultBasis } from '../../types';
import { t, tr } from '../../i18n';
import { DatasetVersions, useDatasetVersion } from '../../DatasetVersions';
import { useCallback, useContext, useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from 'react';
import { useDialogFocus } from '../../useDialogFocus';
import { ListOrdered, Pencil, Trash2, X } from 'lucide-react';
import { api, post } from '../../api';
import { FeatureSelector } from '../../FeatureSelector';
import { VirtualTable, type TableViewport } from './VirtualTable';
import { cellSelection } from './tableSelection';
import { SelectField } from '../../components';
import type { Cell, ChartSelection, CrossFilter, Dataset, DatasetInfo, Widget } from '../../types';

type QueryResult = { column_types?: Record<string,string>; basis?:ResultBasis; rows: Record<string, Cell>[]; total_rows: number; columns: string[] };

export function TableWidget({ relationVersionKey,widget, filters, relatedFilters, relationshipRevision, selected, linking, editable, onSelect, onEdit, onRemove }: {
  relationVersionKey?:string;widget: Widget; filters: CrossFilter[]; relatedFilters:RelatedFilter[];relationshipRevision?:number; selected: ChartSelection | null; linking: boolean; editable: boolean;
  onSelect: (selection: ChartSelection | null) => void; onEdit: () => void; onRemove: () => void;
}) {
  const [navigationOpen, setNavigationOpen] = useState(false);
  const [view, setView] = useState<TableView>(emptyTableView);
  const dataVersion = useDatasetVersion(widget.datasetId);
  const versions=useContext(DatasetVersions);
  const relatedVersion=relatedFilters.length?(relationVersionKey??JSON.stringify(versions)):"";
  const columns = useMemo(() => widget.tableColumns || [], [widget.tableColumns]);
  const [viewport, setViewport] = useState<TableViewport>({ rowStart: 0, rowEnd: 0, columnStart: 0, columnEnd: 0 });
  const [page, setPage] = useState<{ rows: Record<string, Cell>[]; offset: number; total: number;columnTypes?:Record<string,string>;basis?:ResultBasis } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const retained = useRef<RetainedWindow | null>(null);
  const filterKey = JSON.stringify(filters);
  const relatedKey=JSON.stringify([relatedFilters,relationshipRevision]);
  useEffect(()=>{retained.current = null; setPage(null);setViewport(previous=>({...previous,rowStart:0,rowEnd:20}));},[widget.sharedBoardId,widget.id,widget.datasetId,filterKey,relatedKey,relatedVersion,dataVersion]);
  const changeViewport = useCallback((next: TableViewport) => setViewport(previous => Object.keys(next).every(key => next[key as keyof TableViewport] === previous[key as keyof TableViewport]) ? previous : next), []);
  const key = useMemo(() => JSON.stringify([widget.sharedBoardId, widget.id, widget.datasetId, columns, filterKey, relatedKey, relatedVersion, dataVersion, view, retry]), [widget.sharedBoardId, widget.id, widget.datasetId, columns, filterKey, relatedKey, relatedVersion, dataVersion, view, retry]);
  useEffect(() => {
    if (viewport.columnEnd <= viewport.columnStart) return;
    const cached = retained.current;
    if (containsViewport<never>(cached, key, viewport)) { setError(''); setLoading(false); return; }
    const rowStart = Math.max(0, viewport.rowStart - 20);
    const rowEnd = Math.max(viewport.rowEnd, rowStart + 1) + 20;
    const columnStart = widget.sharedBoardId ? 0 : Math.max(0, viewport.columnStart - 2);
    const columnEnd = widget.sharedBoardId ? columns.length : Math.min(columns.length, viewport.columnEnd + 2);
    const names = columns.slice(columnStart, columnEnd);
    if (!names.length) { setLoading(false); return; }
    setLoading(true); setError('');
    const endpoint = widget.sharedBoardId ? `/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/table` : `/datasets/${widget.datasetId}/query`;
    const body = { ...view, filters: JSON.parse(filterKey), related_filters:relatedFilters, relationship_revision:relationshipRevision, offset: rowStart, limit: Math.max(1, Math.min(1000, rowEnd - rowStart)) };
    return deferredRequest(
      signal => api<QueryResult>(endpoint, { ...post(widget.sharedBoardId ? body : { ...body, columns: names }), signal }),
      {
        success: result => { retained.current = { key, rowStart, rowEnd: rowStart + result.rows.length, columnStart, columnEnd }; setPage({ rows: result.rows, offset: rowStart, total: result.total_rows, basis: result.basis, columnTypes:result.column_types }); },
        failure: reason => setError(reason instanceof Error ? reason.message : t("표를 조회하지 못했습니다.")),
        settled: () => setLoading(false),
      }, cached?.key === key ? 120 : 0,
    );
  }, [widget.sharedBoardId, widget.id, widget.datasetId, columns, viewport, filterKey, relatedKey, relatedVersion, retry, dataVersion, view]);
  const loadHeaderSummary=useCallback((column:string,current:TableView,signal:AbortSignal,options?:HeaderSummaryOptions)=>api<HeaderSummary>(widget.sharedBoardId?`/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/distribution`:`/datasets/${widget.datasetId}/distribution`,{...post({column,top_n:options?50:10,category_offset:options?.offset,category_search:options?.search,table_filters:current.table_filters,filters:JSON.parse(filterKey),related_filters:relatedFilters,relationship_revision:relationshipRevision}),signal}),[widget.sharedBoardId,widget.id,widget.datasetId,filterKey,relatedKey,relatedVersion,dataVersion]);
  const condition = selected?.conditions[0];
  const chosen = condition?.operator === 'in' ? { column: condition.column, values: condition.values || [] } : undefined;
  function selectCell(column: string, value: Cell, event: MouseEvent<HTMLTableCellElement> | KeyboardEvent<HTMLTableCellElement>) {
    if (!linking) return;
    onSelect(cellSelection(column, value, selected, event.ctrlKey || event.metaKey));
  }
  return <section className="panel dashboard-widget dashboard-table-widget" data-widget-id={widget.id} aria-label={widget.config.title}>
    <WidgetHeading widget={widget}><button className="icon-button" aria-label={t("행 이동")} title={t("행 이동")} aria-expanded={navigationOpen} onClick={()=>setNavigationOpen(value=>!value)}><ListOrdered size={14}/></button>{selected && <button className="icon-button" onClick={() => onSelect(null)} aria-label={t("표 선택 해제")}><X size={14} /></button>}{editable && <><button className="icon-button" onClick={onEdit} aria-label={t("표 편집")}><Pencil size={14} /></button><button className="icon-button danger" onClick={onRemove} aria-label={t("표 삭제")}><Trash2 size={14} /></button></>}</WidgetHeading>
    <VirtualTable loadHeaderSummary={loadHeaderSummary} summaryRevision={JSON.stringify([widget.sharedBoardId,widget.id,widget.datasetId,filterKey,relatedKey,relatedVersion,dataVersion])} columnTypes={page?.columnTypes} compact={!navigationOpen} errorMessage={error} view={view} onViewChange={value => { retained.current = null; setView(value); setPage(previous => previous ? { ...previous, rows: [], offset: 0 } : null); setViewport(previous => ({ ...previous, rowStart: 0, rowEnd: 20 })); }} columns={columns} rows={page?.rows || []} totalRows={page?.total ?? 1000} rowOffset={page?.offset || 0} onViewportChange={changeViewport} label={tr`${widget.config.title} 데이터 표`} loading={loading} onCellClick={linking ? selectCell : undefined} selectedCells={chosen} />
    {error && <div className="widget-status" role="alert">{error}<button className="text-button" onClick={() => setRetry(n=>n+1)}>{t("다시 시도")}</button></div>}
    {(selected || filters.length>0 || relatedFilters.length>0) && <div className="widget-status" role="status">{t("연동 필터 적용")}</div>}
  </section>;
}

export function TableDialog({ datasets, widget, save, close }: { datasets: DatasetInfo[]; widget?: Widget; save: (datasetId: string, title: string, columns: string[]) => void; close: () => void }) {
  const dialog = useDialogFocus(close);
  const [datasetId, setDatasetId] = useState(widget?.datasetId || datasets[0]?.id || '');
  const [title, setTitle] = useState(widget?.config.title || t("데이터 테이블"));
  const [columns, setColumns] = useState<string[]>(widget?.tableColumns || []);
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { if (!datasetId) return; const controller = new AbortController(); setDataset(null); setError(''); api<Dataset>(`/datasets/${datasetId}`, { signal: controller.signal }).then(value => { setDataset(value); setColumns(previous => previous.length ? previous.filter(name => value.columns.some(col => col.name === name)) : value.columns.slice(0, 5).map(col => col.name)); }).catch(reason => { if (!controller.signal.aborted) setError(reason.message); }); return () => controller.abort(); }, [datasetId]);
  return <div className="canvas-dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) close(); }}><div ref={dialog} tabIndex={-1} className="canvas-dialog table-dialog" role="dialog" aria-modal="true" aria-label={t("테이블 위젯 편집")}><div className="canvas-dialog-heading"><h2>{widget ? t("테이블 위젯 편집") : t("테이블 위젯 추가")}</h2><button className="icon-button" onClick={close} aria-label={t("닫기")}><X size={18} /></button></div><SelectField label={t("데이터셋")} value={datasetId} onChange={value => { setDatasetId(value); setColumns([]); }} options={datasets.map(item => ({ value: item.id, label: item.name }))} /><label className="field"><span>{t("표 제목")}</span><input value={title} maxLength={120} onChange={event => setTitle(event.target.value)} /></label>{dataset && <FeatureSelector label={t("표시할 열")} options={dataset.columns.map(column => column.name)} value={columns} onChange={setColumns} limit={12} />}{error && <p role="alert" className="modeler-error">{error}</p>}<p className="small-note">{t("공유 대상은 이 표의 선택한 컬럼을 모든 행에서 조회할 수 있습니다. 필요한 열만 선택하세요.")}</p><div className="button-row"><button className="button" onClick={close}>{t("취소")}</button><button className="button primary" disabled={!dataset || !columns.length || !title.trim()} onClick={() => save(datasetId, title.trim(), columns)}>{t("저장")}</button></div></div></div>;
}
