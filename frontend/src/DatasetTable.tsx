import { emptyTableView, type TableView } from './tableView';
import { t } from './i18n';
import { useDatasetVersion } from './DatasetVersions';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, post } from './api';
import { Table } from './components';
import type { Cell, Dataset } from './types';

type Viewport = { rowStart: number; rowEnd: number; columnStart: number; columnEnd: number };
type Page = { rows: Record<string, Cell>[]; offset: number; columns: string[] };

// Only the visible rectangle and overscan travel from the server. Stale reads
// are cancelled and never replace a more recent viewport after scrolling.
export function DatasetTable({ dataset }: { dataset: Dataset }) {
  const [view, setView] = useState<TableView>(emptyTableView);
  const [total, setTotal] = useState(dataset.rows);
  const dataVersion = useDatasetVersion(dataset.id);
  const columns = useMemo(() => dataset.columns.map(column => column.name), [dataset.columns]);
  const [viewport, setViewport] = useState<Viewport>({ rowStart: 0, rowEnd: Math.min(16, dataset.rows), columnStart: 0, columnEnd: Math.min(10, columns.length) });
  const [page, setPage] = useState<Page>({ rows: [], offset: 0, columns: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const changeViewport = useCallback((next: Viewport) => setViewport(previous =>
    Object.keys(next).every(key => next[key as keyof Viewport] === previous[key as keyof Viewport]) ? previous : next), []);
  useEffect(() => {
    const controller = new AbortController();
    const names = columns.slice(viewport.columnStart, viewport.columnEnd);
    if (!names.length) return;
    setLoading(true); setError('');
    const timer = setTimeout(() => {
      void api<{ rows: Record<string, Cell>[]; total_rows: number }>(`/datasets/${dataset.id}/query`, {
        ...post({ ...view, columns: names, offset: viewport.rowStart, limit: Math.max(1, Math.min(1000, viewport.rowEnd - viewport.rowStart)) }), signal: controller.signal,
      }).then(result => {
        if (!controller.signal.aborted) { setTotal(result.total_rows); setPage({ rows: result.rows, offset: viewport.rowStart, columns: names }); }
      }).catch(reason => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : t("데이터 조회에 실패했습니다."));
      }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 100);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [dataset.id, dataVersion, columns, viewport, retry, view]);
  return <div className="dataset-viewport" aria-busy={loading}>
    <Table errorMessage={error} view={view} onViewChange={value => { setView(value); setPage({ rows: [], offset: 0, columns: [] }); setViewport(previous => ({ ...previous, rowStart: 0, rowEnd: 16 })); }} columns={columns} rows={page.rows} rowOffset={page.offset} totalRows={total} loading={loading} onViewportChange={changeViewport} />
    <div className="chart-caption" role="status">{error ? <>{error} <button className="text-button" onClick={() => setRetry(value => value + 1)}>{t("다시 시도")}</button></> : loading ? t("표시 영역을 불러오는 중…") : t("가로·세로 스크롤로 데이터를 탐색합니다. 화면 주변의 행과 열만 조회합니다.")}</div>
  </div>;
}
