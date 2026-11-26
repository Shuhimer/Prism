import {SourceTypeIcon,sourceTypeLabels} from './features/connections/SourceTypeIcon';
import {modelingProblem} from './features/modeling/validation';
import {HelpTip} from './features/inputs/HelpTip';
import {SqlDatasetForm,type SqlPreview} from './features/connections/SqlDatasetForm';
import { JobDetails } from './JobDetails';
import { t, tr, tx } from './i18n';
import { formatDate } from './preferences';
import { jobStatusLabel,jobKindLabel,datasetKindLabel } from './uiLabels';
import { DataPreparation } from './DataPreparation';
import { ManagedSourcePanel } from './ManagedSourcePanel';
import { unpublishedSources } from './features/datasets/managementModel';
import type { ManagedSource } from './managedSources';
import { useDatasetVersion } from './DatasetVersions';
import { FeatureSelector } from './FeatureSelector';
import { uuid } from './types';
import { DatasetTable } from './features/tables/DatasetTable';
import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Database, Filter, GitMerge, Layers3, LoaderCircle, Plus, RefreshCw, Table2, Trash2, Plug, FolderInput } from 'lucide-react';
import { api, number, post, waitJob } from './api';
import { Empty, SelectField, Table } from './components';
import { ModelLibrary } from './ModelLibrary';
import { Operations } from './Operations';
import type { CrossFilter, Dataset, DatasetInfo, Job } from './types';

type ConnectorInfo = { revision?:number; capabilities?:{default_timeout_seconds?:number;read_mode:string;refresh:string;cancellation:string;source_as_of:string;remote_deployment_verified:boolean}; name: string; kind: 'postgres' | 'mysql' | 'mariadb' | 'oracle' | 'sqlserver' | 'sqlite' | 'duckdb' | 'clickhouse' | 'trino' | 'snowflake' | 's3' | 'gcs' | 'azure' | 'https' | 'sftp' | 'jdbc' | 'iceberg' | 'delta' | 'bigquery' | 'athena' | 'rest'; tables?: string[] };
type FilterInput = { id: string; column: string; operator: 'in' | 'range'; values: string; lower: string; upper: string };
const lines = (text: string) => text.split(/\r?\n/).map(value => value.trim()).filter(Boolean);

export function Modeler({ initialColumn, recipeToEdit, clearRecipeToEdit, datasets, selectedId, onCreated, onAnalyze, refreshDatasets, shared = false, purpose = 'preparation', onSource, onConnections }: { initialColumn?:string;recipeToEdit?:string; clearRecipeToEdit?:()=>void; onSource?:(id:string)=>void; onConnections?: () => void; onAnalyze?:(dataset:Dataset)=>void; purpose?: 'sources' | 'preparation'; shared?: boolean; datasets: DatasetInfo[]; selectedId: string; onCreated: (dataset: Dataset) => Promise<void>; refreshDatasets: () => Promise<void> }) {
  const [tab, setTab] = useState<'prepare' | 'join' | 'pivot' | 'import' | 'connect'>(purpose === 'sources' ? 'connect' : 'prepare');
  const [connectorKind, setConnectorKind] = useState<ConnectorInfo['kind']>('postgres');
  const [sourceId, setSourceId] = useState(selectedId || datasets[0]?.id || '');
  const [rightId, setRightId] = useState(datasets.find(item => item.id !== selectedId)?.id || '');
  const [left, setLeft] = useState<Dataset | null>(null);
  const sourceVersion = useDatasetVersion(sourceId);
  const rightVersion = useDatasetVersion(rightId);
  const [right, setRight] = useState<Dataset | null>(null);
  const [keys, setKeys] = useState([{ left: '', right: '' }]);
  const [how, setHow] = useState('left');
  const [relationship, setRelationship] = useState('many_to_one');
  const [name, setName] = useState(t(purpose === 'sources' ? "New dataset" : "새 데이터 모델"));
  const [rowKeys, setRowKeys] = useState<string[]>([]);
  const [pivotColumn, setPivotColumn] = useState('');
  const [measure, setMeasure] = useState('');
  const [aggregation, setAggregation] = useState('sum');
  const [pivotValues, setPivotValues] = useState('');
  const [filters, setFilters] = useState<FilterInput[]>([]);
  const [registrations, setRegistrations] = useState<ManagedSource[]>([]);
  const [registrationId, setRegistrationId] = useState('');
  const [registrationError, setRegistrationError] = useState('');
  const loadRegistrations = async () => {
    if (purpose !== 'sources') return;
    try { setRegistrations(await api<ManagedSource[]>('/managed-sources')); setRegistrationError(''); }
    catch (reason) { setRegistrationError(reason instanceof Error ? reason.message : String(reason)); }
  };
  useEffect(() => {
    if (purpose !== 'sources') return;
    const controller = new AbortController();
    api<ManagedSource[]>('/managed-sources', { signal: controller.signal }).then(items => { if (!controller.signal.aborted) setRegistrations(items); }).catch(reason => { if (!controller.signal.aborted) setRegistrationError(reason.message); });
    return () => controller.abort();
  }, [purpose]);
  const pendingRegistrations = unpublishedSources(registrations, datasets);
  const pendingRegistration = pendingRegistrations.find(item => item.id === registrationId) || pendingRegistrations[0];
  const [connectors, setConnectors] = useState<ConnectorInfo[]>([]);
  const [connectorsLoading, setConnectorsLoading] = useState(purpose === 'sources');
  const [connectorsFailed, setConnectorsFailed] = useState(false);
  const [connectorReload, setConnectorReload] = useState(0);
  const [connectorTimeoutInput, setConnectorTimeoutInput] = useState('');
  const [connection, setConnection] = useState('');
  const [table, setTable] = useState('');
  const [objectKey, setObjectKey] = useState('');
  useEffect(() => {
    if (purpose !== 'sources') return;
    const controller = new AbortController(); setConnectorsLoading(true); setConnectorsFailed(false);
    api<ConnectorInfo[]>('/connectors', { signal: controller.signal }).then(value => {
      if (!controller.signal.aborted) { setConnectors(value); if (value.length && !value.some(item => item.kind === connectorKind)) setConnectorKind(value[0].kind); }
    }).catch(() => { if (!controller.signal.aborted) setConnectorsFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setConnectorsLoading(false); });
    return () => controller.abort();
  }, [purpose, connectorReload]);
  useEffect(()=>{const refresh=()=>setConnectorReload(value=>value+1);window.addEventListener('prism:connections-changed',refresh);return()=>window.removeEventListener('prism:connections-changed',refresh);},[]);
  const chosen = connectors.find(item => item.name === connection && item.kind === connectorKind);
  const connectorTimeoutDefault = chosen?.capabilities?.default_timeout_seconds ?? 60;
  const connectorTimeout = connectorTimeoutInput.trim() ? Number(connectorTimeoutInput) : connectorTimeoutDefault;
  const [importPath, setImportPath] = useState('');
  const sqlConnection=!!chosen && !['s3','gcs','azure','https','sftp','iceberg','delta','bigquery','athena','rest'].includes(chosen.kind);
  const [queryPreview,setQueryPreview]=useState<SqlPreview|null>(null);
  const [result, setResult] = useState<Dataset | null>(null);
  const [inspectingJob,setInspectingJob]=useState<string|null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const pending = useRef<AbortController | null>(null);
  const submitting=useRef(false);
  const loadedSource = useRef('');
  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => {
    if (purpose === 'sources') return;
    const controller = new AbortController();
    const changed = loadedSource.current !== sourceId;
    if (changed) { setLeft(null); setFilters([]); setRowKeys([]); setResult(null); }
    if (sourceId) api<Dataset>(`/datasets/${sourceId}`, { signal: controller.signal }).then(value => {
      if (controller.signal.aborted) return;
      setLeft(value); loadedSource.current = sourceId;
      if (!changed) return;
      const key = value.columns.find(col => /^(metric|variable|measure|항목)$/i.test(col.name))?.name || value.columns.find(col => !col.numeric)?.name || value.columns[0]?.name || '';
      setPivotColumn(key); setMeasure(value.columns.find(col => /^(value|amount|값)$/i.test(col.name) && col.numeric)?.name || value.columns.find(col => col.numeric)?.name || '');
      setRowKeys(value.columns.filter(col => !col.numeric && col.name !== key).slice(0, 1).map(col => col.name));
    }).catch(error => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [sourceId, sourceVersion, purpose]);
  useEffect(() => {
    const controller = new AbortController(); setRight(null);
    if (rightId && tab === 'join') api<Dataset>(`/datasets/${rightId}`, { signal: controller.signal }).then(value => { if (!controller.signal.aborted) setRight(value); }).catch(error => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [rightId, rightVersion, tab]);
  const commonPair = useRef('');
  useEffect(() => {
    if (left && right && commonPair.current !== `${left.id}:${right.id}`) {
      commonPair.current = `${left.id}:${right.id}`;
      const common = left.columns.find(col => right.columns.some(item => item.name === col.name));
      setKeys([{ left: common?.name || left.columns[0]?.name || '', right: common?.name || right.columns[0]?.name || '' }]);
    }
  }, [left, right]);
  const visibleJobs = purpose === 'sources' ? jobs.filter(job => ['upload', 'import', 'managed_refresh'].includes(job.kind) || job.kind.startsWith('connector_')) : jobs;
  const jobsRequest=useRef<AbortController|null>(null);
  async function refreshJobs(){
    const request=new AbortController();jobsRequest.current?.abort();jobsRequest.current=request;
    try{const values=await api<Job[]>('/jobs',{signal:request.signal});if(!request.signal.aborted&&jobsRequest.current===request)setJobs(values);}
    catch(error){if(!request.signal.aborted&&jobsRequest.current===request)setError((error as Error).message);}
  }
  useEffect(() => { void refreshJobs();return()=>jobsRequest.current?.abort(); }, []);
  const options = datasets.map(item => ({ value: item.id, label: tr`${item.name} · ${number(item.rows)}행` }));
  const columns = (dataset: Dataset | null) => (dataset?.columns || []).map(col => ({ value: col.name, label: `${col.numeric ? '# ' : 'Aa '}${col.name} · ${col.dtype}` }));
  const problem=modelingProblem({tab,name,sourceId,rightId,left,right,keys,rowKeys,pivotColumn,measure,aggregation,pivotValues,filters});
  const configuration=JSON.stringify([tab,name,sourceId,rightId,keys,how,relationship,rowKeys,pivotColumn,measure,aggregation,pivotValues,filters,connection,table,objectKey,importPath]);
  useEffect(()=>{if(!busy){setResult(null);setError('');}},[configuration]);
  async function submit() {
    if(submitting.current||busy||problem)return;submitting.current=true;
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    setBusy(true); setError(''); setResult(null);
    let datasetRefreshAttempted = false;
    try {
      let endpoint = ''; let body: unknown;
      if (tab === 'join') {
        if (!sourceId || !rightId || keys.some(key => !key.left || !key.right)) throw new Error(t("두 데이터셋과 연결 키를 선택해 주세요."));
        endpoint = '/datasets/join?background=true'; body = { name, left_id: sourceId, right_id: rightId, how, relationship, keys };
      } else if (tab === 'pivot') {
        if (!sourceId || !rowKeys.length || !pivotColumn || !measure) throw new Error(t("행 기준, 피벗 열, 집계할 값 컬럼을 선택해 주세요."));
        const conditions: CrossFilter[] = filters.map(filter => {
          if (!filter.column) throw new Error(t("필터 컬럼을 선택해 주세요."));
          if (filter.operator === 'in') {
            const values = lines(filter.values); if (!values.length) throw new Error(t("필터 값을 한 줄에 하나씩 입력해 주세요."));
            return { column: filter.column, operator: 'in', values };
          }
          const lower = filter.lower === '' ? undefined : Number(filter.lower), upper = filter.upper === '' ? undefined : Number(filter.upper);
          if ((lower === undefined && upper === undefined) || (lower !== undefined && !Number.isFinite(lower)) || (upper !== undefined && !Number.isFinite(upper))) throw new Error(t("유효한 숫자 범위를 입력해 주세요."));
          return { column: filter.column, operator: 'range', lower, upper };
        });
        endpoint = `/datasets/${sourceId}/pivot?background=true`; body = { name, rows: rowKeys, column: pivotColumn, value: measure, aggregation, values: lines(pivotValues), filters: conditions };
      } else if (tab === 'connect') {
        if (!chosen) throw new Error(t("등록된 연결을 선택해 주세요."));
        if (!['s3','gcs','azure','https','sftp'].includes(connectorKind)) { if (!table) throw new Error(t("허용된 테이블을 선택해 주세요.")); endpoint=connectorKind === 'postgres' ? '/connectors/postgres' : connectorKind === 'jdbc' ? '/connectors/jdbc' : ['iceberg','delta','bigquery','athena','rest'].includes(connectorKind) ? '/connectors/table' : '/connectors/sql'; body={ connection, table, name, timeout_seconds:connectorTimeout }; }
        else { if (!objectKey.trim()) throw new Error(t("객체 키를 입력해 주세요.")); endpoint=connectorKind === 's3' ? '/connectors/s3' : '/connectors/object'; body={ connection, key:objectKey.trim(), name, timeout_seconds:connectorTimeout }; }
      } else {
        if (!importPath.trim()) throw new Error(t("서버 파일 가져오기 경로를 입력해 주세요."));
        endpoint = '/imports'; body = { path: importPath.trim(), name };
      }
      const initial = await api<Job>(endpoint, { ...post(body), signal: controller.signal });
      const job = await waitJob(initial, value => setStatus(value.status === 'queued' ? t("서버 작업 대기 중…") : t("서버에서 처리 중… 이 화면을 떠나도 작업은 계속됩니다.")), controller.signal);
      if (controller.signal.aborted || !job.result?.dataset_id) return;
      const dataset = await api<Dataset>(`/datasets/${job.result.dataset_id}`, { signal: controller.signal });
      if(controller.signal.aborted)return;setResult(dataset);
      datasetRefreshAttempted = true;
      const refreshed=await Promise.allSettled([refreshJobs(),refreshDatasets()]);
      if(!controller.signal.aborted&&refreshed.some(value=>value.status==='rejected'))setError(t('Dataset created. Refresh the dataset list to see it.'));
    } catch (error) { if (!controller.signal.aborted) setError(error instanceof Error ? error.message : t("모델 생성 실패")); }
    finally { if(pending.current===controller)submitting.current=false;if (!controller.signal.aborted) { setBusy(false); if (!datasetRefreshAttempted) void refreshDatasets().catch(() => {}); void loadRegistrations(); } }
  }
  return <div className="modeler"><section className="panel"><div className="section-heading"><div><Layers3 size={18} /><h2>{t(purpose === 'sources' ? "Add data sources" : "Transformation method")}</h2><span className="badge neutral">{t(purpose === 'sources' ? "Import · Connect" : "Prepare · Join · Pivot")}</span></div><div className="segmented">{([['prepare', t("전처리")], ['join', t("결합 (Join)")], ['pivot', t("가상 피벗")], ['connect', t("데이터 연결")], ['import', t("Advanced file import")]] as const).filter(([value]) => purpose === 'sources' ? ['import', 'connect'].includes(value) : ['prepare', 'join', 'pivot'].includes(value)).map(([value, label]) => <button key={value} disabled={busy} className={tab === value ? 'active' : ''} onClick={() => { setTab(value); setConnection(''); setTable(''); setError(''); setResult(null); }}>{value==='connect'?<Plug size={16} aria-hidden="true"/>:value==='import'?<FolderInput size={16} aria-hidden="true"/>:null}{label}</button>)}</div></div>
    {tab === 'prepare' ? <DataPreparation initialColumn={initialColumn} onAnalyze={onAnalyze} recipeToEdit={recipeToEdit} clearRecipeToEdit={clearRecipeToEdit} onSource={onSource} datasets={datasets} selectedId={selectedId} onCreated={onCreated} refreshDatasets={refreshDatasets} /> : <div className="modeler-body"><div className="modeler-settings"><label className="field"><span>{t("결과 데이터셋 이름")}</span><input value={name} onChange={event => setName(event.target.value)} maxLength={120} disabled={busy} /></label>
      {['join','pivot'].includes(tab) && <SelectField label={tab === 'join' ? t("왼쪽 데이터셋") : t("원본 데이터셋 (long / unpivot)")} value={sourceId} onChange={setSourceId} options={options} disabled={busy} />}
      {tab === 'join' && <><SelectField label={t("오른쪽 데이터셋")} value={rightId} onChange={setRightId} options={options} disabled={busy} /><div className="modeler-key-label"><span>{t("연결 키 · 복합 키 지원")}</span><button className="text-button" disabled={busy || keys.length >= 8} onClick={() => setKeys([...keys, { left: '', right: '' }])}><Plus size={13} />{t("키 추가")}</button></div>{keys.map((key, index) => <div className="join-key" key={index}><SelectField label={tr`왼쪽 키 ${index + 1}`} value={key.left} onChange={value => setKeys(keys.map((key, i) => i === index ? { ...key, left: value } : key))} options={columns(left)} disabled={busy} /><GitMerge size={16} /><SelectField label={tr`오른쪽 키 ${index + 1}`} value={key.right} onChange={value => setKeys(keys.map((key, i) => i === index ? { ...key, right: value } : key))} options={columns(right)} disabled={busy} />{keys.length > 1 && <button className="icon-button" disabled={busy} aria-label={tr`연결 키 ${index + 1} 삭제`} onClick={() => setKeys(keys.filter((_, i) => i !== index))}><Trash2 size={14} /></button>}</div>)}<div className="modeler-grid"><SelectField label={t("Join 방식")} value={how} onChange={setHow} options={[['left', t("LEFT · 왼쪽 유지")], ['inner', t("INNER · 일치 행")], ['right', t("RIGHT · 오른쪽 유지")], ['full', t("FULL · 전체 유지")]].map(([value, label]) => ({ value, label }))} disabled={busy} /><SelectField label={t("키 관계 검사")} value={relationship} onChange={setRelationship} options={[['many_to_one', t("다대일 (권장)")], ['one_to_one', t("일대일")], ['one_to_many', t("일대다")], ['many_to_many', t("다대다 · 행 증가 허용")]].map(([value, label]) => ({ value, label }))} disabled={busy} /></div><div className="context-help">{t('Join behavior')}<HelpTip label={t('Join behavior')}>{t('갱신 가능한 원본은 생성 시점 버전에 고정됩니다. Join은 원본 갱신을 자동 반영하지 않습니다. 중복된 키를 검사해 의도하지 않은 행 증가를 막습니다. 이름이 겹치는 오른쪽 열에는 right__ 접두어를 붙입니다. NULL 키는 서로 연결하지 않습니다.')}</HelpTip></div></>}
      {tab === 'pivot' && <><div className="modeler-grid"><SelectField label={t("피벗 열 (측정 항목 이름)")} value={pivotColumn} onChange={value => { setPivotColumn(value); setRowKeys(rowKeys.filter(key => key !== value)); }} options={columns(left)} disabled={busy} /><SelectField label={t("집계할 값 열")} value={measure} onChange={setMeasure} options={columns(left).filter(col => aggregation === 'count' || left?.columns.find(item => item.name === col.value)?.numeric)} disabled={busy} /></div><span className="config-label">{t("행 기준 · 최대 8개")}</span><FeatureSelector key={left?.id} label={t("피벗 행 기준")} options={(left?.columns || []).filter(col => col.name !== pivotColumn).map(col => col.name)} value={rowKeys} onChange={setRowKeys} limit={8} disabled={busy} /><div className="modeler-grid"><SelectField label={t("집계 방식")} value={aggregation} onChange={setAggregation} options={[['sum', t("합계")], ['mean', t("평균")], ['count', t("유효값 개수")], ['median', t("중앙값")], ['min', t("최소")], ['max', t("최대")]].map(([value, label]) => ({ value, label }))} disabled={busy} /><label className="field"><span>{t("피벗 값 · 한 줄에 하나 (최대 50개)")}</span><textarea value={pivotValues} onChange={event => setPivotValues(event.target.value)} placeholder={t("비우면 자동 탐색\n예: sales\ncost")} disabled={busy} /></label></div><div className="modeler-key-label"><span><Filter size={13} /> {t("집계 전 필터")}</span><button className="text-button" disabled={busy || filters.length >= 10} onClick={() => setFilters([...filters, { id: uuid(), column: '', operator: 'in', values: '', lower: '', upper: '' }])}><Plus size={13} />{t("필터 추가")}</button></div>{filters.map((filter, index) => { const change = (value: Partial<FilterInput>) => setFilters(filters.map(item => item.id === filter.id ? { ...item, ...value } : item)); return <div className="pivot-filter" key={filter.id}><div className="modeler-grid"><SelectField label={tr`필터 ${index + 1} 열`} value={filter.column} onChange={column => change({ column })} options={columns(left)} disabled={busy} /><SelectField label={tr`필터 ${index + 1} 조건`} value={filter.operator} onChange={operator => change({ operator: operator as 'in' | 'range' })} options={[{ value: 'in', label: t("항목 포함 · OR") }, { value: 'range', label: t("수치 범위") }]} disabled={busy} /></div>{filter.operator === 'in' ? <label className="field"><span>{t("선택 값 · 한 줄에 하나")}</span><textarea value={filter.values} onChange={event => change({ values: event.target.value })} disabled={busy} /></label> : <div className="modeler-grid"><label className="field"><span>{t("최솟값 (포함)")}</span><input type="number" value={filter.lower} onChange={event => change({ lower: event.target.value })} disabled={busy} /></label><label className="field"><span>{t("최댓값 (포함)")}</span><input type="number" value={filter.upper} onChange={event => change({ upper: event.target.value })} disabled={busy} /></label></div>}<button className="text-button" disabled={busy} onClick={() => setFilters(filters.filter(item => item.id !== filter.id))}><Trash2 size={12} />{t("필터 삭제")}</button></div>; })}<div className="tip"><Table2 size={17} /><p>{t("갱신 가능한 원본은 생성 시점 버전에 고정되며 이후 원본 갱신을 자동 반영하지 않습니다. 원본 long 데이터를 필터링한 뒤 행 기준별로 집계합니다. 가상 피벗 결과를 차트와 대시보드의 일반 데이터셋처럼 사용할 수 있습니다. 원본 전체를 브라우저로 보내지 않습니다.")}</p></div></>}
      {tab === 'connect' && <>{connectorsLoading?<p role="status">{t('Loading registered connections…')}</p>:connectorsFailed?<button className="button" onClick={()=>setConnectorReload(value=>value+1)}>{t('Retry loading connections')}</button>:!connectors.length&&<div>
        <p className="small-note">{t('An administrator can register database and storage connections in Settings → Data connections.')}</p>
        {onConnections&&<button type="button" className="button" onClick={onConnections}>{t('Manage connections')}</button>}
      </div>}
      <SelectField searchable label={t('등록된 연결')} value={connection} onChange={value=>{
        const item=connectors.find(connector=>connector.name===value);
        setConnection(value);
        if(item)setConnectorKind(item.kind);
        setTable(item?.kind==='rest' && item.tables?.length===1 ? item.tables[0] : '');
        setObjectKey('');
        setQueryPreview(null);
        setConnectorTimeoutInput('');
      }} options={connectors.map(item=>({value:item.name,label:`${item.name} · ${sourceTypeLabels[item.kind]||item.kind.toUpperCase()}`,leadingIcon:<SourceTypeIcon kind={item.kind}/>}))} empty={t('연결을 선택하세요')} disabled={busy}/>
      {chosen&&<><label className="field"><span>{t('Timeout (seconds)')}</span><input type="number" min="1" max="3600" placeholder={String(connectorTimeoutDefault)} value={connectorTimeoutInput} onChange={e=>setConnectorTimeoutInput(e.target.value)} disabled={busy}/></label>{sqlConnection?<SqlDatasetForm onBusyChange={setBusy} key={`${chosen.name}:${chosen.revision??0}`} connection={chosen.name} connectionRevision={chosen.revision} kind={chosen.kind} tables={chosen.tables||[]} name={name} timeout={connectorTimeout} onPreview={value=>{setQueryPreview(value);if(value)setResult(null);}} onCreated={async data=>{setResult(data);setQueryPreview(null);await Promise.all([refreshJobs(),refreshDatasets(),loadRegistrations()]);}}/>:!['s3','gcs','azure','https','sftp'].includes(connectorKind)?<><p className="small-note">{t(connectorKind==='rest'?'Select an allowed API resource, then import it to create a dataset. The rows appear after import; there is no live API preview here.':'Select an allowed table, then import it to inspect the resulting dataset.')}</p><SelectField searchable label={t(connectorKind==='rest'?'API resource':'허용된 테이블')} value={table} onChange={setTable} options={(chosen.tables||[]).map(value=>({value,label:value}))} disabled={busy}/>{!chosen.tables?.length&&<p role="status" className="small-note">{t('No resources are allowed for this connection. Ask an administrator to configure them in Settings → Data connections.')}</p>}</>:<label className="field"><span>{t('객체 키 (허용된 prefix 기준 상대 경로)')}</span><input value={objectKey} onChange={e=>setObjectKey(e.target.value)} placeholder="sales/2026/facts.parquet" disabled={busy}/></label>}</>}</>}
      {tab === 'import' && <><label className="field"><span>{t("서버 파일 가져오기 경로 (상대 경로)")}</span><input value={importPath} onChange={event => setImportPath(event.target.value)} placeholder={t("sales/2026 또는 facts.parquet")} disabled={busy} /></label><div className="tip"><Database size={17} /><p>{shared ? t("워크스페이스의 S3 inbox에 배치한 CSV·JSON·Parquet·Excel 단일 파일의 상대 경로를 지정하세요. 대용량 파일은 브라우저 업로드보다 이 방식을 권장합니다.") : t("관리된 가져오기 디렉터리의 CSV·JSON·Parquet·Excel 파일, 또는 분할 Parquet 디렉터리를 지정하세요. Hive 파티션 컬럼을 함께 가져옵니다. 대용량 파일은 브라우저 업로드보다 서버 파일 가져오기를 권장합니다. Parquet는 복사 없이 등록하며, 원본 파일이 변경되면 다시 등록해야 합니다.")}</p></div></>}
      {problem&&['join','pivot'].includes(tab)&&<p role="status" className="small-note">{t(problem)}</p>}{error && <p className="modeler-error" role="alert">{error}</p>}{busy && !(tab==='connect'&&sqlConnection) && <p className="modeler-progress" role="status"><LoaderCircle size={15} className="spin" />{status || t("서버 작업을 시작하고 있습니다…")}</p>}{!(tab==='connect'&&sqlConnection)&&<button className="button primary full" onClick={submit} disabled={busy || !!problem || !name.trim() || (tab === 'connect' && (!chosen || connectorsLoading || connectorsFailed || !Number.isInteger(connectorTimeout) || connectorTimeout<1 || connectorTimeout>3600 || (['s3','gcs','azure','https','sftp'].includes(connectorKind)?!objectKey.trim():!table)))}>{busy ? <LoaderCircle className="spin" size={16} /> : <Plus size={16} />}{tab === 'join' ? t("가상 Join 생성") : tab === 'pivot' ? t("가상 피벗 생성") : tab === 'connect' ? t("연결 데이터 가져오기") : t("서버 파일 가져오기")}</button>}
    </div><div className="modeler-preview">{tab==='connect'&&queryPreview?<><h2>{t('SQL preview')}</h2><p className="small-note">{queryPreview.executed_at} · {queryPreview.timezone} · {queryPreview.truncated?t('First 100 rows'):queryPreview.rows.length}</p><div className="sql-preview-bindings">{Object.entries(queryPreview.parameters).map(([key,value])=><code key={key}>:{key} = {String(value)}</code>)}</div><Table columns={queryPreview.columns} rows={queryPreview.rows} columnTypes={Object.fromEntries((queryPreview.schema||[]).filter(column=>column.dtype).map(column=>[column.name,column.dtype!]))}/></>:result ? <><span className="badge">{tx("생성 완료 · {0}",[datasetKindLabel[result.kind||'file']||t("데이터셋")])}</span><h2>{result.name}</h2><p>{tx("{0}행 · {1}개 컬럼 · 화면 영역 조회",[number(result.rows),result.columns.length])}</p><DatasetTable key={result.id} dataset={result} />{onAnalyze&&(tab==='join'||tab==='pivot')&&<button type="button" className="button" onClick={()=>onAnalyze(result)}>{t('Analyze this dataset')}</button>}<button className="button primary" onClick={() => onCreated(result)}>{t(purpose === 'sources' ? "Inspect created dataset" : "차트 빌더에서 열기")}<ArrowRight size={15} /></button></> : <Empty title={tab === 'join' ? t("데이터를 연결해 새로운 관점을 만드세요") : tab === 'pivot' ? t("필터 기반의 가상 집계 테이블") : tab === 'connect' ? t(sqlConnection?"Test your query to preview results":"Import data to inspect the result") : t("서버의 데이터 파일을 가져오세요")}>{t("데이터를 선택하고 설정한 뒤 결과를 확인하세요. 미리보기에는 일부 행과 컬럼을 표시합니다.")}</Empty>}</div></div>}</section>
    {purpose === 'sources' && <details className="panel managed-source"><summary>{t('Source registrations awaiting first dataset')} · {pendingRegistrations.length}</summary><button className="text-button" onClick={() => void loadRegistrations()}>{t('새로고침')}</button>{registrationError && <p role="alert">{registrationError}</p>}{pendingRegistration ? <><SelectField label={t('Source registration')} value={pendingRegistration.id} onChange={setRegistrationId} options={pendingRegistrations.map(item => ({ value: item.id, label: `${item.name} · ${jobStatusLabel[item.status] || item.status}` }))} /><ManagedSourcePanel source={pendingRegistration} onUpdated={async () => { await loadRegistrations(); await refreshDatasets(); }} /></> : <p className="small-note">{t('No source registrations awaiting a dataset.')}</p>}</details>}
    {purpose === 'preparation' && <><ModelLibrary datasets={datasets} selectedId={selectedId} open={onCreated} />{shared && <Operations />}</>}
    {inspectingJob&&<JobDetails id={inspectingJob} close={()=>setInspectingJob(null)} openDataset={onCreated}/>}
    <section className="panel modeler-jobs"><div className="section-heading"><div><h2>{t("최근 서버 작업")}</h2><span className="muted">{t("이 화면을 떠나도 작업은 계속됩니다.")}</span></div><button className="text-button" onClick={refreshJobs}><RefreshCw size={13} />{t("새로고침")}</button></div>{visibleJobs.length === 0 ? <p className="small-note">{t("아직 작업이 없습니다.")}</p> : visibleJobs.map(job => <div className="job-row" key={job.id}><span>{jobKindLabel[job.kind]||t("데이터 작업")}</span><span className={`badge ${job.status === 'failed' ? 'warning' : ''}`}>{jobStatusLabel[job.status]||t("상태 확인 중")}</span><small>{formatDate(job.created_at)}</small><button className="text-button" onClick={()=>setInspectingJob(job.id)}>{t("Open job and result")}</button>{shared && ['queued', 'running'].includes(job.status) && <button className="text-button" onClick={async () => { try { await api(`/jobs/${job.id}/cancel`, { method: 'POST' }); await refreshJobs(); } catch (e) { setError(e instanceof Error ? e.message : t("작업 취소 실패")); } }}>{t("작업 취소")}</button>}{job.error && <span className="modeler-error">{job.error}</span>}{job.result?.dataset_id && <button className="text-button" onClick={async () => { try { await onCreated(await api<Dataset>(`/datasets/${job.result?.dataset_id}`)); } catch (error) { setError(error instanceof Error ? error.message : t("데이터 열기 실패")); } }}>{t("데이터 열기")}<ArrowRight size={12} /></button>}</div>)}</section>
  </div>;
}
