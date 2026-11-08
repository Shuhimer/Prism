import {DensityReceipt,DensityPreflight} from './features/analytics/DensityReceipt';
import {BootstrapReceipt,BootstrapPreflight,bootstrapMetricText,bootstrapTablePresentation,bootstrapCellText} from './features/analytics/bootstrapPresentation';
import {AgglomerativeReceipt} from './features/analytics/AgglomerativeReceipt';
import {agglomerativeTablePresentation} from './features/analytics/agglomerativePresentation';
import {seasonalTablePresentation} from './features/analytics/seasonalPresentation';
import {DecompositionReceipt} from './features/analytics/SeriesReceipt';
import {WelchReceipt} from './features/analytics/WelchReceipt';
import {welchTablePresentation,welchMetricText,welchCellText} from './features/analytics/welchPresentation';
import {KsReceipt} from './features/analytics/KsReceipt';
import {ksCellText,ksMetricText,ksTablePresentation} from './features/analytics/ksPresentation';
import {MixtureReceipt} from './features/analytics/MixtureReceipt';
import {FisherInference} from './features/analytics/FisherInference';
import {fisherLimitedMetric,fisherMetricText} from './features/analytics/fisherPresentation';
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
  const option = useMemo(() => result?.plot ? chartOption({ ...widget.config, kind: result.plot.kind }, result.plot,false,true) : null, [result, widget.config,language]);
  if (error) return <p role="alert" className="inline-error">{error}</p>;
  if (!result) return <Loading text={t("저장된 분석 결과를 불러옵니다…")} />;
  const selectedTable = result.tables[widget.sharedBoardId ? 0 : widget.tableIndex || 0];
  const table = selectedTable && supportTable(result.method==='bootstrap_mean_ci'?bootstrapTablePresentation(comparisonPresentation(selectedTable,translateMessage)):['hdbscan','agglomerative_clustering'].includes(result.method)?agglomerativeTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):result.method==='seasonal_decompose'?seasonalTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):result.method==='welch_anova'?welchTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):result.method==='ks_2samp'?ksTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):comparisonPresentation(selectedTable,translateMessage),t);
  const summaryTable = result.tables[0] && comparisonPresentation(result.tables[0],translateMessage);
  const compactContext=['hdbscan','bootstrap_mean_ci','gaussian_mixture','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering'].includes(result.method);
  const context=<><ResultBasisView basis={result.basis||run?.result.basis}/><EvaluationDetails result={result}/>{result.notes.map(note=><p key={note} className="small-note">{translateMessage(note)}</p>)}</>;
  return <div className={`analysis-widget ${compactContext?'analysis-widget-compact-context':''} ${widget.view==='plot'?'analysis-widget-plot':''} ${widget.view==='plot'&&result.plot?.coordinate_space?.startsWith('standardized')?'analysis-widget-standardized-plot':''}`} style={{ padding: compactContext?10:18 }}>
    {!compactContext&&result.automatic_selection&&result.automatic_selection.strategy!=='full'&&<ScopeReceipt compact value={result.automatic_selection}/>}
    {widget.view!=='plot'&&widget.view!=='table'&&<div className="analysis-metrics">{result.metrics.map(m=><div key={m.label}><span>{t(m.label)}</span><strong title={result.method==='bootstrap_mean_ci'?String(m.value??''):undefined} className={(bootstrapMetricText(result,m)!=null||fisherLimitedMetric(result,m)||ksMetricText(result,m,t)!=null||welchMetricText(result,m,t)!=null)?'inference-metric-status':undefined}>{bootstrapMetricText(result,m)??welchMetricText(result,m,t)??ksMetricText(result,m,t)??fisherMetricText(result,m,number,t)??number(m.value)}</strong></div>)}</div>}
    <MixtureReceipt result={result} compact context={context}/><KsReceipt result={result} compact context={context}/><WelchReceipt result={result} context={context}/><DecompositionReceipt result={result} context={context}/><AgglomerativeReceipt result={result} context={context}/><DensityReceipt result={result} context={context}/><BootstrapReceipt result={result} context={context}/>
    <FisherInference result={result} compact estimate={widget.view==='plot'||widget.view==='table'}/>
    {widget.view === 'plot' && result.plot?.surface ? <ResponseSurface key={widget.runId} data={result.plot.surface}/> : widget.view === 'plot' && option ? <ChartView compact option={option} /> : widget.view === 'table' && table ? <Table columns={table.columns} rows={table.rows} cellText={result.method==='bootstrap_mean_ci'?bootstrapCellText:result.method==='welch_anova'?(column,value,row)=>welchCellText(column,value,row,t):result.method==='ks_2samp'?(column,value,row)=>ksCellText(column,value,row,t):undefined} translateHeaders={['hdbscan','bootstrap_mean_ci','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering'].includes(result.method)||selectedTable?.title==='Per-column results'} /> : <>


      {!result.metrics.length && summaryTable && <Table columns={summaryTable.columns} rows={summaryTable.rows} translateHeaders={summaryTable.title==='Per-column results'} />}
    </>}
    {!compactContext&&<><ResultBasisView basis={result.basis||run?.result.basis}/><EvaluationDetails result={result}/>{result.notes.length>0&&<details className="analysis-notes"><summary>{t("분석 참고")}</summary>{result.notes.map(note=><p key={note} className="small-note">{translateMessage(note)}</p>)}</details>}</>}
  </div>;
}
