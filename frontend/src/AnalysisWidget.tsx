import {ResultBasisView} from './ResultBasis';
import {ScopeReceipt} from './features/analytics/ScopeReceipt';
import { comparisonPresentation } from './features/analytics/columnResults';
import { supportTable } from './features/analytics/inputSupport';
import { EvaluationDetails } from './features/analytics/EvaluationDetails';
import { ResponseSurface } from './features/analytics/ResponseSurface';
import { useLocale, translateMessage, t } from './i18n';
import { useEffect, useMemo, useState } from 'react';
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
  const result = widget.sharedBoardId || widget.columnIndex==null ? run?.result : run?.result.column_results?.[widget.columnIndex]?.result;
  const language=useLocale();
  const option = useMemo(() => result?.plot ? chartOption({ ...widget.config, kind: result.plot.kind }, result.plot) : null, [result, widget.config,language]);
  if (error) return <p role="alert" className="inline-error">{error}</p>;
  if (!result) return <Loading text={t("저장된 분석 결과를 불러옵니다…")} />;
  const selectedTable = result.tables[widget.sharedBoardId ? 0 : widget.tableIndex || 0];
  const table = selectedTable && supportTable(comparisonPresentation(selectedTable,translateMessage),t);
  const summaryTable = result.tables[0] && comparisonPresentation(result.tables[0],translateMessage);
  return <div className={`analysis-widget ${widget.view==='plot'?'analysis-widget-plot':''}`} style={{ padding: 18 }}>
    {result.automatic_selection&&result.automatic_selection.strategy!=='full'&&<ScopeReceipt compact value={result.automatic_selection}/>}
    {widget.view === 'plot' && result.plot?.surface ? <ResponseSurface key={widget.runId} data={result.plot.surface}/> : widget.view === 'plot' && option ? <ChartView compact option={option} /> : widget.view === 'table' && table ? <Table columns={table.columns} rows={table.rows} translateHeaders={selectedTable?.title==='Per-column results'} /> : <>
      <div className="analysis-metrics">{result.metrics.map(m => <div key={m.label}><span>{t(m.label)}</span><strong>{number(m.value)}</strong></div>)}</div>

      {!result.metrics.length && summaryTable && <Table columns={summaryTable.columns} rows={summaryTable.rows} translateHeaders={summaryTable.title==='Per-column results'} />}
    </>}
    <ResultBasisView basis={result.basis||run?.result.basis}/>
    <EvaluationDetails result={result}/>
    {result.notes.length > 0 && <details className="analysis-notes"><summary>{t("분석 참고")}</summary>{result.notes.map(note => <p key={note} className="small-note">{translateMessage(note)}</p>)}</details>}
  </div>;
}
