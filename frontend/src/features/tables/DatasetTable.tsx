import { findRetainedWindow, rememberWindow, type RetainedWindow } from './retainedWindow';
import type {HeaderSummary,HeaderSummaryOptions} from './headerSummary';
import { deferredRequest } from '../../lib/async/deferredRequest';
import type { TableViewport } from './VirtualTable';
import { emptyTableView, type TableView } from './tableView';
import { t } from '../../i18n';
import { useDatasetVersion } from '../../DatasetVersions';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, post } from '../../api';
import { Table } from '../../components';
import type { Cell, Dataset } from '../../types';

type Viewport = TableViewport;
type Page = { rows: Record<string, Cell>[]; offset: number; columns: string[]; totalRows: number };

// Only the visible rectangle and overscan travel from the server. Stale reads
// are cancelled and never replace a more recent viewport after scrolling.
export function DatasetTable({ dataset }: { dataset: Dataset }) {
  const [view, setView] = useState<TableView>(emptyTableView);
  const [total, setTotal] = useState(dataset.rows);
  const dataVersion = useDatasetVersion(dataset.id);
  const columns = useMemo(() => dataset.columns.map(column => column.name), [dataset.columns]);
  const columnTypes = useMemo(() => Object.fromEntries(dataset.columns.map(column=>[column.name,column.dtype])), [dataset.columns]);
  const [viewport, setViewport] = useState<Viewport>({ rowStart: 0, rowEnd: 0, columnStart: 0, columnEnd: 0 });
  const [page, setPage] = useState<Page>({ rows: [], offset: 0, columns: [], totalRows: dataset.rows });
  const [pageKey, setPageKey] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const retained = useRef<RetainedWindow<Page>[]>([]);
  const changeViewport = useCallback((next: Viewport) => setViewport(previous =>
    Object.keys(next).every(key => next[key as keyof Viewport] === previous[key as keyof Viewport]) ? previous : next), []);
  const key = useMemo(() => JSON.stringify([dataset.id, dataVersion, columns, view, retry]), [dataset.id, dataVersion, columns, view, retry]);
  useEffect(() => {
    if (viewport.columnEnd <= viewport.columnStart) return;
    const cached = findRetainedWindow(retained.current, key, viewport);
    if (cached) { setPage(cached.value); setPageKey(key); setTotal(cached.value.totalRows); setError(''); setLoading(false); return; }
    const rowStart = Math.max(0, viewport.rowStart - 20);
    const rowEnd = Math.max(viewport.rowEnd, rowStart + 1) + 20;
    const columnStart = Math.max(0, viewport.columnStart - 2);
    const columnEnd = Math.min(columns.length, viewport.columnEnd + 2);
    const names = columns.slice(columnStart, columnEnd);
    if (!names.length) { setLoading(false); return; }
    setLoading(true); setError('');
    return deferredRequest(
      signal => api<{ rows: Record<string, Cell>[]; total_rows: number }>(`/datasets/${dataset.id}/query`, {
        ...post({ ...view, columns: names, offset: rowStart, limit: Math.max(1, Math.min(1000, rowEnd - rowStart)) }), signal,
      }),
      {
        success: result => { const loaded = { rows: result.rows, offset: rowStart, columns: names, totalRows: result.total_rows }; retained.current = rememberWindow(retained.current, { key, rowStart, rowEnd: rowStart + result.rows.length, columnStart, columnEnd, value: loaded }); setTotal(result.total_rows); setPage(loaded); setPageKey(key); },
        failure: reason => setError(reason instanceof Error ? reason.message : t("데이터 조회에 실패했습니다.")),
        settled: () => setLoading(false),
      }, retained.current.some(entry => entry.key === key) ? 100 : 0,
    );
  }, [dataset.id, dataVersion, columns, viewport, retry, view]);
  const loadHeaderSummary=useCallback((column:string,current:TableView,signal:AbortSignal,options?:HeaderSummaryOptions)=>api<HeaderSummary>(`/datasets/${dataset.id}/distribution`,{...post({column,top_n:options?50:10,category_offset:options?.offset,category_search:options?.search,mode:'auto',row_limit:10000,table_filters:current.table_filters}),signal}),[dataset.id,dataVersion]);
  return <div className="dataset-viewport" aria-busy={loading}>
    <Table loadHeaderSummary={loadHeaderSummary} summaryRevision={`${dataset.id}:${dataVersion}`} columnTypes={columnTypes} errorMessage={error} view={view} onViewChange={value => { retained.current = []; setView(value); setPage({ rows: [], offset: 0, columns: [], totalRows: dataset.rows }); setPageKey(''); setViewport(previous => ({ ...previous, rowStart: 0, rowEnd: 16 })); }} columns={columns} rows={pageKey===key?page.rows:[]} rowOffset={pageKey===key?page.offset:0} totalRows={pageKey===key?total:dataset.rows} loading={loading} onViewportChange={changeViewport} />
    {(error||loading)&&<div className="chart-caption" role="status">{error ? <>{error} <button className="text-button" onClick={() => setRetry(value => value + 1)}>{t("다시 시도")}</button></> : t("표시 영역을 불러오는 중…")}</div>}
  </div>;
}
