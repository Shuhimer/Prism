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
import {useEffect,useId,useMemo,useRef,useState} from 'react';
import {ArrowDownToLine,ChevronLeft,ChevronRight} from 'lucide-react';
import {AnalysisPlot} from './AnalysisPlot';
import {chartOption} from '../charts/localizedChartOptions';
import {Table,SelectField} from '../../components';
import {csvText,download} from '../../api';
import {t,translateMessage,useLocale} from '../../i18n';
import {columnComparison,selectedColumnIndex,comparisonPresentation,initialColumnResultView} from './columnResults';
import type {AnalysisResult} from '../../types';
import './columnResults.css';

type Props={result:AnalysisResult;onSelect?:(index:number)=>void;onSave:(index:number,view:'summary'|'plot'|'table',tableIndex?:number)=>void;canSave:boolean};
export function ColumnResults({result,onSelect,onSave,canSave}:Props){
 const comparisonFirst=initialColumnResultView(result)==='comparison';
 const [view,setView]=useState<'comparison'|'column'>(()=>initialColumnResultView(result));
 const viewId=useId();
 const focusSelected=useRef(false);
 const [selected,setSelected]=useState(()=>selectedColumnIndex(result));
 const [detailsOpen,setDetailsOpen]=useState(false);
 const selectedHeading=useId();
 const selectedRef=useRef<HTMLElement>(null);
 const language=useLocale();const entries=result.column_results||[];const index=selected<entries.length?selected:selectedColumnIndex(result);
 const entry=entries[index],child=entry?.result;
 const comparison=columnComparison(result);
 const displayed=['onesample_t','ttest','paired_t'].includes(result.method)?inferenceTable(comparisonPresentation(comparison,translateMessage)):result.method==='bootstrap_mean_ci'?bootstrapTablePresentation(comparisonPresentation(comparison,translateMessage)):result.method==='welch_anova'?welchTablePresentation(comparisonPresentation(comparison,translateMessage),t):result.method==='ks_2samp'?ksTablePresentation(comparisonPresentation(comparison,translateMessage),t):comparisonPresentation(comparison,translateMessage);
 const option=useMemo(()=>child?.plot?chartOption({kind:child.plot.kind,color:'#6c5ce7',x:entry.column,y:''},child.plot):null,[child,language,entry?.column]);
 const meanComparison=comparesGroupMeans(result.method);
 useEffect(()=>{
   if(focusSelected.current&&view==='column'){
     focusSelected.current=false;
     selectedRef.current?.scrollIntoView({block:'start',behavior:'instant'});
     selectedRef.current?.focus({preventScroll:true});
   }
 },[view,index]);
 function selectResult(next:number){setSelected(next);onSelect?.(next);}
 const selector=<div className="column-result-navigation">
   <SelectField required searchable label={t('Result column')} value={String(index)} options={entries.map((item,i)=>({value:String(i),label:item.column+(item.status==='failed'?` · ${t('Failed')}`:'')}))} onChange={value=>selectResult(Number(value))}/>
   <div className="column-result-paging">
     <button type="button" className="icon-button" aria-label={`${t('Previous')} · ${t('Result column')}`} title={t('Previous')} disabled={index<=0} onClick={()=>selectResult(index-1)}><ChevronLeft size={18}/></button>
     <span className="column-result-position" role="status" aria-live="polite" aria-atomic="true">{index+1} / {entries.length}</span>
     <button type="button" className="icon-button" aria-label={`${t('Next')} · ${t('Result column')}`} title={t('Next')} disabled={index>=entries.length-1} onClick={()=>selectResult(index+1)}><ChevronRight size={18}/></button>
   </div>
 </div>;
 const resultTable=(table:AnalysisResult['tables'][number],i:number,primary=false)=>{
   const shown=(child?.mean_inference||child?.hotelling)?inferenceTable(table):child?.method==='bootstrap_mean_ci'?bootstrapTablePresentation(table):child?.method==='welch_anova'?welchTablePresentation(table,t):child?.method==='ks_2samp'?ksTablePresentation(table,t):table;
   const content=<>
     <div className="button-row"><button type="button" className="text-button" disabled={!canSave} onClick={()=>onSave(index,'table',i)}>{t('Send selected table to dashboard')}</button><button type="button" className="icon-button" aria-label={t('Export selected table CSV')} title={t('Export selected table CSV')} onClick={()=>download(csvText(table.rows,table.columns),`${result.method}-${entry.column}-${i}.csv`,'text/csv')}><ArrowDownToLine size={16}/></button></div>
     <Table columns={shown.columns} rows={shown.rows} translateHeaders={!!child?.mean_inference||!!child?.hotelling||['bootstrap_mean_ci','ks_2samp','welch_anova','binomial_test','sign_test','chi_square_gof','poisson_regression'].includes(child?.method||'')} cellText={(child?.mean_inference||child?.hotelling)?inferenceCellText:child?.method==='bootstrap_mean_ci'?bootstrapCellText:child?.method==='welch_anova'?(column,value,row)=>welchCellText(column,value,row,t):child?.method==='ks_2samp'?(column,value,row)=>ksCellText(column,value,row,t):undefined}/>
   </>;
   return primary?<section className="column-result-primary-table" key={i}><h3>{t(table.title)}</h3>{content}</section>:<details className="column-result-table" key={i}><summary>{t(table.title)}</summary>{content}</details>;
 };
 const details=child&&<>
   <WelchReceipt result={child}/><BootstrapReceipt result={child}/><InferenceEvidence result={child}/><KsReceipt result={child}/>
   {child.tables.map((table,i)=>!child.plot&&i===0?null:resultTable(table,i))}
   {child.metrics.length>0&&<button type="button" className="text-button" disabled={!canSave} onClick={()=>onSave(index,'summary')}>{t('Send selected column summary to dashboard')}</button>}
   <div className="column-result-notes">{[...new Set(child.notes)].map((note,i)=><p className="small-note" key={i}>{analysisNote(note)}</p>)}</div>
 </>;
 const comparisonContent=<>     <div className="section-heading"><h3>{t('Column comparison')}</h3><button type="button" className="icon-button" aria-label={t('Export column comparison CSV')} title={t('Export column comparison CSV')} onClick={()=>download(csvText(comparison.rows,comparison.columns),`${result.method}-columns.csv`,'text/csv')}><ArrowDownToLine size={17}/></button></div>
     <Table columns={displayed.columns} rows={displayed.rows} onRowActivate={row=>{const next=entries.findIndex(item=>item.column===row.column);if(next>=0){focusSelected.current=true;selectResult(next);setView('column');if(view==='column'&&next===index){focusSelected.current=false;selectedRef.current?.scrollIntoView({block:'start',behavior:'instant'});selectedRef.current?.focus({preventScroll:true});}}}} selectedCells={{column:'column',values:entry?[entry.column]:[]}} cellText={['onesample_t','ttest','paired_t'].includes(result.method)?inferenceCellText:result.method==='bootstrap_mean_ci'?bootstrapCellText:result.method==='welch_anova'?(column,value,row)=>welchCellText(column,value,row,t):result.method==='ks_2samp'?(column,value,row)=>ksCellText(column,value,row,t):undefined} translateHeaders label={t('Column comparison')}/>
</>;
 return <div className="column-analysis-results" data-column-result-view={view}>
   {comparisonFirst&&<div className="column-result-view-tabs" role="tablist" aria-label={t('Column comparison')} onKeyDown={event=>{
     const next=event.key==='ArrowRight'||event.key==='ArrowLeft'?(view==='comparison'?'column':'comparison'):event.key==='Home'?'comparison':event.key==='End'?'column':null;
     if(!next)return;event.preventDefault();setView(next);event.currentTarget.querySelector<HTMLButtonElement>(`[data-column-view-button="${next}"]`)?.focus();
   }}>{(['comparison','column'] as const).map(value=><button type="button" key={value} id={`${viewId}-${value}`} role="tab" data-column-view-button={value} aria-selected={view===value} aria-controls={`${viewId}-panel`} tabIndex={view===value?0:-1} onClick={()=>setView(value)}>{t(value==='comparison'?'Column comparison':'Result column')}</button>)}</div>}
   <div id={`${viewId}-panel`} role={comparisonFirst?'tabpanel':undefined} aria-labelledby={comparisonFirst?`${viewId}-${view}`:undefined}>
   {comparisonFirst&&view==='comparison'?<section className="column-comparison-primary">{comparisonContent}</section>:<>
   <section className="column-analysis-selected" ref={selectedRef} tabIndex={-1} aria-labelledby={selectedHeading}>
     <div className={`column-result-focus${child?.plot?' has-plot':''}`}>
       <div className="column-result-reading">
         <div className="column-result-toolbar">{selector}</div>
         <h3 id={selectedHeading} className="column-result-heading"><bdi>{entry?.column}</bdi>{entry?.status==='failed'&&<span> · {t('Failed')}</span>}</h3>
         {child?<>
           <ResultInterpretation result={child}/>
           {meanComparison&&<GroupMeans result={child} feature={entry.column} group={result.parameters?.group}/>}
           {child.plot&&<button type="button" className="text-button column-result-save-plot" disabled={!canSave} onClick={()=>onSave(index,'plot')}>{t('Send selected plot to dashboard')}</button>}
         </>:<p className="small-note" role="status">{translateMessage(entry?.error||'Analysis failed.')}</p>}
       </div>
       {child?.plot&&<div className="column-result-plot"><AnalysisPlot plot={child.plot} option={option} resultKey={String(index)}/></div>}
     </div>
     {child&&<>
       {!child.plot&&child.tables[0]&&resultTable(child.tables[0],0,true)}
       <details className="column-selected-details" open={detailsOpen} onToggle={event=>setDetailsOpen(event.currentTarget.open)}><summary>{t('Selected column details')}</summary>{details}</details>
     </>}
   </section>
   </>}
   </div>
   {!comparisonFirst&&<details className="column-comparison-details">
     <summary>{t('Column comparison')} <span className="column-comparison-count">({entries.length})</span></summary>
     {comparisonContent}
   </details>}
   <BootstrapReceipt result={result}/>
 </div>;
}
