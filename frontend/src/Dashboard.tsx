import type {ChartDisplayScope,ChartPromptEvidence} from './features/ai/agentContext';
import {startVisiblePolling} from './lib/async/visiblePolling';
import {SharedRead} from './lib/async/sharedRead';
import {retainSnapshot} from './lib/async/retainSnapshot';
import {AnalysisDialog} from './features/analytics/AnalysisDialog';
import {dashboardChartQuery,interactiveChartFilters} from './features/dashboards/chartFilters';
import {ChartResultCache,chartResultCacheKey,completeRetryForKey,incrementRetryForKey,retryCountForKey,type ChartRetryState} from './features/charts/chartResultCache';
import {canAddWidget,canPlaceWidget} from './features/dashboards/widgetPolicy';
import {hasPointSample} from './features/charts/chartOptions';
import {chartComputation,chartQueryKey} from './features/charts/builderContract';
import {HelpTip} from './features/inputs/HelpTip';
import {MetricInformation} from './features/metrics/MetricInformation';
import {useReportView,ReportViewControls,ReportReadingView} from './features/dashboards/ReportView';
import {ReportDataStatus} from './features/dashboards/ReportDataStatus';
import { relationshipVersionKeys, relationshipRoutes, type RelationshipGraph, type RelatedFilter } from './features/relationships/model';
import { WidgetHeading } from './features/dashboards/WidgetHeading';
import {dashboardFilterTargets,indexFilterRoutes} from './features/dashboards/filterTargets';
import {FilterImpact} from './features/dashboards/FilterImpact';
import {widgetTitle} from './features/dashboards/WidgetGlyph';
import {DashboardEmptyState} from './features/dashboards/DashboardEmptyState';
import {DashboardToolbar} from './features/dashboards/DashboardToolbar';
import type {ReactNode} from 'react';
import {brushMode,brushSelection,densitySelectionForDisplay,selectionLabel,type BrushArea} from './features/charts/chartInteraction';
import {conditionLabel,removeSelectionCondition} from './features/dashboards/linkedFilterConditions';
import {recordFilterChange,stepFilterHistory,type FilterHistory} from './features/dashboards/filterUndo';
import {enabledFilterSelections,toggleFilterPause} from './features/dashboards/filterPause';
import {validDashboardSelections,type ActiveSelection} from './features/dashboards/activeSelections';
import { useLocale, t, tr } from './i18n';
import { formatDate } from './preferences';
import { DatasetVersions, useDatasetVersion } from './DatasetVersions';
import { useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ArrowUpRight, FileBarChart2, Filter, Link2, MousePointer2, Pencil, RotateCcw, Redo2, Scan, Trash2, X, Pause, Play } from 'lucide-react';
import {MarkdownView} from './components/MarkdownView';
import './canvas.css';
import { useDialogFocus } from './useDialogFocus';
import { boundedRect, canvasBounds, nextPlacement, placementSize, placementUnchanged, planShelfGrid, type GridPlacement } from './canvasLayout';
import { CanvasBoard, initialCanvasViewports } from './CanvasBoard';
import { Builder } from './Builder';
import { TableDialog, TableWidget } from './features/tables/DashboardTable';
import { ObjectShelf } from './ObjectShelf';
import { api, post } from './api';
import { ChartView,exportImage,type ChartInstance } from './features/charts/ChartViewLazy';
import { chartOption } from './features/charts/localizedChartOptions';
import { AgentDialog, AgentWidget } from './features/ai/AgentWidget';
import { AnalysisWidget } from './AnalysisWidget';
import { Empty, Loading } from './components';
import { initialChart, uuid } from './types';
import type { AnalysisRun, Board, ChartConfig, ChartResult, ChartSelection, CrossFilter, Dataset, DatasetInfo, Widget } from './types';

const sameSelection = (a: ChartSelection, b: ChartSelection) => JSON.stringify(a.conditions) === JSON.stringify(b.conditions);

type ChartOutcome={key:string;retry:number;data?:ChartResult;error?:string};

function ChartEmptyState({widget,linked,clearLinked}:{widget:Widget;linked:boolean;clearLinked:()=>void}) {
  const config=widget.config;
  const saved=!!(config.cross_filters?.length||config.related_filters?.length||(config.filter_column&&config.filter_value));
  // Public boards omit their saved conditions. Only describe filters visible to this viewer.
  const only=config.cross_filters?.length===1&&!config.related_filters?.length&&!config.filter_column?config.cross_filters[0]:null;
  const detail=only?.operator==='in'&&only.values?.length===1?only.column+' = '+String(only.values[0]):null;
  return <div className="linked-empty dashboard-chart-empty" role="status">
    <Filter size={22} aria-hidden="true"/><h3>{t('No matching rows')}</h3>
    {saved&&<p>{t('Saved chart filters apply.')}{detail&&<span className="empty-filter-value" title={detail}> {detail}</span>}</p>}
    {linked&&<button type="button" className="text-button" data-export-ignore="true" onClick={clearLinked}>{t('Clear linked selections for this chart')}</button>}
  </div>;
}

function WidgetCard({ relationVersionKey,cache,analysisReads,widget, onEdit, onRemove, linking, filters, relatedFilters, relationshipRevision, selected, onSelect, onClearLinked, editable, onAgent,onChart,onPromptEvidence,boardId,sharedRevision }: {
  boardId:string;sharedRevision?:number;onPromptEvidence?:(e:ChartPromptEvidence)=>void;relationVersionKey?:string;cache:ChartResultCache<ChartResult>;analysisReads:SharedRead<AnalysisRun>;onChart?:(chart:ChartInstance|null)=>void;onAgent?: () => void; editable: boolean; widget: Widget; onEdit: () => void; onRemove: () => void;
  onClearLinked:()=>void; linking: boolean; filters: CrossFilter[]; relatedFilters: RelatedFilter[]; relationshipRevision?:number; selected: ChartSelection | null; onSelect: (selection: ChartSelection | null, toggle?: boolean) => void;
}) {
  const dataVersion = useDatasetVersion(widget.datasetId);
  const versions=useContext(DatasetVersions);
  const [selectorOpen, setSelectorOpen] = useState(false);
  const [rangeSelection, setRangeSelection] = useState(false);
  const [brushNotice,setBrushNotice]=useState(false);
  const hasRequestedChart=useRef(false);
  const interactive=interactiveChartFilters(filters,relatedFilters,relationshipRevision);
  const {query,issue}=dashboardChartQuery(widget.config,interactive);
  const relatedVersion=query.related_filters.length?JSON.stringify([relationshipRevision,relationVersionKey??versions]):'';
  const interactiveKey=JSON.stringify(interactive);
  const computationKey=chartQueryKey(query);
  const computation=useMemo(()=>chartComputation(query),[computationKey]);
  const requestKey=JSON.stringify([widget.sharedBoardId,sharedRevision,widget.id,widget.kind,widget.datasetId,computationKey,relatedVersion,dataVersion,issue]);
  const [retryState,setRetryState]=useState<ChartRetryState>({key:'',count:0});
  const retry=retryCountForKey(retryState,requestKey);
  const retryChart=()=>setRetryState(current=>incrementRetryForKey(current,requestKey));
  const resultCacheKey=chartResultCacheKey(widget.id,requestKey);
  const cachedData=retry===0?cache.getForRequest(widget.id,requestKey):undefined;
  const [outcome,setOutcome]=useState<ChartOutcome>(()=>cachedData?{key:requestKey,retry,data:cachedData}:{key:'',retry:-1});
  const data=outcome.key===requestKey&&outcome.retry===retry?outcome.data||cachedData||null:cachedData||null;
  const otherLimit=data?.truncated&&!hasPointSample(data);
  const error=issue?t(issue):outcome.key===requestKey&&outcome.retry===retry?outcome.error||'':'';
  const cacheSourceKey=JSON.stringify([widget.datasetId,dataVersion,relationshipRevision,relationVersionKey??'',widget.sharedBoardId,sharedRevision]);
  const priorCacheSource=useRef(cacheSourceKey);
  useEffect(()=>{if(priorCacheSource.current!==cacheSourceKey){cache.deleteWidget(widget.id);priorCacheSource.current=cacheSourceKey;}},[cacheSourceKey,cache,widget.id]);
  useEffect(() => {
    if (widget.kind === 'analysis'||issue) return;
    const cached=!retry?cache.getForRequest(widget.id,requestKey):undefined;
    if(cached){cache.setCurrent(widget.id,requestKey,cached);setOutcome({key:requestKey,retry,data:cached});return;}
    const controller = new AbortController();
    setOutcome({key:requestKey,retry});
    const timer = setTimeout(() => {
      hasRequestedChart.current=true;
      const path=widget.sharedBoardId
        ? `/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/chart`
        : `/datasets/${widget.datasetId}/chart`;
      const body=widget.sharedBoardId?JSON.parse(interactiveKey):{...computation,prompt_evidence:true};
      void api<ChartResult>(path,{...post(body),signal:controller.signal}).then(value=>{
        if(controller.signal.aborted)return;
        cache.set(resultCacheKey,value);
        cache.setCurrent(widget.id,requestKey,value);
        setOutcome({key:requestKey,retry,data:value});
        if(retry>0)setRetryState(current=>completeRetryForKey(current,requestKey));
      }).catch(error=>{
        if(!controller.signal.aborted)setOutcome({key:requestKey,retry,error:error.message});
      });
    }, hasRequestedChart.current ? 150 : 0);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [requestKey,retry,cache,resultCacheKey]);
  const evidenceKey=JSON.stringify({board_id:boardId,widget_id:widget.id,dataset_id:widget.datasetId,scope:JSON.stringify({board_id:boardId,widget_id:widget.id,dataset_id:widget.datasetId,...interactive}),config:JSON.stringify(widget.config),state:error?'failed':data?'ready':'pending',receipt:data?.prompt_evidence} satisfies ChartPromptEvidence);
  useEffect(()=>{onPromptEvidence?.(JSON.parse(evidenceKey));},[evidenceKey,onPromptEvidence]);
  useEffect(() => { if (!linking) setRangeSelection(false); }, [linking]);
  const language=useLocale();
  const mode=data&&widget.kind!=='analysis'?brushMode(widget.config,data):null;
  const option = useMemo(() => {if(!data||data.empty)return null;const value=chartOption(widget.config,data,linking,true);if(linking&&widget.config.kind==='radar'&&value.radar)value.radar={...value.radar as object,triggerEvent:true};if(linking&&mode)value.brush=widget.config.kind==='geo'?{geoIndex:0,brushMode:'single',removeOnClick:false}:{xAxisIndex:widget.config.kind==='scatter_matrix'?'all':0,yAxisIndex:mode==='rect'?(widget.config.kind==='scatter_matrix'?'all':0):mode==='lineY'?0:'none',brushMode:'single',removeOnClick:false};return value;}, [data, widget.config.kind, widget.config.color, widget.config.presentation, widget.config.x, widget.config.y, widget.config.size, widget.config.group, widget.config.secondary_y, widget.config.lower, widget.config.upper, linking,language]);
  const scatter = widget.kind !== 'analysis' && ['scatter', 'bubble'].includes(widget.config.kind);
  const selections = data?.selections || [];
  const selectedIndex = selected ? selections.findIndex(item => sameSelection(item, selected)) : -1;
  const canSelect = linking && !scatter && selections.length > 0;
  function withConditionLabels(choice:ChartSelection|null):ChartSelection|null {
    return choice&&data?{...choice,condition_labels:choice.conditions.map(condition=>selectionLabel([condition],widget.config,data))}:choice;
  }
  function selectBrush(area:BrushArea|null) {
    const choice=area&&data?brushSelection(widget.config,data,area):null;
    setBrushNotice(!!area&&!choice);
    if(!area||choice)onSelect(withConditionLabels(choice),false);
  }
  return <section className={`panel dashboard-widget ${widget.wide ? 'wide' : ''} ${selected ? 'has-selection' : ''}`} data-widget-id={widget.id} aria-label={widget.config.title}>
    <WidgetHeading widget={widget}>{onAgent && <button className="icon-button" aria-label={tr`${widget.config.title} AI에게 질문`} title={t("이 차트에 질문")} onClick={onAgent}>✦</button>}
      {linking && mode && <button className={`icon-button ${rangeSelection ? 'range-active' : ''}`} onClick={() => setRangeSelection(!rangeSelection)} aria-pressed={rangeSelection} aria-label={t("Select chart range")} title={mode==='rect'?t("사각형을 드래그해 범위를 선택하세요"):t("Drag across the category or time axis to select a range.")}><Scan size={15} /></button>}
      {editable && <>{<button className="icon-button" onClick={onEdit} aria-label={t(widget.kind==='analysis'?'Edit saved analysis view':"차트 편집")}><Pencil size={14} /></button>}<button className="icon-button danger" onClick={onRemove} aria-label={t("차트 삭제")}><Trash2 size={14} /></button></>}
      {canSelect && <button className="icon-button" aria-label={t("항목 선택")} title={t("항목 선택")} aria-expanded={selectorOpen} onClick={()=>setSelectorOpen(value=>!value)}><MousePointer2 size={14}/></button>}
      {data?.metric && <MetricInformation metric={data.metric} title={widget.config.title}/>}
    </WidgetHeading>
    {widget.kind === 'analysis' ? <AnalysisWidget widget={widget} reads={analysisReads} /> : error ? <div className="inline-error" role="alert"><p>{error}</p>{!issue&&<button className="text-button" onClick={retryChart}>{t("다시 시도")}</button>}{editable && <button className="text-button" onClick={onEdit}>{t("차트 다시 설정")}<ArrowUpRight size={13} /></button>}</div> : data?.empty ? <ChartEmptyState widget={widget} linked={filters.length>0||relatedFilters.length>0} clearLinked={onClearLinked}/> : option ? <ChartView defer compact onReady={onChart} onParallelRange={linking&&widget.config.kind==='parallel'?(index,range)=>{const dimension=data?.dimensions?.[index];if(!dimension)return;const conditions=(selected?.conditions||[]).filter(c=>c.column!==dimension.name);if(range&&range.length===2&&range.every(Number.isFinite))conditions.push({column:dimension.name,operator:'range',lower:Math.min(...range),upper:Math.max(...range)});onSelect(withConditionLabels(conditions.length?{label:selectionLabel(conditions,widget.config,data!),conditions}:null),false);}:undefined} option={option} axisSelections={widget.config.kind==='radar'?selections:undefined} onSelect={linking ? choice => onSelect(withConditionLabels(choice)) : undefined} onBrushSelect={linking && mode ? selectBrush : undefined} brushType={mode||undefined} rangeSelection={rangeSelection} selection={data?densitySelectionForDisplay(widget.config,data,selected):selected} /> : <Loading />}
    {linking && brushNotice && <p role="status" className="small-note">{t('Choose a smaller range or a single item. Empty ranges, over 200 categories and disjoint time buckets cannot be combined into one filter.')}</p>}
    {linking && selected && !canSelect && <button className="text-button" onClick={()=>onSelect(null)}>{t('Clear chart selection')}</button>}
    {canSelect && selectorOpen && <label className="widget-selector" data-export-ignore="true"><MousePointer2 size={13} /><span>{widget.config.kind === 'radar' ? t("축 항목 선택") : t("항목 선택")}</span><select aria-label={tr`${widget.config.title} 연동 항목`} value={selected ? selectedIndex >= 0 ? String(selectedIndex) : 'active' : ''} onChange={event => onSelect(withConditionLabels(event.target.value === '' ? null : selections[+event.target.value]), false)}><option value="">{t("선택 없음 · 전체 항목")}</option>{selected && selectedIndex < 0 && <option value="active" disabled>{selected.label}</option>}{selections.map((choice, index) => <option key={index} value={index}>{choice.label}</option>)}</select>{selected && <button className="icon-button" aria-label={tr`${widget.config.title} 선택 해제`} onClick={() => onSelect(null)}><X size={13} /></button>}</label>}
    {(otherLimit || data?.basis?.sampled || selected || (filters.length > 0 || relatedFilters.length > 0) || widget.kind==='analysis') && <div className="widget-status" role="status">{data?.basis?.sampled && <span>{t("Sampled result")}</span>}{otherLimit && <span>{t("일부 결과 표시")}</span>}{widget.kind==='analysis' && <span title={t("저장된 실행 결과 · 연동 필터와 독립적")}>{t("Snapshot")}</span>}{widget.kind!=='analysis' && (selected ? <span>{t("선택 시작 차트")}</span> : (filters.length > 0 || relatedFilters.length > 0) ? <span>{t("연동 필터 적용")}</span> : null)}</div>}
  </section>;
}

function ChartDialog({ widget, board, save, close }: { widget: Widget; board: Board; save: (config: ChartConfig) => void; close: () => void }) {
  const dialog = useDialogFocus(close);
  const [actionsTarget,setActionsTarget]=useState<HTMLDivElement|null>(null);
  const [config, setConfig] = useState(widget.config);
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { const controller = new AbortController(); api<Dataset>(`/datasets/${widget.datasetId}`, { signal: controller.signal }).then(setDataset).catch(cause => { if (!controller.signal.aborted) setError(cause.message); }); return () => controller.abort(); }, [widget.datasetId]);
  return <div className="canvas-dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) close(); }}><div ref={dialog} tabIndex={-1} className="canvas-dialog chart-dialog" role="dialog" aria-modal="true" aria-label={t("차트 편집")}><div className="canvas-dialog-heading"><h2>{t("차트 바로 편집")}</h2><button className="icon-button" onClick={close} aria-label={t("닫기")}><X size={18} /></button></div><div className="chart-dialog-content">{error ? <p role="alert">{error}</p> : <Builder actionsTarget={actionsTarget} dataset={dataset} config={config} setConfig={setConfig} onSave={displayed => save(displayed ?? config)} boards={[board]} boardId={board.id} setBoardId={() => {}} editing onChart={() => {}} />}</div><div className="chart-dialog-footer" ref={setActionsTarget}/></div></div>;
}

function ContentDialog({ widget, save, close }: { widget: Widget; save: (content: string) => void; close: () => void }) {
  const dialog = useDialogFocus(close);
  const [content, setContent] = useState(widget.content || '');
  const [error, setError] = useState('');
  const image = widget.kind === 'image' || widget.kind === 'background';
  async function choose(file?: File) {
    if (!file) return;
    if (!['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes(file.type) || file.size > 512 * 1024) { setError(t("PNG·JPEG·WebP·GIF, 512 KiB 이하 이미지를 선택해 주세요.")); return; }
    const reader = new FileReader();
    reader.onload = () => { if (typeof reader.result === 'string') { setContent(reader.result); setError(''); } };
    reader.readAsDataURL(file);
  }
  return <div className="canvas-dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) close(); }}><div ref={dialog} tabIndex={-1} className="canvas-dialog content-dialog" role="dialog" aria-modal="true" aria-label={t("캔버스 위젯 편집")}><div className="canvas-dialog-heading"><h2>{widget.kind === 'background' ? t("배경 이미지") : widget.kind === 'markdown' ? t("Markdown 편집") : widget.kind === 'image' ? t("이미지 편집") : t("텍스트 편집")}</h2><button className="icon-button" onClick={close} aria-label={t("닫기")}><X size={18} /></button></div>{image ? <><label className="field"><span>{t("HTTPS 이미지 주소")}</span><input value={content.startsWith('data:') ? '' : content} onChange={event => setContent(event.target.value)} placeholder="https://example.org/image.png" /></label><label className="field"><span>{t("이미지 파일 · 최대 512 KiB")}</span><input type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={event => void choose(event.target.files?.[0])} /></label>{content && <img className="content-image-preview" src={content} alt={t("이미지 미리보기")} />}</> : <label className="field"><span>{widget.kind === 'markdown' ? 'Markdown' : t("텍스트")}</span><textarea rows={12} value={content} maxLength={20000} onChange={event => setContent(event.target.value)} placeholder={widget.kind === 'markdown' ? t("# 제목\n내용을 입력하세요.") : t("설명을 입력하세요.")} /></label>}{error && <p role="alert" className="modeler-error">{error}</p>}<div className="button-row"><button className="button" onClick={close}>{t("취소")}</button><button className="button primary" disabled={image && !content} onClick={() => save(content)}>{t("저장")}</button></div></div></div>;
}

export function Dashboard({agentWidgetId, onChartDisplayScope,onPromptEvidence, returnLabel, exportControl, onDelete, destination, onDestinationConsumed, onSchedule, board, datasets, update, add, create, shared = false, presenting = false, onPresentingChange, onContext, onAgent, agentFilter }: {agentWidgetId?:string; onPromptEvidence?:(e:ChartPromptEvidence)=>void; onChartDisplayScope?:(scope:ChartDisplayScope|undefined)=>void; returnLabel?:string; exportControl?:ReactNode; onDelete?:()=>void; destination?:string; onDestinationConsumed?: (id: string) => void; onSchedule?:()=>void; onAgent?:(widget:Widget) => void; agentFilter?:{datasetId:string;filters:CrossFilter[];nonce:number;widgetId?:string;boardId:string}; onContext?: (filters: {datasetId:string; conditions: CrossFilter[]}[]) => void; presenting?: boolean; onPresentingChange: (value: boolean) => void; shared?: boolean; board: Board; datasets: DatasetInfo[]; update: (board: Board) => void; add: () => void; create: () => void }) {
  const language=useLocale();
  const filterSection=useRef<HTMLElement>(null);
  const surface=useRef<HTMLDivElement>(null);
  const reportView=useReportView(surface,board.id,presenting);
  const viewports=useMemo(()=>({current:initialCanvasViewports}),[board.id]);
  const [relationshipGraph,setRelationshipGraph]=useState<RelationshipGraph>({revision:0,relationships:[],positions:{}});
  const [relationshipError,setRelationshipError]=useState('');
  useEffect(()=>{
    if(board.shared)return;
    const poll=startVisiblePolling(async signal=>{
      const value=await api<RelationshipGraph>('/relationships',{signal});
      if(!signal.aborted){setRelationshipGraph(previous=>retainSnapshot(previous,value));setRelationshipError('');}
    },30000,error=>setRelationshipError(error instanceof Error?error.message:String(error)));
    window.addEventListener('prism-relationships-change',poll.refresh);
    return()=>{poll.stop();window.removeEventListener('prism-relationships-change',poll.refresh);};
  },[board.id,board.shared]);
  const routes=useMemo(()=>board.shared?board.relationshipRoutes||[]:relationshipRoutes(relationshipGraph),[board.shared,board.relationshipRoutes,relationshipGraph]);
  const relationshipRevision=board.shared?board.relationshipRevision:relationshipGraph.revision;
  const datasetVersions=useContext(DatasetVersions);
  const relationVersionKeys=useMemo(()=>relationshipVersionKeys(routes,datasetVersions),[routes,datasetVersions]);
  const chartInstances=useRef(new Map<string,ChartInstance>());
  // Bounded filter-result reuse is isolated to this board and permission scope.
  const chartCache=useMemo(()=>new ChartResultCache<ChartResult>({maxEntries:48,maxBytes:16*1024*1024,maxEntryBytes:4*1024*1024}),[board.id,board.shared,board.role]);
  const analysisReads=useMemo(()=>new SharedRead<AnalysisRun>(),[board.id,board.shared,board.role]);
  useEffect(()=>{const ids=new Set(board.widgets.filter(widget=>widget.placed!==false).map(widget=>widget.id));for(const id of chartCache.widgetIds())if(!ids.has(id))chartCache.deleteWidget(id);},[board.widgets,chartCache]);
  const canEdit = board.role !== 'viewer';
  const editable = canEdit && !presenting;
  const [lastPlacement, setLastPlacement] = useState<{boardId: string; changes: GridPlacement[]} | null>(null);
  const [shelfOpen, setShelfOpen] = useState(()=>board.widgets.some(widget=>widget.placed===false));
  const shelfRef = useRef<HTMLDivElement>(null);
  const [showUnplacedRequest,setShowUnplacedRequest]=useState(0);
  const reportTrigger = useRef<HTMLButtonElement>(null);
  const returnButton = useRef<HTMLButtonElement>(null);
  const wasPresenting = useRef(presenting);
  useEffect(() => {
    if (presenting && !wasPresenting.current) returnButton.current?.focus({preventScroll:true});
    if (!presenting && wasPresenting.current) reportTrigger.current?.focus({preventScroll:true});
    wasPresenting.current = presenting;
  }, [presenting]);
  useEffect(() => {
    if (!presenting) return;
    const exit = (event: KeyboardEvent) => { if (event.key === 'Escape' && !event.defaultPrevented && !document.querySelector('[role=dialog][aria-modal=true]')) onPresentingChange(false); };
    window.addEventListener('keydown', exit);
    return () => window.removeEventListener('keydown', exit);
  }, [presenting, onPresentingChange]);
  const [linking, setLinking] = useState(true);
  const [editing, setEditing] = useState<Widget | null>(null);
  const [addingTable, setAddingTable] = useState(false);
  const [addingAgent, setAddingAgent] = useState(false);
  const [focusRequest, setFocusRequest] = useState<{ id: string; nonce: number } | null>(null);
  const consumeFocus=useCallback(()=>setFocusRequest(null),[]);
  useEffect(() => { setShelfOpen(board.widgets.some(widget=>widget.placed===false));setShowUnplacedRequest(0);setEditing(null); setAddingTable(false); setAddingAgent(false); }, [board.id]);
  const stagedCount=board.widgets.filter(widget=>widget.placed===false).length;
  const previousStaged=useRef(stagedCount);
  useEffect(() => {
    const target = board.widgets.find(widget => widget.id === destination);
    if (stagedCount > previousStaged.current || target?.placed === false) setShelfOpen(true);
    previousStaged.current = stagedCount;
    if (destination && (!target || target.placed !== false || !editable || !canPlaceWidget(target))) onDestinationConsumed?.(destination);
  }, [stagedCount, destination, board.widgets, editable, onDestinationConsumed]);
  const [state, setState] = useState<{ boardId: string; selections: ActiveSelection[] }>({ boardId: board.id, selections: [] });
  const [filterUndo,setFilterUndo]=useState<FilterHistory<ActiveSelection[]>|null>(null);
  useEffect(() => { setState({ boardId: board.id, selections: [] });setFilterUndo(null); }, [board.id]);
  useEffect(() => {if(!agentFilter || !canEdit || agentFilter.boardId !== board.id) return; if(agentFilter.filters.length)setLinking(true); const id = `agent-filter:${agentFilter.datasetId}`;setState(previous => ({boardId:board.id,selections:[...previous.selections.filter(x => x.widgetId !== id),...(agentFilter.filters.length ? [{widgetId:id,datasetId:agentFilter.datasetId,signature:'agent',selection:{label:t("AI 조건 · ")+agentFilter.filters.map(f => f.column + ': ' + (f.values?.join(', ') || `${f.lower ?? ''}–${f.upper ?? ''}`)).join(' · '),conditions:agentFilter.filters}}] : [])]}));setFilterUndo(null);},[agentFilter?.nonce]);
  const validSelections=useMemo(()=>state.boardId===board.id?validDashboardSelections(board.widgets,state.selections):[],[board.id,board.widgets,state]);
  const active = useMemo(()=>linking?validSelections:[],[linking,validSelections]);
  const enabled=useMemo(()=>enabledFilterSelections(active),[active]);
  const filterUndoGuardKey=useMemo(()=>JSON.stringify({boardId:board.id,role:board.role,shared:board.shared,versions:Object.entries(datasetVersions).sort(([a],[b])=>a.localeCompare(b)),relationships:relationshipRevision,widgets:board.widgets.map(widget=>({id:widget.id,datasetId:widget.datasetId,placed:widget.placed!==false,receive:widget.receiveLinkedFilters!==false,signature:chartQueryKey(widget.config)})).sort((a,b)=>a.id.localeCompare(b.id)),agent:agentFilter?{boardId:agentFilter.boardId,datasetId:agentFilter.datasetId,nonce:agentFilter.nonce,filters:agentFilter.filters}:null}),[board.id,board.role,board.shared,datasetVersions,relationshipRevision,board.widgets,agentFilter?.boardId,agentFilter?.datasetId,agentFilter?.nonce,agentFilter?.filters]);
  const history=filterUndo?.boardId===board.id&&filterUndo.guardKey===filterUndoGuardKey?filterUndo:null;
  useEffect(()=>setFilterUndo(current=>current?.guardKey===filterUndoGuardKey?current:null),[filterUndoGuardKey]);
  const undo=stepFilterHistory(history,-1);
  const redo=stepFilterHistory(history,1);
  const routeIndex=useMemo(()=>indexFilterRoutes(routes),[routes]);
  const targets=useMemo(()=>dashboardFilterTargets(board.widgets,enabled,routeIndex),[board.widgets,enabled,routeIndex]);
  const sourceNames=useMemo(()=>new Map(board.widgets.map(widget=>[widget.id,widgetTitle(widget)])),[board.widgets,language]);
  const relatedFor=(widget:Widget)=>targets.get(widget.id)?.related||[];
  const directFor=(widget:Widget)=>targets.get(widget.id)?.direct||[];
  const commitFilterState=(selections:ActiveSelection[])=>{
    const previous=state.boardId===board.id?state.selections:[];
    if(JSON.stringify(previous)!==JSON.stringify(selections))setFilterUndo(current=>recordFilterChange(current,board.id,filterUndoGuardKey,previous,selections));
    setState({boardId:board.id,selections});
  };
  const clearLinked=(widget:Widget)=>{
    const sources=targets.get(widget.id)?.sources;
    const previous=state.boardId===board.id?state.selections:[];
    commitFilterState(previous.filter(item=>!sources?.has(item.widgetId)));
  };
  const selectedChart=agentWidgetId?board.widgets.find(widget=>widget.id===agentWidgetId&&widget.placed!==false&&(!widget.kind||widget.kind==='chart')):undefined;
  const displayScopeKey=selectedChart?JSON.stringify({
    board_id:board.id, widget_id:selectedChart.id, dataset_id:selectedChart.datasetId,
    ...interactiveChartFilters(directFor(selectedChart),relatedFor(selectedChart),relationshipRevision),
  } satisfies ChartDisplayScope):'';
  useEffect(()=>{onChartDisplayScope?.(displayScopeKey?JSON.parse(displayScopeKey):undefined);},[displayScopeKey,onChartDisplayScope]);
  const contextKey = JSON.stringify(enabled.map(item => ({datasetId:item.datasetId,conditions:item.selection.conditions})));
  useEffect(() => {onContext?.(JSON.parse(contextKey));},[contextKey,onContext]);
  const clear = () => commitFilterState([]);
  const discardFilterState=()=>{setState({boardId:board.id,selections:[]});setFilterUndo(null);};
  const applyHistory=(step:FilterHistory<ActiveSelection[]>)=>{
    setState({boardId:board.id,selections:step.states[step.cursor]});
    setFilterUndo(step);
  };
  function select(widget: Widget, selection: ChartSelection | null, toggle = true) {
    const selections=validSelections;
    const existing=selections.find(item=>item.widgetId===widget.id),remaining=selections.filter(item=>item.widgetId!==widget.id);
    const deselect=selection===null||(toggle&&existing&&sameSelection(existing.selection,selection));
    commitFilterState(deselect?remaining:[...remaining,{widgetId:widget.id,datasetId:widget.datasetId,signature:chartQueryKey(widget.config),selection}]);
  }
  const changeWidget = (id: string, fn: (widget: Widget) => Widget) => update({ ...board, widgets: board.widgets.map(widget => widget.id === id ? fn(widget) : widget) });
  const placed = board.widgets.filter(widget => widget.placed !== false);
  const unplaced = board.widgets.filter(widget => widget.placed === false);
  function place(id: string, x?: number, y?: number) {
    const target = board.widgets.find(widget => widget.id === id);
    if (!target||!canPlaceWidget(target)) return;
    const previous = target.layout;
    const position = target.kind === 'background' ? canvasBounds(board.widgets.filter(item => item.kind !== 'background'), 0) : nextPlacement(board.widgets);
    const layout = { x: Math.round(x ?? position.x), y: Math.round(y ?? position.y), ...placementSize(target), z: target.placed === false ? target.kind === 'background' ? -1 : Math.max(0, ...placed.map(item => item.layout?.z ?? board.widgets.indexOf(item) + 1)) + 1 : previous?.z ?? board.widgets.indexOf(target) + 1 };
    changeWidget(id, widget => ({ ...widget, placed: true, layout:boundedRect(layout) }));
    setFocusRequest(previous => ({ id, nonce: (previous?.nonce || 0) + 1 }));
  }
  const undoablePlacement = lastPlacement?.boardId === board.id && placementUnchanged(board.widgets, lastPlacement.changes) ? lastPlacement : null;
  function placeShelfGroup(ids: string[]) {
    if (!editable) return false;
    const requested = new Set(ids);
    const allowed = new Set(board.widgets.filter(widget => requested.has(widget.id) && canPlaceWidget(widget)).map(widget => widget.id));
    const changes = planShelfGrid(board.widgets, allowed);
    if (!changes.length) return false;
    const layouts = new Map(changes.map(change => [change.id, change.after]));
    update({...board, widgets: board.widgets.map(widget => layouts.has(widget.id) ? {...widget, placed: true, layout: layouts.get(widget.id)} : widget)});
    setLastPlacement({boardId: board.id, changes});
    return true;
  }
  function undoShelfGroup() {
    if (!editable || !undoablePlacement) return;
    const originals = new Map(undoablePlacement.changes.map(change => [change.id, change.before]));
    update({...board, widgets: board.widgets.map(widget => originals.has(widget.id) ? {...widget, placed: false, layout: originals.get(widget.id)} : widget)});
    setLastPlacement(null);
  }
  function saveTable(datasetId: string, title: string, columns: string[], current?: Widget) {
    if(!current&&!canAddWidget(board.widgets))return;
    if (current) changeWidget(current.id, widget => ({ ...widget, datasetId, config: { ...widget.config, title }, tableColumns: columns }));
    else update({ ...board, widgets: [...board.widgets, { id: uuid(), kind: 'table', datasetId, config: { ...initialChart, title }, tableColumns: columns, wide: false, placed: false }] });
    setEditing(null); setAddingTable(false);
  }
  function addContent(kind: 'text' | 'markdown' | 'image' | 'background') {
    if (!editable||!canAddWidget(board.widgets)) return;
    if (kind === 'background') { const current = board.widgets.find(item => item.kind === 'background'); if (current) { setEditing(current); return; } }
    const index = board.widgets.length;
    const item: Widget = { id: uuid(), kind, datasetId: '', config: { ...initialChart, title: kind }, wide: false, placed: false, content: kind === 'text' ? t("새 텍스트") : kind === 'markdown' ? t("# 새 Markdown") : '',
      layout: { x: kind === 'background' ? 0 : 40 + (index % 2) * 660, y: kind === 'background' ? 0 : 40 + Math.floor(index / 2) * 430,
        w: kind === 'background' ? 1320 : kind === 'image' ? 440 : 400, h: kind === 'background' ? 900 : 260, z: kind === 'background' ? -1 : index + 1 } };
    update({ ...board, widgets: [...board.widgets, item] }); setEditing(item);
  }
  const renderWidget=(widget:Widget)=>['text', 'markdown', 'image', 'background'].includes(widget.kind || '') ? <div className={`canvas-content-widget ${widget.kind}`}>
        {widget.kind === 'text' ? <p>{widget.content}</p> : widget.kind === 'markdown' ? <MarkdownView allowImages>{widget.content || ''}</MarkdownView> : widget.content ? <img src={widget.content} alt={widget.kind === 'background' ? t("대시보드 배경") : t("대시보드 이미지")} /> : <span>{t("이미지를 설정해 주세요.")}</span>}
        {editable && <div className="canvas-content-actions" data-export-ignore="true"><button className="icon-button" onClick={() => setEditing(widget)} aria-label={t("위젯 편집")}><Pencil size={14} /></button><button className="icon-button danger" onClick={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} aria-label={t("위젯 삭제")}><Trash2 size={14} /></button></div>}
      </div> : widget.kind === 'agent' ? <AgentWidget onSaved={id=>changeWidget(widget.id,item=>({...item,insightRunId:id}))} widget={widget} editable={editable} filters={directFor(widget)} relatedFilters={relatedFor(widget)} relationshipRevision={relationshipRevision} edit={() => setEditing(widget)} remove={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })}/> : widget.kind === 'table' ? <TableWidget relationVersionKey={relationVersionKeys.get(widget.datasetId)} relatedFilters={relatedFor(widget)} relationshipRevision={relationshipRevision} widget={widget} filters={directFor(widget)} selected={active.find(item => item.widgetId === widget.id)?.selection || null} linking={linking} editable={editable} onSelect={selection => select(widget, selection, false)} onEdit={() => setEditing(widget)} onRemove={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} /> : <WidgetCard key={JSON.stringify([board.id,board.role,widget.sharedBoardId])} onClearLinked={()=>clearLinked(widget)} boardId={board.id} sharedRevision={widget.sharedBoardId?board.revision:undefined} onPromptEvidence={widget.id===agentWidgetId?onPromptEvidence:undefined} relationVersionKey={relationVersionKeys.get(widget.datasetId)} cache={chartCache} analysisReads={analysisReads} relatedFilters={relatedFor(widget)} relationshipRevision={relationshipRevision} onChart={chart=>{if(chart)chartInstances.current.set(widget.id,chart);else chartInstances.current.delete(widget.id);}} onAgent={onAgent && !widget.sharedBoardId ? () => onAgent(widget) : undefined} editable={editable} widget={widget} linking={linking} filters={directFor(widget)} selected={active.find(item => item.widgetId === widget.id)?.selection || null} onSelect={(selection, toggle) => select(widget, selection, toggle)} onEdit={() => setEditing(widget)} onRemove={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} />;
  const filterHelp = <HelpTip label={t('Interactive filters')}>{t('Click again to clear · Filters combine with AND · Use range selection.')}</HelpTip>;
  const idleFilters = linking && !active.length && placed.length > 0 && <section className="dashboard-links dashboard-filter-hint" aria-label={t('대시보드 연동 필터')} data-export-ignore="true">
    <Link2 size={14} aria-hidden="true"/><span>{t('Interactive filters')}</span>{filterHelp}
  </section>;
  return <div ref={surface} className={`dashboard-surface${presenting?' report-surface':''}`}>
    {presenting && <header className="report-heading report-command-bar" data-export-ignore="true">
      <div className="report-identity">
        <FileBarChart2 size={21} aria-hidden="true"/>
        <div><span>{t('보고서')}</span><h1>{board.name || t('제목 없는 보고서')}</h1></div>
      </div>
      {placed.length > 0 && <div className="report-display-actions">
        <ReportViewControls reading={reportView.reading} choose={reportView.choose}/>
        {exportControl}
      </div>}
      <button ref={returnButton} className="button report-return" onClick={() => onPresentingChange(false)}>
        <ArrowLeft size={14} aria-hidden="true"/>{returnLabel || (canEdit ? t('작성 화면으로') : t('대시보드로'))}<kbd>Esc</kbd>
      </button>
    </header>}
    {board.shared && <p className="source-pin-note">{t("외부 공유 화면은 SQL 원본 변경을 자동 감지하지 않습니다. 브라우저를 새로고침하면 다시 조회합니다. 저장된 분석은 고정 결과이며, 위젯별 조회 시점은 다를 수 있습니다.")}</p>}
    {relationshipError&&<p className="inline-error" role="alert">{t("Dataset relationship linking is unavailable.")} {relationshipError}</p>}
    {!presenting && <DashboardToolbar addDisabled={!canAddWidget(board.widgets)} board={board} editable={editable} shared={shared} placed={placed.length} unplaced={unplaced.length} linking={linking} shelfOpen={shelfOpen} rename={name=>update({...board,name})} toggleLink={()=>{discardFilterState();setLinking(!linking);}} toggleShelf={()=>setShelfOpen(!shelfOpen)} present={()=>onPresentingChange(true)} reportRef={reportTrigger} exportControl={exportControl}
      addActions={[{label:t("차트 만들기"),run:add},{label:t("테이블"),disabled:!datasets.length,run:()=>setAddingTable(true)},{label:t("✦ AI 인사이트"),disabled:!datasets.length,run:()=>setAddingAgent(true)},...(['text','markdown','image','background'] as const).map(kind=>({label:kind==='text'?t('텍스트'):kind==='markdown'?'Markdown':kind==='image'?t('이미지'):t('배경 이미지'),run:()=>addContent(kind)}))]}
      moreActions={[{label:t("새 대시보드"),run:create},{label:t("Schedule this dashboard"),disabled:!editable||!onSchedule,run:()=>onSchedule?.()},...(onDelete?[{label:t('Delete dashboard'),danger:true,separator:true,disabled:!!board.shared||!!(board.role&&board.role!=='owner'),run:onDelete}]:[])]}/>}
    {!presenting && shelfOpen && <div id="dashboard-object-shelf" ref={shelfRef} tabIndex={-1} role="region" aria-label={t("위젯 목록")}><ObjectShelf key={board.id} onPlaceGroup={placeShelfGroup} onUndoGroup={undoablePlacement?undoShelfGroup:undefined} showUnplacedRequest={showUnplacedRequest} destination={destination} onDestinationConsumed={onDestinationConsumed} widgets={board.widgets} editable={editable} onPlace={place} onUnplace={id => changeWidget(id, item => ({ ...item, placed: false }))} onFocus={id => setFocusRequest(previous => ({ id, nonce: (previous?.nonce || 0) + 1 }))} onEdit={setEditing} onRemove={id => update({ ...board, widgets: board.widgets.filter(item => item.id !== id) })} /></div>}
    <DashboardEmptyState shelfOpen={shelfOpen} placed={placed.length} unplaced={unplaced.length} editable={editable} presenting={presenting} onCreateChart={add} onShowObjects={()=>{setShelfOpen(true);setShowUnplacedRequest(value=>value+1);requestAnimationFrame(()=>{shelfRef.current?.focus({preventScroll:true});shelfRef.current?.scrollIntoView({block:'nearest',behavior:'smooth'});});}}/>
    <div id="dashboard-export" className={`dashboard-export ${reportView.reading?'reading-export':''}`}>
      <div className="export-only"><h1>{board.name}</h1><p>Prism Data Workspace · {formatDate(new Date().toISOString(),true)}</p>{!presenting&&<ReportDataStatus widgets={board.widgets} datasets={datasets}/>}</div>
      {presenting && <div className="report-context-row"><ReportDataStatus widgets={board.widgets} datasets={datasets}/>{reportView.reading && idleFilters}</div>}
      {((linking&&active.length>0)||undo||redo) && <section ref={filterSection} className="dashboard-links filtering" aria-label={t('대시보드 연동 필터')}>
        <div className="link-description">{active.length>0&&<><Link2 size={16}/><span>{t(enabled.length?'적용된 필터':'대시보드 연동 필터')}</span>{filterHelp}<FilterImpact targets={targets} sourceNames={sourceNames}/>
          <button className="text-button" onClick={clear}><RotateCcw size={13}/>{t('전체 초기화')}</button></>}
          {undo&&<button className="text-button" data-filter-undo aria-label={t('Undo linked filter change')} onClick={()=>applyHistory(undo)}><RotateCcw size={13}/>{t('Undo linked filter change')}</button>}
          {redo&&<button className="text-button" onClick={()=>applyHistory(redo)}><Redo2 size={13}/>{t('Redo linked filter change')}</button>}
        </div>
        {linking&&active.length>0&&<div className="filter-chips" role="status" aria-live="polite">{active.map(item => {
          const source=board.widgets.find(widget=>widget.id===item.widgetId);
          const pauseLabel=`${t(item.paused?'Resume filter':'Pause filter')} · ${source?widgetTitle(source):t('AI 에이전트')}`;
          const pause=<button type="button" className="icon-button text-button" aria-label={pauseLabel} title={pauseLabel} onClick={()=>commitFilterState(toggleFilterPause(state.selections,item.widgetId))}>{item.paused?<Play size={13}/>:<Pause size={13}/>}</button>;
          const config=source?.config||({} as ChartConfig);
          const formatCondition=(condition:CrossFilter,index:number)=>item.selection.condition_labels?.[index]||conditionLabel(condition,config);
          const conditions=item.selection.conditions;
          const remove=(index:number,button:HTMLButtonElement)=>{
            const chips=Array.from(filterSection.current?.querySelectorAll<HTMLButtonElement>('.filter-chip')||[]);
            const position=chips.indexOf(button);
            const hadFocus=document.activeElement===button;
            commitFilterState((state.boardId===board.id?state.selections:[]).flatMap(choice=>{
              if(choice.widgetId!==item.widgetId)return [choice];
              const next=removeSelectionCondition(choice.selection,index,condition=>formatCondition(condition,choice.selection.conditions.indexOf(condition)));
              return next?[{...choice,selection:next}]:[];
            }));
            if(hadFocus)requestAnimationFrame(()=>{
              if(document.activeElement!==document.body&&document.activeElement!==button)return;
              const remaining=filterSection.current?.querySelectorAll<HTMLButtonElement>('.filter-chip');
              (remaining?.[Math.min(position,remaining.length-1)]||filterSection.current?.querySelector<HTMLButtonElement>('[data-filter-undo]'))?.focus();
            });
          };
          const labels=conditions.length<2?[item.selection.label]:conditions.map(formatCondition);
          return <span className={`filter-source${item.paused?' paused':''}`} key={item.widgetId}>
            {pause}{item.paused&&<small>{t('Paused')}</small>}
            {labels.map((label,index)=><button type="button" className="filter-chip" data-filter-widget-id={item.widgetId} data-filter-condition-index={index} key={index} title={`${source?widgetTitle(source):t('AI 에이전트')} · ${label}`} aria-label={tr`${label} 조건 해제`} onClick={event=>remove(index,event.currentTarget)}><span>{label}</span><X size={12}/></button>)}
          </span>;
        })}</div>}
      </section>}
      {presenting && !placed.length ? <p className="report-no-widgets" role="status">{t('배치된 위젯이 없는 대시보드입니다.')}</p> :
      reportView.reading?<ReportReadingView widgets={board.widgets} renderWidget={renderWidget}/>:<CanvasBoard key={board.id} savedViewports={viewports} filterHint={idleFilters} widgetActions={widget=>[
        ...(active.some(item=>item.widgetId===widget.id)?[{label:t('Clear chart selection'),run:()=>select(widget,null,false)}]:[]),
        ...(!widget.kind||widget.kind==='chart'?[{label:t('PNG 이미지'),disabled:!chartInstances.current.has(widget.id),run:()=>exportImage(chartInstances.current.get(widget.id)||null,widget.config.title,'png')},{label:t('SVG 벡터 이미지'),disabled:!chartInstances.current.has(widget.id),run:()=>exportImage(chartInstances.current.get(widget.id)||null,widget.config.title,'svg')},...(onAgent && !widget.sharedBoardId ? [{label:t('이 차트에 질문'),run:()=>onAgent(widget)}] : [])]:[]),
      ]} onEdit={setEditing} presenting={presenting} board={board} update={update} editable={editable} onPlace={place} onUnplace={id => changeWidget(id, item => ({ ...item, placed: false }))} focusRequest={focusRequest} onFocusConsumed={consumeFocus} renderWidget={renderWidget} />}
    </div>
    {(addingAgent || editing?.kind === 'agent') && editable && <AgentDialog datasets={datasets} widget={editing?.kind === 'agent' ? editing : undefined} close={() => {setAddingAgent(false);setEditing(null);}} save={(datasetId,title,columns,prompt) => { if(!editing&&!canAddWidget(board.widgets))return;const value = {datasetId,agentColumns:columns,agentPrompt:prompt}; if(editing) changeWidget(editing.id,w => ({...w,...value,config:{...w.config,title}})); else update({...board,widgets:[...board.widgets,{id:uuid(),kind:'agent',...value,config:{...initialChart,title},wide:false,placed:false}]});setAddingAgent(false);setEditing(null);}}/>}
    {addingTable && <TableDialog datasets={datasets} close={() => setAddingTable(false)} save={(datasetId, title, columns) => saveTable(datasetId, title, columns)} />}
    {editing && editing.kind !== 'agent' && (editing.kind==='analysis'?<AnalysisDialog key={editing.id} widget={editing} close={()=>setEditing(null)} save={value=>{changeWidget(editing.id,()=>value);setEditing(null);}}/>:editing.kind === 'table' ? <TableDialog key={editing.id} datasets={datasets} widget={editing} close={() => setEditing(null)} save={(datasetId, title, columns) => saveTable(datasetId, title, columns, editing)} /> : editing.kind === undefined || editing.kind === 'chart' ? <ChartDialog key={editing.id} widget={editing} board={board} close={() => setEditing(null)} save={config => { changeWidget(editing.id, item => ({ ...item, config })); setEditing(null); }} /> : <ContentDialog key={editing.id} widget={editing} close={() => setEditing(null)} save={content => { if (['image','background'].includes(editing.kind || '') && !/^https:\/\/[^\s]+$/.test(content) && !/^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(content)) return; changeWidget(editing.id, item => ({ ...item, content })); setEditing(null); }} />)}
  </div>;
}
