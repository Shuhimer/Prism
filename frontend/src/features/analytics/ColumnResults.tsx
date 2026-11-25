import {analysisNote} from './AnalysisNotes';
import {GroupMeans} from './GroupMeans';
import {comparesGroupMeans} from './groupMeans';
import {ResultInterpretation} from './ResultInterpretation';
import {InferenceEvidence,inferenceTable,inferenceCellText} from './InferenceEvidence';
import {BootstrapReceipt,bootstrapTablePresentation,bootstrapCellText} from './bootstrapPresentation';
import {WelchReceipt} from './WelchReceipt';
import {welchTablePresentation,welchCellText} from './welchPresentation';
import {KsReceipt} from './KsReceipt';
import {ksCellText,ksTablePresentation} from './ksPresentation';
import {useMemo,useState} from 'react';
import {ArrowDownToLine} from 'lucide-react';
import {AnalysisPlot} from './AnalysisPlot';
import {chartOption} from '../charts/localizedChartOptions';
import {Table,SelectField} from '../../components';
import {csvText,download} from '../../api';
import {t,translateMessage,useLocale} from '../../i18n';
import {columnComparison,selectedColumnIndex,comparisonPresentation} from './columnResults';
import type {AnalysisResult} from '../../types';

type Props={result:AnalysisResult;onSelect?:(index:number)=>void;onSave:(index:number,view:'summary'|'plot'|'table',tableIndex?:number)=>void;canSave:boolean};
export function ColumnResults({result,onSelect,onSave,canSave}:Props){
 const [selected,setSelected]=useState(()=>selectedColumnIndex(result));
 const [detailsOpen,setDetailsOpen]=useState(false);
 const language=useLocale();const entries=result.column_results||[];const index=selected<entries.length?selected:selectedColumnIndex(result);
 const entry=entries[index],child=entry?.result;
 const comparison=columnComparison(result);
 const displayed=['onesample_t','ttest','paired_t'].includes(result.method)?inferenceTable(comparisonPresentation(comparison,translateMessage)):result.method==='bootstrap_mean_ci'?bootstrapTablePresentation(comparisonPresentation(comparison,translateMessage)):result.method==='welch_anova'?welchTablePresentation(comparisonPresentation(comparison,translateMessage),t):result.method==='ks_2samp'?ksTablePresentation(comparisonPresentation(comparison,translateMessage),t):comparisonPresentation(comparison,translateMessage);
 const option=useMemo(()=>child?.plot?chartOption({kind:child.plot.kind,color:'#6c5ce7',x:entry.column,y:''},child.plot):null,[child,language,entry?.column]);
 const meanComparison=comparesGroupMeans(result.method);
 function selectResult(next:number){setSelected(next);onSelect?.(next);}
 const selector=<SelectField searchable label={t('Result column')} value={String(index)} options={entries.map((item,i)=>({value:String(i),label:item.column+(item.status==='failed'?` · ${t('Failed')}`:'')}))} onChange={value=>{selectResult(Number(value));if(!meanComparison)setDetailsOpen(true);}}/>;
 const details=<>
   {!child?<p className="small-note" role="status">{translateMessage(entry?.error||'Analysis failed.')}</p>:<>
     {child.tables.map((table,i)=>{const shown=(child.mean_inference||child.hotelling)?inferenceTable(table):child.method==='bootstrap_mean_ci'?bootstrapTablePresentation(table):child.method==='welch_anova'?welchTablePresentation(table,t):child.method==='ks_2samp'?ksTablePresentation(table,t):table;return <details className="column-result-table" key={i}><summary>{t(table.title)}</summary>
       <div className="button-row"><button type="button" className="text-button" disabled={!canSave} onClick={()=>onSave(index,'table',i)}>{t('Send selected table to dashboard')}</button><button type="button" className="icon-button" aria-label={t('Export selected table CSV')} title={t('Export selected table CSV')} onClick={()=>download(csvText(table.rows,table.columns),`${result.method}-${entry.column}-${i}.csv`,'text/csv')}><ArrowDownToLine size={16}/></button></div>
       <Table columns={shown.columns} rows={shown.rows} translateHeaders={!!child.mean_inference||!!child.hotelling||['bootstrap_mean_ci','ks_2samp','welch_anova','binomial_test','sign_test','chi_square_gof','poisson_regression'].includes(child.method)} cellText={(child.mean_inference||child.hotelling)?inferenceCellText:child.method==='bootstrap_mean_ci'?bootstrapCellText:child.method==='welch_anova'?(column,value,row)=>welchCellText(column,value,row,t):child.method==='ks_2samp'?(column,value,row)=>ksCellText(column,value,row,t):undefined}/>
     </details>;})}
     {child.metrics.length>0&&<button type="button" className="text-button" disabled={!canSave} onClick={()=>onSave(index,'summary')}>{t('Send selected column summary to dashboard')}</button>}
     <div className="column-result-notes">{[...new Set(child.notes)].map((note,i)=><p className="small-note" key={i}>{analysisNote(note)}</p>)}</div>
   </>}
 </>;
 const hasPlots=entries.some(item=>item.result?.plot);
 return <div className="column-analysis-results"><BootstrapReceipt result={result}/>
   {meanComparison&&<div className="column-group-means">
     {selector}
     {child?<><ResultInterpretation result={child}/><GroupMeans result={child} feature={entry.column} group={result.parameters?.group}/></>:<p role="status">{translateMessage(entry?.error||'Analysis failed.')}</p>}
   </div>}
   <div className="section-heading"><h3>{t('Column comparison')}</h3><button type="button" className="icon-button" aria-label={t('Export column comparison CSV')} title={t('Export column comparison CSV')} onClick={()=>download(csvText(comparison.rows,comparison.columns),`${result.method}-columns.csv`,'text/csv')}><ArrowDownToLine size={17}/></button></div>
   <Table columns={displayed.columns} rows={displayed.rows} onRowActivate={row=>{const next=entries.findIndex(item=>item.column===row.column);if(next>=0){selectResult(next);setDetailsOpen(true);}}} selectedCells={{column:'column',values:entry?[entry.column]:[]}} cellText={['onesample_t','ttest','paired_t'].includes(result.method)?inferenceCellText:result.method==='bootstrap_mean_ci'?bootstrapCellText:result.method==='welch_anova'?(column,value,row)=>welchCellText(column,value,row,t):result.method==='ks_2samp'?(column,value,row)=>ksCellText(column,value,row,t):undefined} translateHeaders label={t('Column comparison')}/>
   {hasPlots?<div className="column-analysis-selected"><div className="column-result-toolbar">{!meanComparison&&selector}{option&&<button type="button" className="text-button" disabled={!canSave} onClick={()=>onSave(index,'plot')}>{t('Send selected plot to dashboard')}</button>}</div>
     {child&&<>{!meanComparison&&<ResultInterpretation result={child}/>}<KsReceipt result={child}/></>}
     {child?.plot&&<AnalysisPlot plot={child.plot} option={option} resultKey={String(index)}/>}
     {child?<details><summary>{t('Selected column details')}</summary>{details}</details>:<p className="small-note" role="status">{translateMessage(entry?.error||'Analysis failed.')}</p>}
   </div>:<details className="column-analysis-selected" open={detailsOpen} onToggle={event=>setDetailsOpen(event.currentTarget.open)}><summary>{t('Column details')}</summary>{!meanComparison&&selector}{child&&<>{!meanComparison&&<ResultInterpretation result={child}/>}<WelchReceipt result={child}/><BootstrapReceipt result={child}/><InferenceEvidence result={child}/></>} {details}</details>}
 </div>;
}
