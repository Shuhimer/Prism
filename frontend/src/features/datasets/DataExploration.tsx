import {useEffect,useId,useMemo,useRef,useState} from 'react';
import {Database,ChartNoAxesColumn,Columns3,Calculator,Search,ArrowLeft,X} from 'lucide-react';
import {Table} from '../../components';
import {DatasetSemantics} from '../../DatasetContext';
import {t,tx} from '../../i18n';
import type {Dataset} from '../../types';
import type {ExplorationFocus} from '../ai/agentContext';
import {DatasetTable} from '../tables/DatasetTable';
import {HelpTip} from '../inputs/HelpTip';
import {DatasetOverview} from './DatasetOverview';
import {DatasetExplorer} from './DatasetExplorer';
import {explorationMetadata} from './explorationMetadata';
import './datasetExplorer.css';
const tabs=[['preview','데이터',Database],['distribution','Distribution',ChartNoAxesColumn],['schema','컬럼 정보',Columns3],['summary','기술 통계',Calculator]] as const;
type Tab=typeof tabs[number][0];
export type DataExplorationProps = {
  dataset: Dataset; onPrepare?:(column:string)=>void; onFocus?: (focus:ExplorationFocus)=>void; onManage: () => void; onSummarize: (column?: string) => void; onChart: (column?: string) => void; onReturnToAnalysis?: () => void;
};
export function DataExploration({dataset,onPrepare,onFocus,onManage,onSummarize,onChart,onReturnToAnalysis}:DataExplorationProps){
  const [tab,setTab]=useState<Tab>('preview');
  const [searches,setSearches]=useState({datasetId:dataset.id,schema:'',summary:''});
  const searchField=useRef<HTMLInputElement>(null);
  const query=searches.datasetId===dataset.id&&(tab==='schema'||tab==='summary')?searches[tab]:'';
  function setQuery(section:'schema'|'summary',value:string){
    setSearches(previous=>({...(previous.datasetId===dataset.id?previous:{datasetId:dataset.id,schema:'',summary:''}),[section]:value}));
  }
  useEffect(()=>{if(tab!=='distribution')onFocus?.({datasetId:dataset.id,tab,selection:'none'});},[dataset.id,tab,onFocus]);
  const id=useId(),list=useRef<HTMLDivElement>(null);
  const [missingDataset,setMissingDataset]=useState<string>();
  const missingOnly=missingDataset===dataset.id;
  const metadataCount=tab==='summary'?dataset.summary.length:dataset.columns.length;
  const metadata=useMemo(()=>tab==='schema'||tab==='summary'?explorationMetadata(dataset,tab,query,missingOnly):{columns:[],rows:[]},[dataset,tab,query,missingOnly]);
  function focusTab(target:Tab){
    list.current?.querySelector<HTMLButtonElement>(`[id="${id}-${target}"]`)?.focus();
  }
  function inspectMissing(){
    setMissingDataset(dataset.id);setQuery('schema','');setTab('schema');focusTab('schema');
  }
  return <>{tab!=='distribution'&&<DatasetOverview dataset={dataset} onInspectMissing={inspectMissing}/>}<section className="panel data-exploration" aria-label={t('데이터 탐색')}>
    <div className="exploration-toolbar">
      <div ref={list} className="exploration-tabs" role="tablist" aria-label={t('데이터 탐색')} onKeyDown={event=>{
        const index=tabs.findIndex(item=>item[0]===tab);
        const next=event.key==='ArrowRight'?(index+1)%tabs.length:event.key==='ArrowLeft'?(index+tabs.length-1)%tabs.length:event.key==='Home'?0:event.key==='End'?tabs.length-1:null;
        if(next===null)return;event.preventDefault();setTab(tabs[next][0]);list.current?.querySelectorAll<HTMLButtonElement>('[role=tab]')[next]?.focus();
      }}>{tabs.map(([value,label,Icon])=><button key={value} id={`${id}-${value}`} type="button" role="tab" aria-selected={tab===value} aria-controls={`${id}-panel`} tabIndex={tab===value?0:-1} className={tab===value?'active':''} onClick={()=>setTab(value)}><Icon size={14} aria-hidden="true"/>{t(label)}</button>)}</div>
      <div className="exploration-next-actions">
        {(onReturnToAnalysis || tab!=='distribution')&&<button type="button" className="button" onClick={onReturnToAnalysis || (()=>onSummarize())}>{onReturnToAnalysis ? <ArrowLeft size={15} aria-hidden="true"/> : <Calculator size={15} aria-hidden="true"/>}{t(onReturnToAnalysis ? 'Return to analysis' : 'Summarize this dataset')}</button>}
        {tab!=='distribution'&&<button type="button" className="button" onClick={()=>onChart()}><ChartNoAxesColumn size={15} aria-hidden="true"/>{t('Create a chart')}</button>}
        <HelpTip label={t('데이터 탐색')}>{t('표는 화면 영역을 나누어 조회합니다. 통계와 내보내기는 전체 데이터를 사용합니다.')}</HelpTip>
      </div>
    </div>
    <div id={`${id}-panel`} role="tabpanel" aria-labelledby={`${id}-${tab}`} tabIndex={0}>
      {tab==='preview'?<DatasetTable key={dataset.id} dataset={dataset}/>:tab==='distribution'?<DatasetExplorer onPrepare={onPrepare} key={dataset.id} dataset={dataset} onFocus={onFocus} onSummarize={onSummarize} onChart={onChart} overview={<DatasetOverview compact dataset={dataset} onInspectMissing={inspectMissing}/>}/>:<>
        {metadataCount>0&&<div className="exploration-metadata-controls"><label className="distribution-column-search"><Search size={15} aria-hidden="true"/><input ref={searchField} type="search" aria-label={t('Search columns')} placeholder={t('Search columns')} value={query} onChange={event=>setQuery(tab,event.target.value)}/></label>{tab==='schema'&&missingOnly&&<button type="button" className="button" onClick={()=>{setMissingDataset(undefined);focusTab('schema');}} aria-label={t('Show all columns')}>{t('Columns with missing values')} <X size={13} aria-hidden="true"/></button>}<span className="small-note">{tx('{0} of {1} columns',[metadata.rows.length,metadataCount])}</span>{tab==='summary'&&<HelpTip label={t('기술 통계')}>{t('Cached statistics use valid finite numbers. Standard deviation is the sample standard deviation (ddof=1). Approximate medians are marked.')}</HelpTip>}</div>}
        {metadataCount>0&&<div hidden={!metadata.rows.length}><Table key={`${tab}-${dataset.id}`} label={t(tab==='schema'?'컬럼 정보':'기술 통계')} translateHeaders columns={metadata.columns} rows={metadata.rows.map(row=>'Column kind' in row?{...row,'Column kind':t(row['Column kind'])}:row)}/></div>}
        {!metadata.rows.length&&<div className="exploration-empty">
          {tab==='summary'&&!dataset.summary.length ? <>
            <p role="status">{t(dataset.columns.some(column=>column.numeric)?'No numeric summaries are available for this dataset.':'This dataset has no numeric columns to summarize.')}</p>
            {dataset.columns.length>0&&<button type="button" className="text-button" onClick={()=>{setTab('distribution');focusTab('distribution');}}>{t('View distributions')}</button>}
          </> : <>
            <p role="status">{t('No matching columns.')}</p>
            {query.trim()&&<button type="button" className="text-button" onClick={()=>{setQuery(tab,'');searchField.current?.focus();}}>{t('Clear search')}</button>}
          </>}
        </div>}
      </>}
    </div>
    <div className="explorer-management-link"><button type="button" className="text-button" onClick={onManage}>{t('Manage source and column types')}</button></div>
    <DatasetSemantics key={`semantics-${dataset.id}`} dataset={dataset}/>
  </section></>;
}
