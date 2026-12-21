import {descriptiveTable} from './features/analytics/descriptiveTable';
import {ResultInterpretation} from './features/analytics/ResultInterpretation';
import {DistributionDiagnosticReceipt} from './features/analytics/DistributionDiagnosticReceipt';
import {SurvivalReceipt} from './features/analytics/SurvivalReceipt';
import {widgetMetrics,defaultPredictiveContext,analysisColumnMessage,analysisMetricLabel,pValueCellText,pValueMetricText} from './features/analytics/analysisPresentation';
import {diagnosticMetricText,diagnosticTable,diagnosticCellText} from './features/analytics/diagnosticPresentation';
import {InferenceEvidence,inferenceMetricText,inferenceTable,inferenceCellText} from './features/analytics/InferenceEvidence';
import {analysisProjectionIdentity,selectDiagnostic} from './features/analytics/diagnosticSelection';
import {DiagnosticReceipt} from './features/analytics/DiagnosticReceipt';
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
import { useLocale, translateMessage, t, tx } from './i18n';
import { memo, useEffect, useMemo, useState } from 'react';
import { api, number } from './api';
import type {SharedRead} from './lib/async/sharedRead';
import { AnalysisPlot } from './features/analytics/AnalysisPlot';
import { chartOption } from './features/charts/localizedChartOptions';
import {correlationCellText,correlationPlot} from './features/analytics/correlationPresentation';
import {chartRenderKey} from './features/charts/builderContract';
import { Loading, Table } from './components';
import type { AnalysisRun, Cell, Widget } from './types';

export const AnalysisWidget=memo(function AnalysisWidget({ widget, reads }: { widget: Widget;reads?:SharedRead<AnalysisRun> }) {
  const [run, setRun] = useState<AnalysisRun | null>(null);
  const [error, setError] = useState('');
  const projectionIdentity=analysisProjectionIdentity(widget);
  useEffect(() => {
    const controller = new AbortController(); setRun(null); setError('');
    const load=(signal:AbortSignal)=>api<AnalysisRun>(widget.sharedBoardId ? `/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/analysis` : `/analysis-runs/${widget.runId}`, { signal });
    const request=reads?reads.read(widget.sharedBoardId?projectionIdentity:`run:${widget.runId}`,load,controller.signal):load(controller.signal);
    request.then(value=>{if(!controller.signal.aborted)setRun(value);}).catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [widget.sharedBoardId,widget.id,widget.runId,projectionIdentity,reads]);
  const baseResult = widget.sharedBoardId || widget.columnIndex==null ? run?.result : run?.result.column_results?.[widget.columnIndex]?.result;
  const chosen=useMemo(()=>selectDiagnostic(baseResult,widget.diagnosticKey),[baseResult,widget.diagnosticKey]);
  const result=chosen.result;
  const language=useLocale();
  const renderKey=useMemo(()=>chartRenderKey(widget.config),[widget.config]);
  const option = useMemo(() => result?.plot ? chartOption({ ...widget.config, kind: result.plot.kind }, correlationPlot(result)||result.plot,false,true) : null, [result,renderKey,language]);
  if (error||chosen.error) return <p role="alert" className="inline-error">{error||t(chosen.error||'')}</p>;
  if (!result) return <Loading text={t("저장된 분석 결과를 불러옵니다…")} />;
  const selectedTable = result.tables[widget.sharedBoardId ? 0 : widget.tableIndex || 0];
  const table = selectedTable && supportTable(result.method==='descriptive'?descriptiveTable(selectedTable,t):result?.diagnostic_key?diagnosticTable(selectedTable):(result?.mean_inference||result?.hotelling)?inferenceTable(selectedTable):result.method==='bootstrap_mean_ci'?bootstrapTablePresentation(comparisonPresentation(selectedTable,translateMessage)):['hdbscan','agglomerative_clustering'].includes(result.method)?agglomerativeTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):result.method==='seasonal_decompose'?seasonalTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):result.method==='welch_anova'?welchTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):result.method==='ks_2samp'?ksTablePresentation(comparisonPresentation(selectedTable,translateMessage),t):comparisonPresentation(selectedTable,translateMessage),t);
  const summaryTable = result.method==='vif' ? table : result.tables[0] && (result.method==='descriptive' ? descriptiveTable(result.tables[0],t) : comparisonPresentation(result.tables[0],translateMessage));
  const pCellText=(column:string,value:Cell,row:Record<string,Cell>)=>pValueCellText(result.method,column,value,row,t);
  const tableCellText=(column:string,value:Cell,row:Record<string,Cell>)=>{
    const specialized=result.diagnostic_key?diagnosticCellText(column,value,row,t)
      :result.mean_inference||result.hotelling?inferenceCellText(column,value,row)
      :result.method==='bootstrap_mean_ci'?bootstrapCellText(column,value,row)
      :result.method==='welch_anova'?welchCellText(column,value,row,t)
      :result.method==='ks_2samp'?ksCellText(column,value,row,t)
      :selectedTable?correlationCellText(result,selectedTable,column,value,row,number):undefined;
    return specialized??pCellText(column,value,row);
  };
  const predictiveDefault=defaultPredictiveContext(result);
  const strip=!!result.plot?.projection?.y_display_only;
  const compactContext=!!result.distribution_diagnostic||!!result.survival||strip||!!predictiveDefault||!!result.mean_inference||!!result.hotelling||!!result.diagnostic_key||['hdbscan','bootstrap_mean_ci','gaussian_mixture','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering'].includes(result.method);
  const context=<><ResultBasisView basis={result.basis||run?.result.basis}/><EvaluationDetails result={result}/>{result.notes.map(note=><p key={note} className="small-note">{translateMessage(note)}</p>)}</>;
  return <div className={`analysis-widget ${compactContext?'analysis-widget-compact-context':''} ${widget.view==='plot'?'analysis-widget-plot':''} ${widget.view==='plot'&&(result.plot?.coordinate_space?.startsWith('standardized')||!!result.diagnostic_key||strip)?'analysis-widget-standardized-plot':''}`} style={{ padding: compactContext?10:18 }}>
    {widget.view!=='plot'&&widget.view!=='table'&&<ResultInterpretation result={result} compact/>}
    {!compactContext&&result.automatic_selection&&result.automatic_selection.strategy!=='full'&&<ScopeReceipt compact value={result.automatic_selection}/>}
    {widget.view!=='plot'&&widget.view!=='table'&&<div className="analysis-metrics">{widgetMetrics(result).map(m=><div key={m.label}><span>{analysisMetricLabel(result.method,m.label,t,tx)}</span><strong title={(result.method==='bootstrap_mean_ci'||result.mean_inference||result.hotelling||result.diagnostic_key||pValueMetricText(m,t)!=null)?String(m.value??''):undefined} className={(!!result.diagnostic_key||inferenceMetricText(result,m)!=null||bootstrapMetricText(result,m)!=null||fisherLimitedMetric(result,m)||ksMetricText(result,m,t)!=null||welchMetricText(result,m,t)!=null||pValueMetricText(m,t)!=null)?'inference-metric-status':undefined}>{diagnosticMetricText(result,m,t)??inferenceMetricText(result,m)??bootstrapMetricText(result,m)??welchMetricText(result,m,t)??ksMetricText(result,m,t)??fisherMetricText(result,m,number,t)??pValueMetricText(m,t)??number(m.value)}</strong></div>)}</div>}
    {predictiveDefault&&<div className="analysis-compact-receipt" data-predictive-default-context role="note"><div className="compact-receipt-line"><span>{t(predictiveDefault.label)}{predictiveDefault.rows!=null?` · N=${predictiveDefault.rows}`:''}</span><details className="compact-receipt-details"><summary>{t('Analysis context')}</summary><ScopeReceipt value={result.automatic_selection}/>{context}</details></div></div>}
    {strip&&<div className="analysis-compact-receipt" data-model-strip role="note"><div className="compact-receipt-line"><span>{t('Display strip (not a measured variable)')}</span><details className="compact-receipt-details"><summary>{t('Analysis context')}</summary>{context}</details></div></div>}
    <DiagnosticReceipt result={result} context={context}/><SurvivalReceipt result={result} context={context}/><DistributionDiagnosticReceipt result={result} context={context}/><InferenceEvidence result={result} context={context}/><MixtureReceipt result={result} compact context={context}/><KsReceipt result={result} compact context={context}/><WelchReceipt result={result} context={context}/><DecompositionReceipt result={result} context={context}/><AgglomerativeReceipt result={result} context={context}/><DensityReceipt result={result} context={context}/><BootstrapReceipt result={result} context={context}/>
    <FisherInference result={result} compact estimate={widget.view==='plot'||widget.view==='table'}/>
    {widget.view === 'plot' && result.plot ? <AnalysisPlot compact plot={correlationPlot(result)||result.plot} option={option} resultKey={JSON.stringify([widget.runId,widget.columnIndex,widget.diagnosticKey])}/> : widget.view === 'table' && table ? <Table columns={table.columns} rows={table.rows} cellText={tableCellText} translateHeaders={selectedTable?.title==='Stepwise selection path'||!!result.mean_inference||!!result.hotelling||!!result?.diagnostic_key||['hdbscan','bootstrap_mean_ci','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering','binomial_test','sign_test','chi_square_gof','poisson_regression'].includes(result.method)||selectedTable?.title==='Per-column results' ? analysisColumnMessage : false} /> : <>


      {!result.metrics.length && summaryTable && <Table columns={summaryTable.columns} rows={summaryTable.rows} cellText={pCellText} translateHeaders={result.method!=='vif'&&result.tables[0]?.title==='Per-column results' ? analysisColumnMessage : false} />}
    </>}
    {!compactContext&&<><ResultBasisView basis={result.basis||run?.result.basis}/><EvaluationDetails result={result}/>{result.notes.length>0&&<details className="analysis-notes"><summary>{t("분석 참고")}</summary>{result.notes.map(note=><p key={note} className="small-note">{translateMessage(note)}</p>)}</details>}</>}
  </div>;
});
