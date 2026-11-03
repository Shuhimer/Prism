import { ResponseSurface } from './features/analytics/ResponseSurface';
import { useLocale, translateMessage, t, tx } from './i18n';
import { formatDate } from './preferences';
import { useEffect, useMemo, useState } from 'react';
import { ResultBasisView } from './ResultBasis';
import { api, number } from './api';
import { ChartView } from './features/charts/ChartView';
import { chartOption } from './features/charts/localizedChartOptions';
import { Loading, Table } from './components';
import type { AnalysisRun, Widget } from './types';

export function AnalysisWidget({ widget }: { widget: Widget }) {
  const [run, setRun] = useState<AnalysisRun | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController(); setRun(null); setError('');
    api<AnalysisRun>(widget.sharedBoardId ? `/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/analysis` : `/analysis-runs/${widget.runId}`, { signal: controller.signal }).then(setRun).catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [widget.sharedBoardId, widget.id, widget.runId]);
  const result = run?.result;
  const language=useLocale();
  const option = useMemo(() => result?.plot ? chartOption({ ...widget.config, kind: result.plot.kind }, result.plot) : null, [result, widget.config,language]);
  if (error) return <p role="alert" className="inline-error">{error}</p>;
  if (!result) return <Loading text={t("저장된 분석 결과를 불러옵니다…")} />;
  const table = result.tables[widget.sharedBoardId ? 0 : widget.tableIndex || 0];
  return <div style={{ padding: 18 }}>
    <ResultBasisView basis={result.basis}/>
    <p className="small-note">{tx("분석 스냅샷 · {0} · {1}행 사용",[formatDate(run!.created_at),number(result.used_rows)])}</p>
    {widget.view === 'plot' && result.plot?.surface ? <ResponseSurface key={widget.runId} data={result.plot.surface}/> : widget.view === 'plot' && option ? <ChartView option={option} /> : widget.view === 'table' && table ? <Table columns={table.columns} rows={table.rows} /> : <>
      <div className="analysis-metrics">{result.metrics.map(m => <div key={m.label}><span>{m.label}</span><strong>{number(m.value)}</strong></div>)}</div>

      {!result.metrics.length && result.tables[0] && <Table columns={result.tables[0].columns} rows={result.tables[0].rows} />}
    </>}
    {result.notes.map(note => <p key={note} className="small-note">{translateMessage(note)}</p>)}
  </div>;
}
