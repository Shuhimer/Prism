import {descriptiveTable} from './descriptiveTable';
import {ResultInterpretation} from './ResultInterpretation';
import {supportTable} from './inputSupport';
import {analysisMetricLabel} from './analysisPresentation';
import {diagnosticMetricText,diagnosticTable,diagnosticCellText} from './diagnosticPresentation';
import {inferenceMetricText,inferenceTable,inferenceCellText} from './InferenceEvidence';
import {useEffect,useMemo,useState} from 'react';
import {X} from 'lucide-react';
import {t,tx,useLocale} from '../../i18n';
import {api,number} from '../../api';
import {SelectField,Table} from '../../components';
import {useDialogFocus} from '../../useDialogFocus';
import type {AnalysisRun,DiagnosticKey,Widget} from '../../types';
import {ResultTablePicker} from './ResultTablePicker';
import {DiagnosticPicker} from './DiagnosticPicker';
import {DiagnosticReceipt} from './DiagnosticReceipt';
import {selectDiagnostic} from './diagnosticSelection';
import {AnalysisPlot} from './AnalysisPlot';
import {chartOption} from '../charts/localizedChartOptions';
export function AnalysisDialog({widget,save,close}:{widget:Widget;save:(value:Widget)=>void;close:()=>void}){
 const dialog=useDialogFocus(close),[run,setRun]=useState<AnalysisRun|null>(null),[error,setError]=useState(''),[draft,setDraft]=useState(widget);
 useEffect(()=>{const controller=new AbortController();api<AnalysisRun>(`/analysis-runs/${widget.runId}`,{signal:controller.signal}).then(setRun).catch(e=>{if(!controller.signal.aborted)setError(e.message);});return()=>controller.abort();},[widget.runId]);
 const language=useLocale();
 const base=widget.columnIndex==null?run?.result:run?.result.column_results?.[widget.columnIndex]?.result;
 const chosen=useMemo(()=>selectDiagnostic(base,draft.diagnosticKey),[base,draft.diagnosticKey]);
 const result=chosen.result,option=useMemo(()=>result?.plot?chartOption({...draft.config,kind:result.plot.kind},result.plot,false):null,[result,draft.config,language]);
 const view=draft.view||'summary',originalTable=result?.tables[draft.tableIndex||0],table=originalTable?(result?.method==='vif'?supportTable(originalTable,t):result?.method==='descriptive'?descriptiveTable(originalTable,t):result?.diagnostic_key?diagnosticTable(originalTable):result?.mean_inference||result?.hotelling?inferenceTable(originalTable):originalTable):undefined,valid=!!result&&!chosen.error&&(view==='summary'?result.metrics.length>0||result.tables.length>0:view==='plot'?!!result.plot:!!table);
 return <div className="canvas-dialog-backdrop" onMouseDown={event=>{if(event.target===event.currentTarget)close();}}><div ref={dialog} tabIndex={-1} className="canvas-dialog chart-dialog" role="dialog" aria-modal="true" aria-label={t('Edit saved analysis view')}><div className="canvas-dialog-heading"><h2>{t('Edit saved analysis view')}</h2><button className="icon-button" onClick={close} aria-label={t('닫기')}><X size={18}/></button></div><div className="chart-dialog-content" style={{padding:16}}><label className="field"><span>{t('차트 제목')}</span><input aria-label={t('차트 제목')} value={draft.config.title} onChange={e=>setDraft({...draft,config:{...draft.config,title:e.target.value}})}/></label>{base&&<DiagnosticPicker result={base} value={draft.diagnosticKey||''} change={key=>setDraft({...draft,diagnosticKey:key?key as DiagnosticKey:undefined,tableIndex:0})}/>}<SelectField label={t('Saved analysis artifact')} value={view} options={[{value:'summary',label:t('지표 · 요약')},{value:'plot',label:t('결과 그림')},{value:'table',label:t('선택한 결과 테이블')}]} onChange={value=>setDraft({...draft,view:value as Widget['view']})}/>{view==='table'&&result&&<ResultTablePicker tables={result.tables} value={String(draft.tableIndex||0)} onChange={index=>setDraft({...draft,tableIndex:Number(index)})}/>} {(error||chosen.error)&&<p className="error-banner" role="alert">{error||t(chosen.error||'')}</p>}{result&&<>{view==='summary'&&<ResultInterpretation result={result}/>}<DiagnosticReceipt result={result}/>{view==='plot'&&result.plot?<AnalysisPlot plot={result.plot} option={option} resultKey={JSON.stringify([widget.runId,widget.columnIndex,draft.diagnosticKey])}/>:view==='table'&&table?<Table translateHeaders columns={table.columns} rows={table.rows} cellText={result.diagnostic_key?(column,value,row)=>diagnosticCellText(column,value,row,t):(result.mean_inference||result.hotelling)?inferenceCellText:undefined}/>:view==='summary'?<div className="analysis-metrics">{result.metrics.map(metric=><div key={metric.label}><span>{analysisMetricLabel(result.method,metric.label,t,tx)}</span><strong className="inference-metric-status" title={String(metric.value??'')}>{diagnosticMetricText(result,metric,t)??inferenceMetricText(result,metric)??number(metric.value)}</strong></div>)}</div>:<p role="status">{t('The selected artifact is unavailable. Choose another recorded view.')}</p>}</>}</div><div className="chart-dialog-footer"><button className="button primary" disabled={!valid} onClick={()=>save(draft)}>{t('Save selected analysis view')}</button></div></div></div>;
}
