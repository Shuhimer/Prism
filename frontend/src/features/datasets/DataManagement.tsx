import {DatasetOriginIcon} from './DatasetOriginIcon';
import {FileClipboardImport} from './FileClipboardImport';
import {RenewablePreparation} from './RenewablePreparation';
import {DatasetQualitySummary} from './DatasetQualitySummary';
import {SourceSchemaChange} from './SourceSchemaChange';
import { useEffect, useMemo, useRef, useState } from 'react';
import { number } from '../../api';
import { t } from '../../i18n';
import { SourceDrawer } from './SourceDrawer';
import { ManagedSourcePanel } from '../../ManagedSourcePanel';
import { ArrowLeft, ArrowRight, Calculator, Search, Workflow } from 'lucide-react';
import { sourceStatus } from '../../managedSources';
import type { Dataset, DatasetInfo } from '../../types';
import { TypeCorrection } from './TypeCorrection';
import { isManagedOriginal, managementPageSize, matchingDatasets, sortManagementDatasets } from './managementModel';
import './dataManagement.css';
export type DataManagementProps = {
  importedDatasetId?: string; onImportRevealed?: () => void;
  datasets: DatasetInfo[]; dataset: Dataset | null; selectedId: string;
  onSelect: (id: string) => void; onUpload: () => void; onFile: (file: File) => Promise<true | string>;
  onDelete: (info: DatasetInfo) => void; onCreated: (info: Dataset) => Promise<void>;
  onExplore: (id: string) => void; onSummarize: (id: string) => void; onPrepare: (id: string, edit?: boolean) => void;
  shared: boolean; canDelete: boolean; busy: boolean; refreshDatasets: () => Promise<void>; onConnections?: () => void;
};
export function DataManagement({ importedDatasetId, onImportRevealed, datasets, dataset, selectedId, onSelect, onUpload, onFile, onDelete, onCreated, onExplore, onSummarize, onPrepare, shared, canDelete, busy, refreshDatasets, onConnections }: DataManagementProps) {
  const correctionOpener = useRef<HTMLButtonElement>(null), detailHeading = useRef<HTMLHeadingElement>(null);
  const restoreFocus = (success = false) => requestAnimationFrame(() => (success ? detailHeading.current : correctionOpener.current || detailHeading.current)?.focus());
  const [query, setQuery] = useState(''), [classification, setClassification] = useState('all');
  const [sort, setSort] = useState<'name' | 'newest'>('newest');
  const [mobileDetail,setMobileDetail]=useState(false);
  useEffect(() => {
    if (!importedDatasetId || importedDatasetId !== selectedId || !datasets.some(item => item.id === importedDatasetId)) return;
    setQuery('');
    setClassification('all');
    setSort('newest');
    const index = sortManagementDatasets(datasets, 'newest').findIndex(item => item.id === importedDatasetId);
    setPage(Math.max(0, Math.floor(index / managementPageSize)));
    setMobileDetail(true);
    onImportRevealed?.();
    if (matchMedia('(max-width:800px)').matches) requestAnimationFrame(() => detailHeading.current?.focus());
  }, [datasets, selectedId, importedDatasetId, onImportRevealed]);
  const [page, setPage] = useState(0), [sourcesOpen, setSourcesOpen] = useState(false);
  const [correctionTarget, setCorrectionTarget] = useState<Dataset | null>(null);
  const correctionHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { if (correctionTarget) correctionHeading.current?.focus(); }, [correctionTarget]);
  const [created, setCreated] = useState<{name: string; parent: string} | null>(null);
  const selected = datasets.find(item => item.id === selectedId);
  const currentDataset=dataset?.id===selectedId?dataset:null;
  const filtered = useMemo(
    () => sortManagementDatasets(matchingDatasets(datasets, query, classification), sort),
    [datasets, query, classification, sort],
  );
  const currentPage = Math.min(page, Math.max(0, Math.ceil(filtered.length / managementPageSize) - 1));
  const visible = filtered.slice(currentPage * managementPageSize, (currentPage + 1) * managementPageSize);
  const label = (item: DatasetInfo) => t(item.classification === 'source' ? 'Source' : item.classification === 'derived' ? 'Derived' : 'Unknown origin');
  return <div className="data-management">
    <FileClipboardImport busy={busy} onFile={onFile} firstDataset={!datasets.length} onUpload={onUpload} onConnect={()=>setSourcesOpen(true)}/>
    {created&&<p role="status">{t('Created dataset')}: <strong>{created.name}</strong> · {t('Created from')}: {created.parent}</p>}
    {sourcesOpen&&<SourceDrawer close={()=>setSourcesOpen(false)} datasets={datasets} selectedId={selectedId} onCreated={async value=>{await onCreated(value);setMobileDetail(true);}} shared={shared} refreshDatasets={refreshDatasets} onConnections={onConnections}/>}
    {!!datasets.length && <div className="management-grid" data-detail-open={mobileDetail}><section className="panel management-catalog" aria-label={t('Dataset inventory')}>
      <header className="management-catalog-heading">
        <h2>{t('Dataset inventory')}</h2>
        <span className="management-result-count" role="status">{query.trim() || classification !== 'all' ? `${number(filtered.length)} / ${number(datasets.length)}` : number(datasets.length)} <span className="visually-hidden">{t('datasets')}</span></span>
      </header>
      <div className="management-filters"><label className="field"><span>{t('Search datasets')}</span>
        <span className="management-search"><Search size={15} aria-hidden="true"/><input type="search" value={query} onChange={event => { setQuery(event.target.value); setPage(0); }} /></span>
      </label>
      <label className="field"><span>{t('Dataset origin')}</span><select value={classification} onChange={event => { setClassification(event.target.value); setPage(0); }}><option value="all">{t('All datasets')}</option><option value="source">{t('Source')}</option><option value="derived">{t('Derived')}</option><option value="unknown">{t('Unknown origin')}</option></select></label><label className="field"><span>{t('Sort datasets')}</span><select value={sort} onChange={event => { setSort(event.target.value as 'name' | 'newest'); setPage(0); }}><option value="newest">{t('Newest first')}</option><option value="name">{t('Name')}</option></select></label></div>
      {!visible.length && <div className="management-empty" role="status"><p>{t('No datasets match these filters.')}</p><button type="button" className="text-button" onClick={()=>{setQuery('');setClassification('all');setPage(0);}}>{t('Clear filters')}</button></div>}
      <ul className="management-assets">{visible.map(item => <li key={item.id}><button data-dataset-id={item.id} className={`management-asset ${selected?.id === item.id ? 'active' : ''}`} aria-pressed={selected?.id === item.id} disabled={busy} onClick={() => {onSelect(item.id);setMobileDetail(true);if(matchMedia("(max-width:800px)").matches)requestAnimationFrame(()=>detailHeading.current?.focus());}}><span className="management-asset-heading"><span className="management-asset-name"><DatasetOriginIcon dataset={item}/><strong>{item.name}</strong></span><span className="management-origin-tag" data-origin={item.classification || 'unknown'}>{label(item)}</span></span><span>{number(item.rows)} {t('rows')} · {number(item.column_count)} {t('columns')}</span></button></li>)}</ul>
      {filtered.length > managementPageSize && <div className="button-row"><button className="button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>{t('Previous')}</button><span>{currentPage + 1} / {Math.ceil(filtered.length / managementPageSize)}</span><button className="button" disabled={(currentPage + 1) * managementPageSize >= filtered.length} onClick={() => setPage(currentPage + 1)}>{t('Next')}</button></div>}
    </section><section className="panel management-detail" aria-label={t('Dataset details')}>
      {selected ? <><button className="text-button management-back" onClick={()=>{setMobileDetail(false);requestAnimationFrame(()=>document.querySelector<HTMLButtonElement>(`.management-asset[data-dataset-id="${selected.id}"]`)?.focus());}}><ArrowLeft size={16}/>{t('Back to datasets')}</button><h3 ref={detailHeading} tabIndex={-1}>{selected.name}</h3>
      <div className="management-detail-meta"><span className="management-origin-tag" data-origin={selected.classification || 'unknown'}>{label(selected)}</span><span>{number(selected.rows)} {t('rows')} · {number(selected.column_count)} {t('columns')}</span></div>
      <div className="button-row management-next-actions">
        <button type="button" className="button primary" disabled={busy} onClick={() => onExplore(selected.id)}>{t('데이터 탐색')}<ArrowRight size={15} aria-hidden="true"/></button>
        <button type="button" className="button" disabled={busy} onClick={() => onSummarize(selected.id)}><Calculator size={15} aria-hidden="true"/>{t('Summarize this dataset')}</button>
        {(selected.lineage?.operation==='preparation'||!!(currentDataset&&'preparation' in currentDataset&&currentDataset.preparation))&&<button type="button" className="button" disabled={busy} onClick={()=>onPrepare(selected.id,true)}><Workflow size={15} aria-hidden="true"/>{t('Edit preprocessing workflow')}</button>}
        <button type="button" className="button" disabled={busy} onClick={() => onPrepare(selected.id)}><Workflow size={15} aria-hidden="true"/>{t('Use in preprocessing')}</button>
      </div>
      {selected.classification==='derived'&&!selected.managed_source&&<RenewablePreparation key={selected.id} datasetId={selected.id} onCreated={refreshDatasets}/>}
      {selected.managed_source&&<div className="management-refresh"><p className="small-note" role="status">{sourceStatus(selected.managed_source)}</p><details><summary>{t('Refresh status and history')}</summary><ManagedSourcePanel key={selected.id} source={selected.managed_source} onUpdated={refreshDatasets}/></details></div>}
      {selected.managed_source?.schema_change&&<SourceSchemaChange id={selected.managed_source.id} change={selected.managed_source.schema_change}/>}
      <DatasetQualitySummary quality={currentDataset?.quality} datasets={datasets}/>
      {(selected.classification!=='source'||selected.lineage?.status!=='complete'||!!selected.lineage?.parents.length)&&<><h4>{t('Created from')}</h4>{selected.lineage?.operation && <p>{t('Operation')}: {t(selected.lineage.operation === 'preparation' ? 'Data preprocessing' : selected.lineage.operation === 'join' ? 'Join' : selected.lineage.operation === 'model' ? 'Analysis model' : 'Pivot')}</p>}
      {!!selected.lineage?.parents.length && <ul>{selected.lineage.parents.map(parent => <li key={parent.id}><button className="text-button" disabled={busy} onClick={() => onSelect(parent.id)}>{parent.name}</button></li>)}</ul>}
      {selected.lineage?.status !== 'complete' ? <p className="small-note">{t('Some lineage information is unavailable. This does not mean the dataset has no dependencies.')}</p> : !selected.lineage.parents.length && <p className="small-note">{t('No recorded parents.')}</p>}</>}
      {isManagedOriginal(selected) ? <div className="management-source-actions"><p className="small-note">{t('Create a corrected dataset without changing this source.')}</p><div className="button-row"><button ref={correctionOpener} className="button" disabled={busy || !!correctionTarget || !currentDataset} onClick={() => { setCreated(null); setCorrectionTarget(currentDataset); }}>{t('Create corrected dataset')}</button>{canDelete && <button className="button danger" disabled={busy} onClick={() => onDelete(selected)}>{t('Delete source')}</button>}</div></div> : <p className="small-note">{t(selected.classification === 'derived' ? 'Derived datasets are read-only here. Inspect their parents or use them as input to another operation.' : 'Source editing is unavailable until its origin is known.')}</p>}
      <details className="management-technical"><summary>{t('Technical details')}</summary><p className="management-identity">{t('Dataset ID')}: {selected.id}</p>{selected.managed_source&&<p className="management-identity">{t('Online source version')}: {selected.managed_source.current_version_id||t('Unavailable')}</p>}</details>
      </> : <p>{t('Select a dataset to inspect its source and lineage.')}</p>}
    </section></div>}
    {correctionTarget && <section className="panel management-correction"><h3 tabIndex={-1} ref={correctionHeading}>{t('Create corrected dataset')} · {correctionTarget.name}</h3><p>{t('The original dataset stays unchanged. This operation keeps the source shown here even if you browse another dataset.')}</p><TypeCorrection key={correctionTarget.id} dataset={correctionTarget} onCreated={async value => { await onCreated(value); setCreated({name: value.name, parent: correctionTarget.name}); setCorrectionTarget(null); restoreFocus(true); }} /><button className="text-button" onClick={() => { setCorrectionTarget(null); restoreFocus(); }}>{t('Close correction tools')}</button></section>}
  </div>;
}
