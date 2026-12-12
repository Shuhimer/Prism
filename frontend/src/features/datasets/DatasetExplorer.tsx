import {useEffect,useId,useRef,useState,type ReactNode} from 'react';
import {api,post,number} from '../../api';
import {HelpTip} from '../inputs/HelpTip';
import {CategoryDistributionDialog} from '../tables/CategoryDistributionDialog';
import {locale,tr} from '../../i18n';
import {summaryTick} from '../tables/headerSummary';
import {Calculator,ChartNoAxesColumn,Ellipsis} from 'lucide-react';
import {Table} from '../../components';
import {ChevronUp} from 'lucide-react';
import {useDatasetVersion} from '../../DatasetVersions';
import {t} from '../../i18n';
import {selectedWorkspace} from '../home/workspaceUrl';
import type {Dataset} from '../../types';
import type {ExplorationFocus} from '../ai/agentContext';
import {categoryValuePresentation,defaultDistributionScope,distributionBasis,distributionColumnType,distributionRows,type Distribution,type DistributionScope} from './distribution';
import {categoryValueLabel} from './categoryValueLabel';
import type {DistributionEntry} from './distributionPool';
import {useDistributions} from './useDistributions';
import {DistributionColumnList} from './DistributionColumnList';
import './datasetExplorer.css';
type ColumnActions = {onPrepare?:(column:string)=>void;onSummarize:(column:string)=>void;onChart:(column:string)=>void};
export function DatasetExplorer({dataset,onPrepare,onSummarize,onChart,onFocus,overview}:{dataset:Dataset;onFocus?:(focus:ExplorationFocus)=>void;overview:ReactNode}&ColumnActions){
  const version=useDatasetVersion(dataset.id);
  const [selection,setSelection]=useState<{datasetId:string;column:string;explicit:boolean}>({datasetId:dataset.id,column:dataset.columns[0]?.name||'',explicit:false});
  const column=selection.datasetId===dataset.id&&dataset.columns.some(item=>item.name===selection.column)?selection.column:dataset.columns[0]?.name||'';
  const [scopeSelection,setScopeSelection]=useState<{datasetId:string;scope:DistributionScope}|null>(null);
  const scope:DistributionScope=scopeSelection?.datasetId===dataset.id?scopeSelection.scope:defaultDistributionScope(dataset.rows);
  const setScope=(scope:DistributionScope)=>setScopeSelection({datasetId:dataset.id,scope});
  useEffect(()=>{onFocus?.({datasetId:dataset.id,tab:'distribution',selection:column?(selection.datasetId===dataset.id&&selection.explicit?'explicit':'default'):'none',column:column||undefined,scope});},[dataset.id,column,selection.datasetId,selection.explicit,scope.mode,scope.row_limit,onFocus]);
  const identity=JSON.stringify([selectedWorkspace(),dataset.id,version,dataset.managed_source?.current_version_id,scope]);
  return <div className="distribution-explorer">
    <div className="distribution-toolbar">{overview}<DistributionScopeControls key={JSON.stringify([dataset.id,scope])} scope={scope} onApply={setScope}/></div>
    <DistributionBrowser key={identity} scope={scope} dataset={dataset} column={column} onColumn={column=>setSelection({datasetId:dataset.id,column,explicit:true})} onPrepare={onPrepare} onSummarize={onSummarize} onChart={onChart}/>
  </div>;
}
function DistributionScopeControls({scope,onApply}:{scope:DistributionScope;onApply:(scope:DistributionScope)=>void}){
  const [mode,setMode]=useState(scope.mode),[limit,setLimit]=useState(String(scope.row_limit));
  const n=Number(limit),valid=Number.isInteger(n)&&n>=1&&n<=1000000;
  const changed=mode!==scope.mode||(mode!=='all'&&n!==scope.row_limit);
  return <form className="distribution-scope-controls" onSubmit={event=>{event.preventDefault();if(mode==='all'||valid)onApply({mode,row_limit:mode==='all'?scope.row_limit:n});}}>
    <label className="field">{t('Distribution scope')}<select aria-label={t('Distribution scope')} value={mode} onChange={event=>setMode(event.target.value as DistributionScope['mode'])}><option value="random">{t('Random sample')}</option><option value="all">{t('All rows')}</option><option value="first">{t('First N rows')}</option><option value="last">{t('Last N rows')}</option></select></label>
    {mode!=='all'&&<label className="field">{t('Number of rows')}<input type="number" aria-label={t('Number of rows')} min={1} max={1000000} step={1} value={limit} onChange={event=>setLimit(event.target.value)}/></label>}
    <button type="submit" className="button" disabled={!changed||(mode!=='all'&&!valid)}>{t('Apply')}</button>
    <HelpTip label={t('Distribution scope')}>{mode==='random'?t('Random rows without replacement. Stored datasets use the same sampled rows across columns.'):mode==='all'?t('All rows are aggregated on the server. Large datasets may take longer.'):t('First and last refer to source row order, not time order. Virtual dataset order may vary after rebuilding.')}{mode!=='all'&&<> {t('Use 1–1,000,000 rows. If N exceeds the dataset size, all rows are used.')}</>}</HelpTip>
    {mode!=='all'&&!valid&&<span className="distribution-scope-error" role="status">{t('Use 1–1,000,000 rows. If N exceeds the dataset size, all rows are used.')}</span>}
  </form>;
}
function DistributionBrowser({dataset,column,onColumn,scope,onPrepare,onSummarize,onChart}:{dataset:Dataset;column:string;onColumn:(column:string)=>void;scope:DistributionScope}&ColumnActions){
  const root=useRef<HTMLDivElement>(null);
  function choose(name:string,reveal=false){
    onColumn(name);
    if(reveal&&root.current?.querySelector<HTMLElement>('.distribution-back')?.offsetWidth){
      requestAnimationFrame(()=>root.current?.querySelector<HTMLElement>('.distribution-detail')?.scrollIntoView({block:'start'}));
    }
  }
  function back(){const field=root.current?.querySelector<HTMLInputElement>('input[type=search]');field?.parentElement?.scrollIntoView({block:'start'});field?.focus({preventScroll:true});}
  const [visible,setVisible]=useState<string[]>([]);
  const cache=useDistributions(dataset.id,[column,...visible].filter(Boolean),scope);
  return <div ref={root} className="dataset-explorer distribution-browser"><DistributionColumnList columns={dataset.columns} selected={column} onSelect={choose} onVisible={setVisible} get={cache.get}/><DistributionDetail key={column} scope={scope} dataset={dataset} column={column} entry={cache.get(column)} onBack={back} retry={()=>cache.retry(column)} onPrepare={onPrepare} onSummarize={onSummarize} onChart={onChart}/></div>;
}
function DistributionDetail({dataset,column,entry,retry,onBack,scope,onPrepare,onSummarize,onChart}:{scope:DistributionScope;dataset:Dataset;column:string;entry?:DistributionEntry<Distribution>;retry:()=>void;onBack:()=>void}&ColumnActions){
  const captionId=useId(),scopeHintId=useId();
  const key=column;
  const [more,setMore]=useState(false);
  const current=entry?.error?{error:t('Unable to load this distribution. Check access to the dataset and try again.')}:null;
  const result=entry?.value;
  const field=dataset.columns.find(item=>item.name===column);
  const chartIssue=field&&distributionColumnType(field)==='other'
    ? t('Distributions require scalar values. Prepare binary or nested columns as text or numbers first.')
    : result?.coverage==='full'&&result.valid_count===0 ? t('No valid values are available for this distribution.') : undefined;
  const explainScope=field&&(result?result.coverage!=='full':scope.mode!=='all');
  const loading=!!column&&!entry;
  const rows = result?.status === 'ready' ? distributionRows(result) : [];
  const values = rows.filter(row => row.role === 'value' || row.role === 'other');
  const peak = Math.max(1, ...values.map(row => row.count));
  const label = (row: (typeof rows)[number]) => row.role === 'value' ? result?.kind === 'categorical' ? categoryValueLabel(categoryValuePresentation(row.label)).display : row.label : t(row.label);
  return <section className="distribution-detail" aria-label={t('Column distributions')}>
    <button type="button" className="text-button distribution-back" onClick={onBack}><ChevronUp size={14}/>{t('Back to columns')}</button>
    <header className="explorer-detail-heading"><h3>{column}</h3><span>{field?.dtype}</span>
      {field&&<div className="distribution-column-actions">
        {onPrepare&&<button type="button" className="button" onClick={()=>onPrepare(column)}>{t('Prepare this column')}</button>}
        <button type="button" className="button" aria-describedby={explainScope?scopeHintId:undefined} onClick={()=>onSummarize(column)}><Calculator size={15} aria-hidden="true"/>{t('Summarize column')}</button>
        <button type="button" className="button" aria-describedby={explainScope?scopeHintId:undefined} disabled={!!chartIssue} title={chartIssue} onClick={()=>onChart(column)}><ChartNoAxesColumn size={15} aria-hidden="true"/>{t('Chart distribution')}</button>
      </div>}
    </header>
    {explainScope&&<p id={scopeHintId} className="small-note">{t('Column summaries and charts use the full dataset. The row scope below applies to this preview.')}</p>}
    <div role="status" className={loading?'small-note':'visually-hidden'}>{!column ? t('Choose a column to see its distribution.') : loading ? t('Loading distribution…') : current?.error ? t('Distribution could not be loaded.') : result?.status === 'unavailable' ? t('Distribution unavailable for this column.') : t('Distribution loaded.')}</div>
    <div className="explorer-results" aria-busy={loading}>
      {current?.error && <p>{current.error} <button className="button" onClick={() => retry()}>{t('다시 시도')}</button></p>}
      {result?.status === 'unavailable' && <p>{t(result.reason==='unsupported_type'?'Distributions require scalar values. Prepare binary or nested columns as text or numbers first.':'This column is not included in the available bounded preview. A distribution is unavailable.')}</p>}
      {result?.status === 'ready' && <>
        <div id={captionId} className="explorer-coverage"><strong>{t(distributionBasis(result))}</strong>{' · '}{t('Analyzed rows')}: {number(result.analyzed_rows)} / {result.total_rows === null ? t('Unknown total') : number(result.total_rows)} <HelpTip label={t('Distribution scope')}>{t('Percentage denominator: all analyzed rows, including missing and invalid values.')} ({number(result.denominator)}){result.coverage !== 'full' && <> {t(result.observation_basis==='random'?'A random sample may differ from the full distribution.':'Source-order subsets may not represent the full dataset. This is not a random sample.')}</>}</HelpTip></div>
        {result.observation_basis === 'cached_preview' && <p className="small-note">{t('Cached preview: missing values may include non-finite numeric values.')}</p>}
        <p className="explorer-counts">{t('Valid values')}: {number(result.valid_count)} · {t('Missing values')}: {number(result.missing_count)} · {t('Invalid values')}: {number(result.invalid_count)}</p>
        {!result.analyzed_rows ? <p>{t('No rows are available to summarize.')}</p> : !result.valid_count ? <p>{t('No valid values are available for this distribution.')}</p> : <>
          {result.kind === 'numeric' ? <>
            <div className="explorer-histogram" role="img" aria-label={t('Numeric histogram. Exact bin bounds and counts are available in the distribution values table.')} aria-describedby={captionId}>
              {values.map((row, index) => <div key={index} className="explorer-bin" title={`${row.label}: ${row.count}`}><div className="explorer-bin-track"><span className="explorer-bin-count" style={{bottom:`${row.count / peak * 100}%`}}>{number(row.count)}</span><span className="explorer-bin-bar" style={{ height: `${row.count / peak * 100}%` }}/></div><small>{summaryTick(result.bins[index]?.lower??0,locale())}</small></div>)}
            </div><div className="explorer-bin-help"><span className="small-note">{t('Final upper bound')}: {summaryTick(result.bins.at(-1)?.upper??0,locale())}</span><HelpTip label={t('Numeric histogram')}>{t('Bins include their lower bound and exclude their upper bound, except the final bin which includes both.')}</HelpTip></div>
          </> : <div className="explorer-categories" aria-describedby={captionId}>{values.map((row, index) => {const presentation=row.role==='value'&&result.kind==='categorical'?categoryValueLabel(categoryValuePresentation(row.label)):undefined;return <div className="explorer-category" key={index}><span className="explorer-category-label" aria-label={presentation?.accessibleLabel} title={row.role==='value'?row.label:undefined}>{label(row)}{presentation?.note&&<small>{presentation.note}</small>}</span><span className="explorer-category-track" aria-hidden="true"><span style={{ width: `${row.percentage}%` }}/></span><span>{number(row.count)} ({number(row.percentage)}%)</span></div>;})}</div>}
        </>}
        {result.kind==='categorical'&&result.other_count>0&&<button type="button" className="text-button distribution-more" aria-label={tr`More distribution: ${column}`} onClick={()=>setMore(true)}><Ellipsis size={16}/>{t('More distribution')}</button>}
        {more&&<CategoryDistributionDialog column={column} revision={JSON.stringify(scope)} close={()=>setMore(false)} load={(signal,options)=>api<Distribution>(`/datasets/${encodeURIComponent(dataset.id)}/distribution`,{...post({column,...scope,top_n:50,category_offset:options.offset,category_search:options.search}),signal})}/>}
        <details className="explorer-values"><summary>{t('Distribution values')}</summary><Table key={key} columns={[t(result.kind === 'numeric' ? 'Bin / value status' : 'Category / value status'), t('Count'), t('Percentage')]} rows={rows.map(row => ({ [t(result.kind === 'numeric' ? 'Bin / value status' : 'Category / value status')]: label(row), [t('Count')]: row.count, [t('Percentage')]: row.percentage }))}/></details>
      </>}
    </div>
  </section>;
}
