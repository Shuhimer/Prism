import {chartDraftKey,chartSettingsKey,type ChartDraft} from './features/charts/chartDraft';
import {ChartDraftDialog} from './features/charts/ChartDraftDialog';
import {chartInputIssues} from './features/charts/builderContract';
import {useBeforeUnloadGuard} from './lib/useBeforeUnloadGuard';
import {HelpTip} from './features/inputs/HelpTip';
import {sequenceMethod,type AnalysisSequence} from './features/analytics/guidance/analysisSequencesState';
import {batchChartKinds,builderSelectionCharts,builderProposalSelection,type BuilderSelection} from './features/charts/batchCharts';
import {DeferredView} from './features/workbench/DeferredView';
import {retainSnapshot} from './lib/async/retainSnapshot';
import {RetainedPanel} from './features/workbench/RetainedPanel';
import {defaultChartFields} from './features/charts/defaultFields';
import {refreshAutomaticTitle} from './features/charts/chartTitle';
import {waitForDashboardReady} from './features/dashboards/exportReadiness';
import './features/exports/exportMenu.css';
import {excelExportIssue} from './features/exports/exportLimits';
import {canAddWidget,MAX_BOARD_WIDGETS} from './features/dashboards/widgetPolicy';
import {refreshAppServices} from './features/ai/appBridge';
import {useWorkspaceScrollReset} from './features/navigation/useWorkspaceScrollReset';
import './features/workbench/workbench.css';
import {DataManagement} from './features/datasets/DataManagement';
import {DataExploration} from './features/datasets/DataExploration';
import {distributionChart} from './features/datasets/distributionChart';
import {PreparationChatHost} from './features/ai/preparationChatHost';
import {AgentHost} from './features/ai/AgentHost';
import {DeleteBoardDialog} from './features/dashboards/DeleteBoardDialog';
import { DeleteDatasetDialog } from './features/datasets/DeleteDatasetDialog';
import { SidebarLibrary } from './features/navigation/SidebarLibrary';
import { PrismBrand } from './features/home/PrismBrand';
import { homeHref,selectedWorkspace } from './features/home/workspaceUrl';
import { useAnalysisCatalog } from './features/navigation/WorkspaceNavigation';
import { AnalysisHistory } from './features/analytics/AnalysisHistory';
import {comparisonQuestion} from './features/analytics/guidance/comparisonMethods';
import {walkGuide,type GuideAnswers,type GuideContext} from './features/analytics/guidance/guideGraph';
import {exploredGuideColumn} from './features/analytics/guidance/purposeEntry';
import type {RegressionSequenceInputs,RegressionSequenceMethod} from './features/analytics/guidance/regressionSequenceState';
import './features/analytics/guidance/analysisGuide.css';
import analysisCatalog from './features/analytics/analysisCatalog.generated.json';
import type {GuideSpec} from './features/analytics/guidance/guideGraph';
import './features/navigation/navigation.css';
import { locale, t, tr, tx, useLocale, setLanguagePolicy, type LanguagePolicy } from './i18n';
import { DatasetVersions } from './DatasetVersions';
import { datasetVersionKey, sourceStatus } from './managedSources';
import { ManagedSourcePanel } from './ManagedSourcePanel';
import type { AgentTurn } from './features/ai/AgentPanel';
import { conversationKey, assertProposalCurrent, patchBoardWidgets, proposalWidgets, screenContext, type ChartDisplayScope, type ExplorationFocus, type UploadFocus, type ChartPromptEvidence, type AgentProposal } from './features/ai/agentContext';
import type { CrossFilter, AnalysisConfig } from './types';
import {SettingsLoading} from './features/settings/SettingsLoading';
import {useSettingsLocation} from './features/settings/useSettingsLocation';
import { applyProfile,clearPendingTheme,markPendingTheme,withPendingTheme,type Profile,type Preferences } from './preferences';
import { Settings2 } from 'lucide-react';
import { ThemeToggle } from './ThemeToggle';
import { lazy, useCallback, useEffect, useMemo, useRef, useState, type ChangeEvent } from 'react';
import { toPng } from 'html-to-image';
import { ArrowDownToLine, ArrowRight, BarChart3, Check, CheckCircle2, Info, TriangleAlert, ChevronDown, ChevronRight, CircleHelp, Database, FileSpreadsheet, FlaskConical, Search, Menu, Sparkles, Upload, X } from 'lucide-react';
import {usePromptPilot} from './features/ai/usePromptPilot';
import { api, ApiError, download, downloadJSON, number, waitJob, exportDataset } from './api';
import { canvasBounds } from './canvasLayout';
import type { ChartInstance } from './features/charts/ChartView';
import { Empty, Loading, SelectField } from './components';
import { uuid, initialChart, type AnalysisMethod, type AnalysisResult, type VisibleAnalysisReference, type Board, type ChartConfig, type Dataset, type DatasetInfo, type Widget, type Job } from './types';
import { WorkspaceGuide } from './features/navigation/WorkspaceGuide';
import { HierarchicalNavigation } from './features/navigation/HierarchicalNavigation';
import './features/navigation/hierarchicalNavigation.css';
import { WorkspaceSearch, useWorkspaceSearch } from './features/navigation/WorkspaceSearch';
import { pageNames, pageGroup, type WorkspacePage } from './features/navigation/navigationModel';
import { uploadFile } from './DirectUpload';
import { useBoards } from './useBoards';
import { pollDelay } from './lib/pollBackoff';

const loadBuilder=()=>import('./Builder');
const loadDashboard=()=>import('./Dashboard');
const Builder=lazy(()=>loadBuilder().then(module=>({default:module.Builder})));
const Dashboard=lazy(()=>loadDashboard().then(module=>({default:module.Dashboard})));
function preloadVisualScreen(destination:string){
  const load=destination==='builder'?loadBuilder:destination==='dashboard'?loadDashboard:null;
  if(load)void load().catch(()=>{}); // Navigation handles errors if the user opens this screen.
}
const AgentPanel=lazy(()=>import('./features/ai/AgentPanel').then(module=>({default:module.AgentPanel})));
const RelationshipModel=lazy(()=>import('./features/relationships/RelationshipModel').then(module=>({default:module.RelationshipModel})));
const Settings=lazy(()=>import('./Settings').then(module=>({default:module.Settings})));
const Analysis=lazy(()=>import('./Analysis').then(module=>({default:module.Analysis})));
const AnalysisGuide=lazy(()=>import('./features/analytics/guidance/AnalysisGuide').then(module=>({default:module.AnalysisGuide})));
const Modeler=lazy(()=>import('./Modeler').then(module=>({default:module.Modeler})));
const EMPTY_GUIDE_ANSWERS:GuideAnswers={};

type Page = WorkspacePage;
const pageHelp: Record<Page, string> = {
  management: 'Manage sources, types and dataset lineage.',
  relationships: 'Discover dataset connections and build analysis datasets across saved relationships.',
  modeler: '여러 데이터셋을 전처리·결합하고 분석에 사용할 데이터를 준비하세요.',
  data: 'Inspect rows, column distributions and missing values in the selected dataset.',
  builder: '차트를 자유롭게 구성하고 발견한 인사이트를 대시보드에 모아보세요.',
  dashboard: '필요한 차트를 한 화면에 배치하고 나만의 대시보드를 완성하세요.',
  statistics: 'Choose a method for your question, review its assumptions, then share the result.',
  mining: 'Choose a method for your question, review its assumptions, then share the result.',
};
function defaults(dataset: Dataset): ChartConfig {
  const fields=defaultChartFields(dataset);
  return refreshAutomaticTitle({...initialChart,...fields,auto_title:true});
}

export function WorkspaceApp() {
  const language=useLocale();
  useEffect(()=>{const controller=new AbortController();const refresh=()=>{if(!document.hidden)void api<LanguagePolicy>('/language',{signal:controller.signal}).then(setLanguagePolicy).catch(()=>{});};const timer=setInterval(refresh,60000);return()=>{controller.abort();clearInterval(timer);};},[]);
  useEffect(()=>{const reload=()=>{void refreshList();void reloadBoards();};window.addEventListener('prism-assets-change',reload);return()=>window.removeEventListener('prism-assets-change',reload);},[]);
  const [destination,setDestination]=useState<{boardId:string;widgetId:string}|null>(null);
  const {settingsOpen,settingsInitial,openSettings,closeSettings,onSettingsTabChange,canLeaveRef}=useSettingsLocation();
  const [profile,setProfile]=useState<Profile|null>(null),[profileError,setProfileError]=useState(''),[profileRetry,setProfileRetry]=useState(0);
  const pageTouched=useRef(false),profileLoaded=useRef(false),preferenceWrites=useRef(Promise.resolve());

  const [modelsVersion,setModelsVersion] = useState(0);
  const [agentSessions,setAgentSessions] = useState<Record<string,AgentTurn[]>>({});
  const {categories,error:catalogError,retry:retryCatalog}=useAnalysisCatalog();
  const [analysisCategory,setAnalysisCategory]=useState('descriptive');
  const [analysisLaunch,setAnalysisLaunch]=useState<{datasetId:string;method:AnalysisMethod;nonce:string;guidedComparison?:boolean;column?:string;sequence?:RegressionSequenceInputs;workflow?:AnalysisSequence;preparedConfig?:AnalysisConfig}>();
  const [guideSetup,setGuideSetup]=useState<{datasetId:string;method:AnalysisMethod;id:string;confirmRoles:boolean}>();
  const [requestedRun,setRequestedRun]=useState<{id:string;datasetId:string}>();
  const [analysisConfig,setAnalysisConfig] = useState<AnalysisConfig>();
  const [chartPromptEvidence,setChartPromptEvidence]=useState<ChartPromptEvidence>();
  const [uploadFocus,setUploadFocus]=useState<UploadFocus>();
  const [explorationFocus,setExplorationFocus]=useState<ExplorationFocus>();
  const [analysisSelection,setAnalysisSelection]=useState<'explicit'|'default'|'none'>('none');
  const [chartDisplayScope,setChartDisplayScope]=useState<ChartDisplayScope>();
  const [agentWidgetId,setAgentWidgetId] = useState<string>();
  const [agentFilter,setAgentFilter] = useState<{datasetId:string;filters:CrossFilter[];nonce:number;widgetId?:string;boardId:string}>();
  const [chatSurface,setChatSurface]=useState<'workspace'|'preparation'|null>(null);
  const agentOpen=chatSurface==='workspace';
  const setAgentOpen=useCallback((open:boolean)=>setChatSurface(open?'workspace':null),[]);
  const closePreparationChat=useCallback(()=>setChatSurface(current=>current==='preparation'?null:current),[]);
  const shell=useRef<HTMLDivElement>(null);
  const [autoAgent,setAutoAgent] = useState(() => localStorage.getItem('prism.agent.auto') === 'true');
  const [recommendation,setRecommendation] = useState<{id:string;name:string;nonce:number}>();
  const [availableRecommendation,setAvailableRecommendation] = useState<number>();
  const [analysisOrigin,setAnalysisOrigin] = useState<{datasetId: string; page: 'statistics' | 'mining'; category: string}>();

  const [activeFilters,setActiveFilters] = useState<{datasetId:string;conditions:CrossFilter[]}[]>([]);
  const [page, setPage] = useState<Page>((new URLSearchParams(window.location.search).has('board') || new URLSearchParams(window.location.search).has('shared')) ? 'dashboard' : 'management');
  const [relationshipsOpened,setRelationshipsOpened]=useState(false);
  useEffect(()=>{if(page==='relationships')setRelationshipsOpened(true);},[page]);
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [deleteTarget,setDeleteTarget]=useState<DatasetInfo|null>(null);
  const [selectedId, setSelectedId] = useState('');
  const [prepColumn,setPrepColumn]=useState<{datasetId:string;name:string}>();
  const [recipeToEdit,setRecipeToEdit]=useState<string>();
  const [importedDatasetId,setImportedDatasetId] = useState<string>();
  const [dataset, setDataset] = useState<Dataset | null>(null);
  useEffect(()=>{setUploadFocus(current=>current&&(current.workspace!==selectedWorkspace()||current.datasetId!==selectedId||current.page!==page||(dataset?.id===current.datasetId&&(dataset.managed_source?.current_version_id||dataset.id)!==current.version))?undefined:current);},[selectedId,page,dataset]);
  // Probe only for a new import. A missing agent must not interrupt local analysis.
  useEffect(() => {
    if (!recommendation || recommendation.id !== selectedId) return;
    const controller = new AbortController();
    api<{enabled: boolean}>('/agent/status', {signal: controller.signal}).then(status => {
      if (controller.signal.aborted) return;
      if (!status.enabled) { setRecommendation(undefined); return; }
      setAvailableRecommendation(recommendation.nonce);
      if (autoAgent) setAgentOpen(true);
    }).catch(() => { if (!controller.signal.aborted) setRecommendation(undefined); });
    return () => controller.abort();
  }, [recommendation, selectedId, modelsVersion, autoAgent]);
  const readyRecommendation = recommendation?.id === selectedId && recommendation.nonce === availableRecommendation
    ? recommendation : undefined;
  useEffect(() => {
    setAnalysisOrigin(origin => origin?.datasetId === selectedId ? origin : undefined);
    setGuideSetup(review => review?.datasetId === selectedId ? review : undefined);
    setAnalysisLaunch(launch => (launch?.guidedComparison||launch?.sequence) && launch.datasetId !== selectedId ? undefined : launch);
  }, [selectedId]);
  const [guideSession,setGuideSession]=useState<{datasetId:string;answers:GuideAnswers;column?:string}>({datasetId:'',answers:{}});
  useEffect(()=>{
    if(selectedId)setGuideSession(session=>!session.datasetId&&Object.keys(session.answers).length
      ? {datasetId:selectedId,answers:session.answers} : session);
  },[selectedId]);
  const [guideContext,setGuideContext]=useState<(GuideContext&{datasetId:string})>();
  const guideAnswers=guideSession.datasetId===selectedId?guideSession.answers:EMPTY_GUIDE_ANSWERS;
  const guideColumn=guideSession.datasetId===selectedId && dataset?.id===selectedId && dataset.columns.some(item=>item.name===guideSession.column)
    ? guideSession.column : undefined;
  const recordGuideContext=useCallback((context:GuideContext)=>setGuideContext(previous=>previous?.datasetId===selectedId&&previous.node_id===context.node_id&&JSON.stringify(previous.answers)===JSON.stringify(context.answers)?previous:{...context,datasetId:selectedId}),[selectedId]);
  const [builderSelection,setBuilderSelection]=useState<BuilderSelection|null>(null);
  const [config, setConfig] = useState<ChartConfig>(initialChart);
  const { boards, setBoards, isBoardSaved, mode, syncError, syncState, retrySync, reloadBoards, deleteBoard, persistBoard } = useBoards();
  const [deleteBoardTarget,setDeleteBoardTarget]=useState<Board|null>(null);
  const [boardId, setBoardId] = useState(() => new URLSearchParams(window.location.search).get('shared') || new URLSearchParams(window.location.search).get('board') || boards[0].id);
  const [editing, setEditing] = useState<string | null>(null);
  const [savedChart,setSavedChart]=useState<{draft:ChartDraft;key:string}>();
  const [chartSaving,setChartSaving]=useState(false);
  const chartSaveLock=useRef(false);
  const [chartLeave,setChartLeave]=useState<{continue:(restored?:ChartDraft)=>void;cancel?:()=>void}>();
  const [chartLeaveError,setChartLeaveError]=useState('');
  const pendingChartLeave=useRef<typeof chartLeave>(undefined);

  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [notice,setNoticeValue]=useState('');
  const [noticeTone,setNoticeTone]=useState<'success'|'info'|'warning'>('success');
  const setNotice=useCallback((value:string,tone:'success'|'info'|'warning'='success')=>{setNoticeTone(tone);setNoticeValue(value);},[]);
  const [showExport, setShowExport] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [presenting, setPresenting] = useState(false);
  const [searchOpen, setSearchOpen] = useWorkspaceSearch(!settingsOpen && !presenting);
  const [analysisView, setAnalysisView] = useState<{result:AnalysisResult; datasetId:string; reference:VisibleAnalysisReference}|null>(null);
  const result=analysisView?.result??null;
  const setResult=useCallback((value:AnalysisResult|null,reference?:VisibleAnalysisReference,selection?:'explicit'|'default'|'none')=>{
    setAnalysisView(value&&reference?{result:value,reference,datasetId:selectedId}:null);
    setAnalysisSelection(selection||'none');
  },[selectedId]);
  const chart = useRef<ChartInstance | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const proposedConfig = useRef<{datasetId:string;config:ChartConfig}|null>(null);
  const requestVersion = useRef(0);
  const loadedId = useRef('');
  const selectedInfo = datasets.find(item => item.id === selectedId);
  const selectedVersion = datasetVersionKey(selectedInfo);
  const versions = useMemo(()=>Object.fromEntries(datasets.map(item => [item.id, datasetVersionKey(item)])),[datasets]);
  const board = boards.find(item => item.id === boardId) || boards[0];
  // Until both arrive, the board is an empty placeholder and any interaction with it would be lost.
  // After a failed load, keep showing it with the retry message.
  const dashboardPending=(mode==='loading'&&!syncError)||(!profile&&!profileError);
  const builderCharts=useMemo(()=>builderSelectionCharts(builderSelection,dataset,config,refreshAutomaticTitle),[builderSelection,dataset,config]);
  const builderBatch=!editing&&dataset?.id===selectedId&&builderSelection&&(
    builderSelection.charts ? builderSelection.scope===selectedId
      : !config.metric&&batchChartKinds.has(config.kind)&&builderSelection.scope===`${selectedId}:${config.kind}`);
  const draft=useMemo<ChartDraft>(()=>({datasetId:selectedId,config,selection:builderSelection,editing}),[selectedId,config,builderSelection,editing]);
  const draftKey=useMemo(()=>chartDraftKey(draft,builderBatch?builderCharts:null),[draft,builderBatch,builderCharts]);
  const analysisPage=page==='statistics'||page==='mining';
  const chartDirty=(page==='builder'||analysisPage)&&savedChart?.draft.datasetId===selectedId&&draftKey!==savedChart.key;
  useBeforeUnloadGuard(chartDirty);

  function clearChartLeave(){
    pendingChartLeave.current=undefined;
    setChartLeave(undefined);
    setChartLeaveError('');
  }
  function keepEditing(){
    pendingChartLeave.current?.cancel?.();
    clearChartLeave();
  }
  function confirmChartLeave(action:(restored?:ChartDraft)=>void,cancel?:()=>void){
    if(!chartDirty){action();return;}
    if(pendingChartLeave.current){cancel?.();return;}
    const next={continue:action,cancel};
    pendingChartLeave.current=next;
    setChartLeave(next);
  }
  const latestChart=useRef({draft,key:draftKey,confirmChartLeave,selectedId});
  latestChart.current={draft,key:draftKey,confirmChartLeave,selectedId};

  function discardChart(){
    const next=pendingChartLeave.current;
    if(!next||chartSaveLock.current)return;
    if(savedChart){
      setConfig(savedChart.draft.config);
      setBuilderSelection(savedChart.draft.selection);
      setEditing(savedChart.draft.editing);
    }
    clearChartLeave();
    next.continue(savedChart?.draft);
  }
  function selectDataset(id:string){
    if(id===selectedId)return;
    confirmChartLeave(()=>changeDataset(id));
  }
  function changeDataset(id:string){
    setEditing(null);
    setBuilderSelection(null);
    setSelectedId(id);
  }

  useEffect(() => {
    if (mode === 'loading') return;
    if (!boards.some(item => item.id === boardId)) { if ((new URLSearchParams(window.location.search).get('shared') || new URLSearchParams(window.location.search).get('board')) === boardId) setError(t("이 대시보드에 접근할 수 없거나 삭제되었습니다.")); setBoardId(boards[0].id); }
  }, [boards, boardId, mode]);
  useEffect(() => {
    if (mode === 'loading' || page !== 'dashboard') return;
    const url = new URL(window.location.href); url.searchParams.delete('board'); url.searchParams.delete('shared'); url.searchParams.set(board.shared ? 'shared' : 'board', boardId); window.history.replaceState(window.history.state, '', url);
  }, [boardId, board.shared, page, mode]);
  useEffect(() => {setAgentWidgetId(undefined);},[board.id,page]);
  useEffect(()=>{if(page==='mining')setAnalysisCategory('clustering');},[page]);
  const pilotEnabled=profile?.prompt_metrics_enabled&&!board.shared&&!!selectedId;
  const uploaded=uploadFocus?.page===page&&uploadFocus.datasetId===selectedId&&uploadFocus.workspace===profile?.workspace;
  const pilotStage=!pilotEnabled?undefined:
    (page==='data'||uploaded)&&dataset?.id===selectedId?'dataset_exploration':
    analysisPage&&analysisCategory!=='guide'&&analysisCategory!=='history'&&analysisView?.datasetId===selectedId?'analysis_result':
    page==='dashboard'&&agentWidgetId&&board.widgets.some(widget=>widget.id===agentWidgetId&&widget.kind==='chart')?'dashboard_chart':undefined;
  usePromptPilot(pilotStage,pilotStage?JSON.stringify([profile?.workspace,profile?.subject,pilotStage,selectedId,
    pilotStage==='analysis_result'?analysisView?.reference:pilotStage==='dashboard_chart'?[board.id,agentWidgetId,chartDisplayScope]:
    [dataset?.managed_source?.current_version_id,page,explorationFocus?.column,explorationFocus?.tab,explorationFocus?.scope]]):'');
  const category=categories.find(c=>c.id===analysisCategory);
  const availableAnalysisMethods=categories.flatMap(item=>item.methods);
  const currentAnalysisLaunch=analysisLaunch?.datasetId===dataset?.id?analysisLaunch:undefined;
  const currentLabel=analysisPage?(analysisCategory==='guide'?t('Analysis guide'):analysisCategory==='history'?t('Analysis history & comparison'):category?t(category.label):t('분석')):t(pageNames[page]);
  const sectionLabel=t(pageGroup(page));
  const savedChartEvidence = useMemo(() => agentOpen && page === 'dashboard' && chartPromptEvidence &&
    isBoardSaved(board) ? chartPromptEvidence : undefined, [agentOpen, page, chartPromptEvidence, board, isBoardSaved]);
  const agentSessionKey = conversationKey(profile?.workspace,profile?.subject,board.id,agentWidgetId);
  // The builder and analysis screens share a retained dataset and chart draft.
  const goAnalysis=showAnalysis;
  function showAnalysis(id:string){setGuideSetup(undefined);setRequestedRun(undefined);setAnalysisCategory(id);navigate('statistics');}
  function openGuideFromData(){
    const column=page==='data'?exploredGuideColumn(dataset,explorationFocus):undefined;
    setGuideSession({datasetId:selectedId,answers:column?{}:guideAnswers,column});
    goAnalysis('guide');
  }
  function startPurpose(answers:GuideAnswers){
    setGuideSession({datasetId:selectedId,answers});
    goAnalysis('guide');
  }
  const chooseGuidedAnalysis=(method:AnalysisMethod,datasetId=selectedId,exploredColumn?:string)=>{
    if(!datasetId)return;
    const target=categories.find(item=>item.methods.includes(method));
    if(!target){setNotice(t('This method is not available on the connected server.'),'warning');return;}
    const grouped=Boolean(comparisonQuestion(method));
    const column=method==='descriptive'?exploredColumn:undefined;
    // An explicit Explorer handoff starts a fresh setup even if an older saved run used this column.
    const reuse=!column&&datasetId===selectedId&&dataset?.id===datasetId&&analysisConfig?.method===method;
    if(column)setGuideSession(session=>session.datasetId===datasetId?{...session,column:undefined}:session);
    setGuideSetup({datasetId,method,id:uuid(),confirmRoles:reuse&&grouped});
    if(reuse){
      setRequestedRun(undefined);setAnalysisCategory(target.id);navigate('statistics');return;}
    if(analysisConfig&&analysisConfig.method!==method)setNotice(t('Starting a different method resets its settings. Completed runs remain in analysis history.'));
    setRequestedRun(undefined);setResult(null);setAnalysisConfig(undefined);
    setAnalysisLaunch({datasetId,method,nonce:uuid(),guidedComparison:grouped,column});setAnalysisCategory(target.id);navigate('statistics');
  };
  const launchRegressionSequence=(method:RegressionSequenceMethod,inputs:RegressionSequenceInputs)=>{
    if(!dataset||dataset.id!==selectedId)return;
    const category=categories.find(item=>item.methods.includes(method));
    if(!category)return;
    const nonce=uuid();
    setGuideSetup({datasetId:dataset.id,method,id:nonce,confirmRoles:false});
    setRequestedRun(undefined);setResult(null);setAnalysisConfig(undefined);
    setAnalysisLaunch({datasetId:dataset.id,method,nonce,sequence:inputs});
    setAnalysisCategory(category.id);
    go('statistics');
  };
  const launchAnalysisSequence=(workflow:AnalysisSequence)=>{
    if(!dataset||dataset.id!==selectedId)return;
    const method=sequenceMethod(workflow), category=categories.find(item=>item.methods.includes(method));
    if(!category)return;
    setGuideSetup(undefined);setRequestedRun(undefined);setResult(null);setAnalysisConfig(undefined);
    setAnalysisLaunch({datasetId:dataset.id,method,nonce:uuid(),workflow});setAnalysisCategory(category.id);go('statistics');
  };
  const activeAnalysis=useRef({selectedId,page,analysisCategory,analysisLaunch});
  activeAnalysis.current={selectedId,page,analysisCategory,analysisLaunch};
  async function analyzePreparedDataset(id:string,preparedConfig:AnalysisConfig,sourceId:string){
    const origin=activeAnalysis.current;
    if(origin.selectedId!==sourceId||(origin.page!=='statistics'&&origin.page!=='mining'))return;
    const items=await api<DatasetInfo[]>('/datasets');
    setDatasets(items);
    const prepared=items.find(item=>item.id===id);
    const source=items.find(item=>item.id===sourceId);
    if(!prepared)throw new Error(t('Could not open the prepared dataset.'));
    const active=activeAnalysis.current;
    if(active.selectedId!==origin.selectedId||active.page!==origin.page||active.analysisCategory!==origin.analysisCategory)return;
    await new Promise<void>((resolve,reject)=>{
      latestChart.current.confirmChartLeave(()=>{
        setRequestedRun(undefined);
        setGuideSetup(undefined);
        setResult(null);
        setAnalysisLaunch({datasetId:id,method:preparedConfig.method,nonce:uuid(),preparedConfig,
          ...(active.analysisLaunch?.method===preparedConfig.method?{workflow:active.analysisLaunch.workflow,sequence:active.analysisLaunch.sequence}:{})});
        setSelectedId(id);
        const rowsKnown=typeof source?.rows==='number'&&Number.isFinite(source.rows)&&typeof prepared.rows==='number'&&Number.isFinite(prepared.rows);
        setNotice(rowsKnown
          ?tr`Prepared dataset “${prepared.name}”: ${number(source!.rows)} rows before, ${number(prepared.rows)} rows after. Review the inputs before running the analysis.`
          :tr`Prepared dataset “${prepared.name}” is ready. Review the inputs before running the analysis.`);
        resolve();
      },()=>reject(new Error(t('Application cancelled.'))));
    });
  }
  const openAnalysis=(run:{id:string;dataset_id:string;method:string})=>confirmChartLeave(()=>{setGuideSetup(undefined);setAgentOpen(false);changeDataset(run.dataset_id);setAnalysisCategory(categories.find(c=>c.methods.includes(run.method as never))?.id||'descriptive');setRequestedRun({id:run.id,datasetId:run.dataset_id});navigate('statistics');});
  const resetWorkspaceScroll=useWorkspaceScrollReset();
  function go(next:Page){
    if(next===page || next==='builder' || next==='statistics' || next==='mining')navigate(next);
    else confirmChartLeave(()=>navigate(next));
  }
  function navigate(next:Page){
    if (page === 'dashboard' && next !== 'dashboard') {
      const url = new URL(window.location.href);
      url.searchParams.delete('board');
      url.searchParams.delete('shared');
      window.history.replaceState(window.history.state, '', url);
    }
    if(next!=='modeler'){setRecipeToEdit(undefined);setPrepColumn(undefined);}
    resetWorkspaceScroll();
    setAnalysisOrigin(undefined);
    pageTouched.current = true;
    setPage(next);
    setPresenting(false);
    setMobileMenu(false);
    setShowExport(false);
  }
  function inspectFromAnalysis() {
    if (!selectedId || (page !== 'statistics' && page !== 'mining')) return;
    go('data');
    setAnalysisOrigin({datasetId: selectedId, page, category: analysisCategory});
  }
  function resumeAnalysis() {
    if (!analysisOrigin || analysisOrigin.datasetId !== selectedId) return;
    setAnalysisCategory(analysisOrigin.category);
    go(analysisOrigin.page);
  }
  function summarizeDataset(id:string, column?:string) {
    if (column || (analysisLaunch?.datasetId===id && analysisLaunch.column) || dataset?.id!==id || analysisConfig?.method!=='descriptive') {
      setResult(null);
      setAnalysisConfig(undefined);
      setAnalysisLaunch({datasetId:id, method:'descriptive', nonce:uuid(),column});
    }
    setSelectedId(id);
    goAnalysis('descriptive');
  }
  function openExplorationChart(column?:string) {
    if (column && dataset) {
      const field=dataset.columns.find(item=>item.name===column);
      const next=field&&distributionChart(field);
      if (!next) return;
      setBuilderSelection(null);
      setConfig(next);
    }
    setEditing(null);
    go('builder');
  }
  const saveProfile=(value:Profile)=>{setProfile(value);applyProfile(value);setAutoAgent(value.preferences.auto_recommend);};
  useEffect(()=>{
    const controller=new AbortController();setProfileError('');
    api<Profile>('/me',{signal:controller.signal}).then(server=>{
      const value=withPendingTheme(server);
      saveProfile(value);
      if(value.preferences.theme!==server.preferences.theme)savePreference({theme:value.preferences.theme},server);
      else clearPendingTheme(value.preferences.theme);
      if(!profileLoaded.current&&!pageTouched.current&&!new URLSearchParams(location.search).has('board')&&!new URLSearchParams(location.search).has('shared'))setPage(value.preferences.default_page);
      profileLoaded.current=true;
    }).catch(e=>{if(!controller.signal.aborted)setProfileError(e.message);});
    return()=>controller.abort();
  },[profileRetry]);
  function savePreference(patch:Partial<Preferences>,owner=profile){
    if(patch.theme)markPendingTheme(patch.theme,owner);
    const write=async()=>{
      const current=await api<Profile>('/me');
      return api<Profile>('/me',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({display_name:current.display_name,preferences:{...current.preferences,...patch},revision:current.revision})});
    };
    preferenceWrites.current=preferenceWrites.current.catch(()=>{}).then(async()=>{
      // A save interrupted by a reload can still land between the read and the write.
      const value=await write().catch(error=>{if(error instanceof ApiError&&error.status===409)return write();throw error;});
      if(patch.theme)clearPendingTheme(patch.theme);
      saveProfile(withPendingTheme(value));
    }).catch(e=>{
      // A rejected choice is final. A lost connection or server error keeps it for the next load.
      if(patch.theme&&e instanceof ApiError&&e.status<500)clearPendingTheme(patch.theme);
      setNotice(tr`계정 설정을 저장하지 못했습니다: ${e.message}`);
    });
  }
  useEffect(() => {
    api<DatasetInfo[]>('/datasets').then(items => { setDatasets(items); if (items[0]) setSelectedId(items[0].id); }).catch(error => setError(error.message)).finally(() => setBusy(false));
  }, []);
  useEffect(() => {
    if (!selectedId) {setDataset(null);setSavedChart(undefined);setResult(null);setAnalysisConfig(undefined);loadedId.current='';return;}
    const controller = new AbortController();
    const changedDataset = loadedId.current !== selectedId;
    if (changedDataset) { setDataset(null); setResult(null); setAnalysisConfig(undefined); }
    setError('');
    api<Dataset>(`/datasets/${selectedId}`, { signal: controller.signal }).then(value => { if (controller.signal.aborted) return; setDataset(value);
      if (changedDataset) {
        const baseline={datasetId:value.id,config:defaults(value),selection:null,editing:null};
        setSavedChart({draft:baseline,key:chartDraftKey(baseline,null)});
        setConfig(proposedConfig.current?.datasetId === value.id ? proposedConfig.current.config : baseline.config);
        proposedConfig.current = null;
      }
      loadedId.current = selectedId; }).catch(error => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [selectedId, selectedVersion]);

  useEffect(() => { if (!notice) return; const timer = setTimeout(() => setNotice(''), 6000); return () => clearTimeout(timer); }, [notice]);
  useEffect(() => { const close = (event: KeyboardEvent) => { if (event.key === 'Escape') { setShowExport(false); setShowHelp(false); setMobileMenu(false); } }; window.addEventListener('keydown', close); return () => window.removeEventListener('keydown', close); }, []);
  const refreshList = useCallback(async () => {
    const items=await api<DatasetInfo[]>('/datasets');
    setDatasets(items);
    const current=latestChart.current;
    const id=items[0]?.id||'';
    if(current.selectedId!==id&&!items.some(item=>item.id===current.selectedId))current.confirmChartLeave(()=>changeDataset(id));
  }, []);
  const hasManagedSources = datasets.some(item => item.managed_source);
  useEffect(() => {
    if (!hasManagedSources) return;
    let alive = true, polling = false, failures = 0, timer = 0;
    const controller = new AbortController();
    const schedule = () => { if (alive) timer = window.setTimeout(() => void poll(), pollDelay(failures)); };
    const poll = async () => {
      if (document.hidden || polling) { schedule(); return; }
      polling = true;
      try { const items = await api<DatasetInfo[]>('/datasets', { signal: controller.signal }); failures = 0; if (alive) setDatasets(previous=>retainSnapshot(previous,items)); }
      catch { /* Preserve the last known version; failed reads do not prove freshness. */ if (!controller.signal.aborted) failures += 1; }
      finally { polling = false; schedule(); }
    };
    const onVisible = () => { if (document.hidden || polling) return; window.clearTimeout(timer); void poll(); };
    schedule();
    document.addEventListener('visibilitychange', onVisible);
    return () => { alive = false; controller.abort(); window.clearTimeout(timer); document.removeEventListener('visibilitychange', onVisible); };
  }, [hasManagedSources]);
  const uploadInFlight = useRef(false);
  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]; event.target.value = '';
    if (!file) return;
    await uploadDatasetFile(file);
  }
  async function uploadDatasetFile(file: File): Promise<true | string> {
    if (busy || mode === 'loading' || uploadInFlight.current) return t('An upload is already in progress.');
    if (!/\.(csv|json|jsonl|ndjson|parquet|xlsx|xls)$/i.test(file.name)) { const message = t('Choose a CSV, JSON, JSONL, Parquet or Excel file.'); setError(message); return message; }
    if (!file.size) { const message = t('The selected file is empty.'); setError(message); return message; }
    if (file.size > 5 * 1024 ** 3) { const message = t("5 GiB보다 큰 파일은 데이터 관리의 서버 파일 가져오기를 사용해 주세요."); setError(message); return message; }
    uploadInFlight.current = true;
    setBusy(true); setError('');
    const version = ++requestVersion.current;
    const uploadWorkspace=selectedWorkspace();
    try {
      const initial = await uploadFile(file, undefined, (done, total) => setNotice(tr`업로드 ${Math.round(done / total * 100)}%`));
      const job = await waitJob(initial, () => setNotice(t("서버에서 파일을 처리 중입니다. 데이터 관리에서 작업 상태를 확인할 수 있습니다.")));
      // The list already contains the name, row count and published version.
      // Let the selection effect fetch the full profile only once.
      const items = await api<DatasetInfo[]>('/datasets');
      if (version !== requestVersion.current || uploadWorkspace!==selectedWorkspace()) return t('The workspace changed during upload. Refresh the dataset list to find the result.');
      const value = items.find(item=>item.id===job.result?.dataset_id);
      if (!value) throw new Error(t('Dataset unavailable'));
      setDatasets(items);
      latestChart.current.confirmChartLeave(()=>{
        setUploadFocus(page==='management'||page==='builder'?{workspace:uploadWorkspace,datasetId:value.id,version:value.managed_source?.current_version_id||value.id,page}:undefined);
        setRecommendation({id:value.id,name:value.name,nonce:Date.now()});
        changeDataset(value.id);
        setImportedDatasetId(value.id);
      });
      setNotice(tr`${value.name} · ${value.rows.toLocaleString(locale())}행을 불러왔습니다.`);
      return true;
    } catch (error) { const message = error instanceof Error ? error.message : t("파일 업로드 실패"); setError(message); return message; }
    finally { uploadInFlight.current = false; if (version === requestVersion.current) setBusy(false); }
  }
  const updateBoard = (value: Board) => {if(value.widgets.length>MAX_BOARD_WIDGETS){setError(t('A dashboard supports up to 100 widgets.'));return false;}setBoards(previous => previous.map(item => item.id === value.id && item.role !== 'viewer' ? value : item));return true;};
  function createBoard() {
    confirmChartLeave(()=>{
      const value = {id:uuid(),name:tr`새 대시보드 ${boards.length + 1}`,widgets:[]};
      setBoards(previous=>[...previous,value]);
      setBoardId(value.id);
      navigate('dashboard');
    });
  }
  const canSendChart=!!dataset&&dataset.id===selectedId&&mode!=='loading'&&board.role!=='viewer';
  async function sendCharts(configs:ChartConfig[]) {
    if (!canSendChart||!dataset||chartSaveLock.current) return false;
    if (!configs.length) throw new Error(t('Finish setting up the chart before sending it.'));
    const existing=editing?board.widgets.find(widget=>widget.id===editing):undefined;
    if(board.widgets.length+configs.length-Number(!!existing)>MAX_BOARD_WIDGETS)
      throw new Error(t('A dashboard supports up to 100 widgets.'));
    const widgets:Widget[]=configs.map(config=>({id:uuid(),datasetId:dataset.id,config,wide:false,placed:false}));
    const nextWidgets=existing
      ? board.widgets.map(widget=>widget.id===existing.id?{...widget,config:configs[0]}:widget)
      : [...board.widgets,...widgets];
    const fullDraft=!builderBatch||chartSettingsKey(builderCharts)===chartSettingsKey(configs);
    const sent=builderBatch?draft:{...draft,config:configs[0]};
    chartSaveLock.current=true;
    setChartSaving(true);
    try {
      await persistBoard({...board,widgets:nextWidgets});
      if(fullDraft){
        setSavedChart(current=>current?.draft.datasetId===sent.datasetId
          ? {draft:sent,key:chartDraftKey(sent,builderBatch?configs:null)} : current);
        if(!builderBatch&&latestChart.current.draft===draft&&sent.config!==config)setConfig(sent.config);
      }
      setDestination({boardId:board.id,widgetId:existing?.id??widgets[0].id});
      setNotice(configs.length===1?tr`“${configs[0].title}” 차트를 ${board.name}의 미배치 위젯에 보냈습니다.`:tr`Sent ${widgets.length} charts to the dashboard.`);
      return true;
    } finally {
      chartSaveLock.current=false;
      setChartSaving(false);
    }
  }
  function saveCharts(configs:ChartConfig[]){
    void sendCharts(configs).catch(error=>setError(error.message));
  }
  async function sendChartAndContinue(){
    const next=pendingChartLeave.current;
    if(!next)return;
    const configs=builderBatch?builderCharts:[config];
    setChartLeaveError('');
    try {
      if(configs.some(item=>!item.metric&&chartInputIssues(item,dataset).length))
        throw new Error(t('Finish setting up the chart before sending it.'));
      if(await sendCharts(configs)&&pendingChartLeave.current===next&&latestChart.current.key===draftKey){
        clearChartLeave();
        next.continue();
      }
    } catch(error) {
      if(pendingChartLeave.current===next)setChartLeaveError(error instanceof Error?error.message:String(error));
    }
  }
  const activeBuilderConfig=builderSelection?.charts?builderCharts[builderSelection.active_index||0]||config:config;
  const latestAgentWorkspace=useRef({page,board,selectedId,config,mode,builderSelection});
  latestAgentWorkspace.current={page,board,selectedId,config,mode,builderSelection};
  async function applyProposal(proposal: AgentProposal, target: 'builder' | 'board' | 'current', signal?:AbortSignal) {
    signal?.throwIfAborted();
    const shouldConfirm=proposal.type==='dashboard'||proposal.type==='set_filters'
      ||proposal.type==='update_chart'&&!proposal.board_id
      ||proposal.type==='app_action'&&!!proposal.app_action&&(
        !!proposal.app_action.dataset_id&&proposal.app_action.dataset_id!==selectedId
        ||proposal.app_action.dialog==='delete_dataset'&&proposal.app_action.dataset_id===selectedId
        ||!proposal.app_action.settings&&!proposal.app_action.dialog&&proposal.app_action.page!==page);
    if(shouldConfirm){
      return new Promise<void>((resolve,reject)=>{
        confirmChartLeave(restored=>void applyConfirmedProposal(proposal,target,signal,restored).then(resolve,reject),
          ()=>reject(new Error(t('Application cancelled.'))));
      });
    }
    return applyConfirmedProposal(proposal,target,signal);
  }
  async function applyConfirmedProposal(proposal: AgentProposal, target: 'builder' | 'board' | 'current', signal?:AbortSignal, restored?:ChartDraft) {
    signal?.throwIfAborted();
    if(proposal.type==='app_action'&&proposal.app_action){
      const action=proposal.app_action;
      if(action.analysis_guidance||action.analysis_method){
        if(action.page!=='statistics'||action.analysis_category!=='guide'||!action.analysis_guidance||action.settings||action.dialog||action.board_id)
          throw new Error(t('Invalid analysis guide path.'));
        const path=walkGuide(analysisCatalog.guidance as GuideSpec,action.analysis_guidance.answers);
        const method=action.analysis_method;
        const datasetId=action.dataset_id??selectedId;
        if(method&&(!action.dataset_id||path.node.kind!=='result'||!path.node.recommendations.some(item=>item.method===method)||
          !availableAnalysisMethods.some(id=>id===method)))throw new Error(t('This method is not available on the connected server.'));
        if(action.dataset_id&&action.dataset_id!==selectedId)changeDataset(action.dataset_id);
        setGuideSession({datasetId,answers:path.answers});
        setGuideContext({datasetId,node_id:path.node_id,answers:path.answers});
        if(method)chooseGuidedAnalysis(method as AnalysisMethod,datasetId);
        else showAnalysis('guide');
        return;
      }
      if(action.dataset_id&&action.dataset_id!==selectedId)changeDataset(action.dataset_id);
      if(action.board_id){await reloadBoards();setBoardId(action.board_id);}
      if(action.dialog==='delete_dataset'&&action.dataset_id){setDeleteTarget(await api<DatasetInfo>(`/datasets/${action.dataset_id}`));}
      else if(action.dialog==='delete_dashboard'&&action.board_id){const found=(await api<Board[]>('/dashboards')).find(item=>item.id===action.board_id);if(!found)throw new Error(t('Dashboard unavailable.'));setDeleteBoardTarget(found);}
      else if(action.settings){openSettings(action.settings);}
      else if(action.page==='home')leaveWorkspace();
      else if(action.analysis_category)showAnalysis(action.analysis_category);
      else navigate(action.page as Page);
      return;
    }
    if ((page==='dashboard' && board.role === 'viewer') || mode === 'loading') throw new Error(t("조회 권한에서는 제안을 적용할 수 없습니다."));
    if(proposal.type==='preparation'||proposal.type==='sql_tuning')throw new Error(t("데이터 전처리 화면의 AI 전처리 추천에서 적용하세요."));
    const writesBoard=proposal.type!=='dashboard' && !(proposal.type==='update_chart'&&!proposal.board_id) && !(proposal.type==='chart'&&(target==='builder'||(target==='current'&&page!=='dashboard')));
    if(writesBoard&&board.role==='viewer')throw new Error(t('조회 권한에서는 제안을 적용할 수 없습니다.'));
    assertProposalCurrent(proposal,{board,page,datasetId:selectedId,config:activeBuilderConfig,builderBatch:builderCharts.length?{charts:builderCharts,active_index:builderSelection?.active_index||0,mode:builderSelection?.charts?'collection':'template'}:undefined});
    let widgetIndex=0;const newWidgetId=()=>proposal.application_id?`agent-${proposal.application_id}-${widgetIndex++}`:uuid();
    if (proposal.type === 'update_chart' && !proposal.board_id) {
      const selection=restored?restored.selection:builderSelection;
      const baseConfig=restored?.config??config;
      const currentCharts=restored?builderSelectionCharts(selection,dataset,baseConfig,refreshAutomaticTitle):builderCharts;
      const replacement={...proposal.charts[0]};
      if((currentCharts.length>1||selection?.charts)&&replacement.metric)throw new Error(t('Open mixed-dataset or metric collections in a dashboard.'));
      if(selection?.charts&&currentCharts.length){
        const index=builderSelection?.active_index??selection.active_index??0;
        const charts=currentCharts.map((chart,position)=>position===Math.min(index,currentCharts.length-1)?replacement:chart);
        setBuilderSelection({...selection,charts});
        setConfig(charts[0]);
      }else{
        if(selection&&currentCharts.length&&replacement.y!==baseConfig.y){
          if(currentCharts.slice(1).some(chart=>chart.y===replacement.y))throw new Error(t('This Y column is already selected. Edit its chart instead.'));
          setBuilderSelection({...selection,names:currentCharts.map((chart,index)=>index===0?replacement.y:chart.y)});
        }
        setConfig(replacement);
      }
      setNotice(t("빌더 차트를 수정했습니다."));
      return;
    }
    if (proposal.type.startsWith('update_') || proposal.type === 'set_filters') {
      if(proposal.type === 'set_filters') {setAgentFilter({datasetId:proposal.dataset_id,filters:proposal.filters || [],nonce:Date.now(),widgetId:proposal.widget_id,boardId:board.id});navigate('dashboard');setNotice(t("연동 필터를 적용했습니다."));return;}
      if(proposal.type === 'update_chart') {const current = board.widgets.find(w => w.id === proposal.widget_id);if(!current || current.datasetId !== proposal.dataset_id) throw new Error(t("수정할 차트를 찾을 수 없습니다.")); await persistBoard({...board,widgets:board.widgets.map(w => w.id === current.id ? {...w,config:{...proposal.charts[0]}} : w)},signal);setNotice(t("차트 설정을 수정했습니다."));return;}
      const updated=patchBoardWidgets(board,proposal.widget_updates || []);
      const additions=proposalWidgets(proposal,newWidgetId,true,updated);
      await persistBoard({...board,name:proposal.title,widgets:[...updated,...additions]},signal);
      setNotice(t('AI 제안을 적용했습니다.'));return;
    }
    if (target === 'builder' || (target==='current' && proposal.type==='chart' && page!=='dashboard')) { const value = await api<Dataset>(`/datasets/${proposal.dataset_id}`,{signal}); signal?.throwIfAborted(); const latest=latestAgentWorkspace.current;
      if(latest.page!==page||latest.selectedId!==selectedId||latest.board.id!==board.id||JSON.stringify(latest.config)!==JSON.stringify(config)||JSON.stringify(latest.builderSelection)!==JSON.stringify(builderSelection)||latest.mode==='loading')throw new Error(t('The screen changed or automatic application is unavailable. Review and apply the proposal manually.'));
      if(proposal.analysis_widgets?.length||proposal.report_notes?.length)throw new Error(t('Open reports with analysis or text widgets in a dashboard.'));
      let nextSelection:BuilderSelection|null;
      try{nextSelection=builderProposalSelection(proposal.charts,value.id,proposal.chart_dataset_ids);}catch(error){throw new Error(t(error instanceof Error?error.message:'Application failed.'));}
      return new Promise<void>((resolve,reject)=>{
        latestChart.current.confirmChartLeave(()=>{
          if(signal?.aborted){reject(signal.reason);return;}
          setBuilderSelection(nextSelection);
          proposedConfig.current=loadedId.current===value.id?null:{datasetId:value.id,config:proposal.charts[0]};
          setSelectedId(value.id);
          setDataset(value);
          setEditing(null);
          navigate('builder');
          setConfig(proposal.charts[0]);
          if(target!=='current')setAgentOpen(false);
          resolve();
        },()=>reject(new Error(t('Application cancelled.'))));
      });
    }
    if (proposal.type === 'dashboard') { const next: Board = {id:proposal.application_id?`agent-${proposal.application_id}`:uuid(),name:proposal.title,widgets:proposalWidgets(proposal,newWidgetId,true)}; const saved=await persistBoard(next,signal,true);setBoardId(saved.id);navigate('dashboard'); }
    else {const additions=proposalWidgets(proposal,newWidgetId,target==='current',board.widgets);await persistBoard({...board,widgets:[...board.widgets,...additions]},signal);if(target==='current'&&additions[0])setDestination({boardId:board.id,widgetId:additions[0].id});}
    setNotice(t("AI 제안을 적용했습니다."));
  }
  const [exportPending,setExportPending]=useState(false);
  const exportBusy=useRef(false),exportScope=useRef('');
  exportScope.current=useMemo(()=>JSON.stringify([page,presenting,board.id,board.name,board.widgets,activeFilters]),[page,presenting,board.id,board.name,board.widgets,activeFilters]);
  async function exportBoardPDF() {
    const node=document.getElementById('dashboard-export');
    if(!node||exportBusy.current)return;
    exportBusy.current=true;setExportPending(true);const scope=exportScope.current;
    const reading=!!node.querySelector('.report-reading');
    const assertCurrent=()=>{if(exportScope.current!==scope||reading!==!!node.querySelector('.report-reading'))throw new Error(t('The dashboard changed while exporting. Try again.'));};
    setShowExport(false);setNotice(t('Preparing the dashboard for printing…'),'info');
    try{
      await waitForDashboardReady(node,assertCurrent);
      await document.fonts.ready;
      await new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()));
      await waitForDashboardReady(node,assertCurrent);
      assertCurrent();
      if(node.querySelector('.loading,[aria-busy="true"]'))throw new Error('Widgets are still loading. Try exporting again when they are ready.');
      if(node.querySelector('[role="alert"]'))throw new Error('Resolve widget errors before exporting.');
      window.print();setNotice('');
    }catch(error){setNotice(t(error instanceof Error?error.message:'Widgets are still loading. Try exporting again when they are ready.'),'warning');}
    finally{exportBusy.current=false;setExportPending(false);}
  }
  async function exportBoardPNG() {
    const node = document.getElementById('dashboard-export');
    if (!node||exportBusy.current) return;
    exportBusy.current=true;setExportPending(true);const scope=exportScope.current;
    const reading=!!node.querySelector('.report-reading');
    const assertCurrent=()=>{if(exportScope.current!==scope||reading!==!!node.querySelector('.report-reading'))throw new Error(t("The dashboard changed while exporting. Try again."));};
    const stage = node.querySelector<HTMLElement>('.canvas-stage');
    const world = node.querySelector<HTMLElement>('.canvas-world');
    setShowExport(false); setNotice(t("대시보드 이미지를 생성하고 있습니다…"),'info');
    try {
      const bounds = reading?{x:0,y:0,w:node.clientWidth,h:node.scrollHeight}:canvasBounds(board.widgets);
      const minX = bounds.x, minY = bounds.y;
      const width = Math.max(reading?320:800, bounds.w), height = Math.max(500, bounds.h);
      if (width > 8192 || height > 8192) throw new Error(t("캔버스가 이미지 최대 범위를 초과했습니다. 배치를 나누어 내보내 주세요."));
      const previous = { node: node.style.width, width: stage?.style.width, height: stage?.style.height, overflow: stage?.style.overflow, transform: world?.style.transform };
      let uri: string;
      try {
        node.classList.add('exporting');node.dataset.pngExport='true';
        node.style.setProperty('--png-export-transform',`translate(${-minX}px, ${-minY}px) scale(1)`);
        node.style.setProperty('--png-export-width',`${width}px`);node.style.setProperty('--png-export-height',`${height}px`);
        node.style.width = `${width}px`;
        if(reading&&node.scrollHeight>8192)throw new Error(t("캔버스가 이미지 최대 범위를 초과했습니다. 배치를 나누어 내보내 주세요."));
        if (stage && world) { stage.style.width = `${width}px`; stage.style.height = `${height}px`; stage.style.overflow = 'visible'; world.style.transform = `translate(${-minX}px, ${-minY}px) scale(1)`; }
        try{await waitForDashboardReady(node,assertCurrent);}catch(error){throw new Error(t(error instanceof Error?error.message:'Widgets are still loading. Try exporting again when they are ready.'));}
        if(node.scrollHeight>8192)throw new Error(t("캔버스가 이미지 최대 범위를 초과했습니다. 배치를 나누어 내보내 주세요."));
        uri = await toPng(node, {
          pixelRatio: Math.max(width, height) > 4096 ? 1 : 2,
          backgroundColor: getComputedStyle(document.documentElement).getPropertyValue('--canvas').trim() || getComputedStyle(document.body).backgroundColor,
          skipFonts: true,
          filter: item => !(item instanceof HTMLElement && item.dataset.exportIgnore === 'true'),
          onCloneNode: (source, clone) => {
            // Preserve the font sizing previously applied by html-to-image 1.x.
            const fontSize = getComputedStyle(source).fontSize;
            if (fontSize.endsWith('px')) {
              clone.style.fontSize = `${Math.floor(Number.parseFloat(fontSize)) - 0.1}px`;
            }
          },
        });
      } finally {
        node.classList.remove('exporting');delete node.dataset.pngExport;
        for(const key of ['--png-export-transform','--png-export-width','--png-export-height'])node.style.removeProperty(key);
        node.style.width = previous.node;
        if (stage && world) { stage.style.width = previous.width || ''; stage.style.height = previous.height || ''; stage.style.overflow = previous.overflow || ''; world.style.transform = previous.transform || ''; }
      }
      assertCurrent();const a = document.createElement('a'); a.download = `${board.name}.png`; a.href = uri; a.click(); setNotice(t("대시보드 PNG를 내보냈습니다."));
    } catch (error) { setNotice(error instanceof Error ? error.message : t("이미지를 내보내지 못했습니다. 차트 로딩이 끝난 후 다시 시도해 주세요."),'warning'); } finally {exportBusy.current=false;setExportPending(false);}
  }
  async function exportBuilderImage(format:'png'|'svg'){
    const instance=chart.current;
    if(!instance)return;
    setShowExport(false);
    try {
      const {exportImage}=await import('./features/charts/ChartView');
      exportImage(instance,config.title,format);
    } catch(error){setError(error instanceof Error?error.message:t('이미지를 내보내지 못했습니다.'));}
  }
  useEffect(()=>{
    const navigate=(event:Event)=>{event.preventDefault();const {proposal,resolve,reject}=(event as CustomEvent).detail;void applyProposal(proposal,'current').then(resolve,reject);};
    const refresh=(event:Event)=>{event.preventDefault();const {operations,resolve,reject}=(event as CustomEvent).detail;void (async()=>{saveProfile(await api<Profile>('/me'));if(operations.some((value:string)=>value.startsWith('language.')))await api<LanguagePolicy>('/language').then(setLanguagePolicy);await refreshList();await reloadBoards();setModelsVersion(value=>value+1);window.dispatchEvent(new Event('prism:connections-changed'));})().then(resolve,reject);};
    window.addEventListener('prism-agent-app-action',navigate);window.addEventListener('prism-agent-service-changes',refresh);
    return()=>{window.removeEventListener('prism-agent-app-action',navigate);window.removeEventListener('prism-agent-service-changes',refresh);};
  });
  const excelIssue=dataset?excelExportIssue(dataset.rows,dataset.columns.length):null;
  const exportControl = <div className="dropdown"><button className={['dashboard','builder','statistics','mining'].includes(page)?'icon-button':'button dark'} aria-label={t("내보내기")} title={t("내보내기")} onClick={() => setShowExport(!showExport)} aria-expanded={showExport}><ArrowDownToLine size={16} />{!['dashboard','builder','statistics','mining'].includes(page)&&<>{t("내보내기")}<ChevronDown size={13} /></>}</button>{showExport && <><button className="menu-backdrop" aria-label={t("내보내기 메뉴 닫기")} onClick={() => setShowExport(false)} /><div className="dropdown-menu export-menu"><span className="menu-label">{t("원본 데이터 · 전체 행")}{dataset&&<span className="export-source" title={dataset.name}>{dataset.name}</span>}</span>{['csv', 'json', 'parquet', 'xlsx'].map(format => <button key={format} disabled={!dataset||(format==='xlsx'&&!!excelIssue)} title={format==='xlsx'&&excelIssue?t(excelIssue):undefined} onClick={() => { if (dataset) { setShowExport(false); setNotice(t("데이터 내보내기 처리 중…")); exportDataset(dataset.id, format, mode === 'cluster').then(() => setNotice(t("Download requested. Check your browser’s downloads."),'info')).catch(error => setError(error.message)); } }}><FileSpreadsheet size={14} />{format === 'xlsx' ? 'Excel (.xlsx)' : format.toUpperCase()}</button>)}
        {page === 'builder' && <><span className="menu-label">{t("현재 차트")}</span><button disabled={!chart.current} onClick={() => void exportBuilderImage('png')}>{t("PNG 이미지")}</button><button disabled={!chart.current} onClick={() => void exportBuilderImage('svg')}>{t("SVG 벡터 이미지")}</button><button onClick={() => { downloadJSON({ datasetId: selectedId, config }, 'chart-config.json'); setShowExport(false); }}>{t("차트 설정 JSON")}</button></>}
        {page === 'dashboard' && <><span className="menu-label">{t("현재 대시보드")}</span><button aria-busy={exportPending} disabled={exportPending||!board.widgets.some(item => item.placed !== false)} onClick={exportBoardPNG}>{t("대시보드 PNG")}</button><button onClick={() => { downloadJSON({ version: 1, ...board }, `${board.name}.json`); setShowExport(false); }}>{t("대시보드 설정 JSON")}</button><button aria-busy={exportPending} disabled={exportPending||!board.widgets.some(item => item.placed !== false)} onClick={exportBoardPDF}>{t("인쇄 / PDF 저장")}</button></>}
        {['statistics', 'mining'].includes(page) && <><span className="menu-label">{t("분석 결과")}</span><button disabled={!result} onClick={() => { downloadJSON(result, 'analysis-result.json'); setShowExport(false); }}>{t("전체 결과 JSON")}</button></>}
      </div></>}</div>;
  function leaveWorkspace(){
    requestAnimationFrame(()=>window.location.assign(homeHref(profile?.workspace)));
  }
  function openDatasetPage(id:string,next:Page){
    if(id===selectedId&&next===page)return;
    confirmChartLeave(()=>{
      if(id!==selectedId)changeDataset(id);
      navigate(next);
    });
  }
  function openBoard(id:string){
    confirmChartLeave(()=>{setBoardId(id);navigate('dashboard');});
  }
  function requestDatasetDelete(target:DatasetInfo){
    if(target.id===selectedId)confirmChartLeave(()=>setDeleteTarget(target));
    else setDeleteTarget(target);
  }
  const navigationPosition=profile?.preferences.navigation_position||'top';
  const showLibrary=profile?.preferences.show_library!==false;
  const searchShortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K';
  const workspaceName=profile?.workspace_name||profile?.workspace||t('워크스페이스');
  const mobileMenuButton=useRef<HTMLButtonElement>(null);
  const libraryFocus = useRef<{show: boolean; opener: Element | null} | null>(null);
  function changeLibraryVisibility(show: boolean) {
    libraryFocus.current = {show, opener: document.activeElement};
    setMobileMenu(show);
    savePreference({show_library: show});
  }
  useEffect(() => {
    const request = libraryFocus.current;
    if (!request || request.show !== showLibrary) return;
    libraryFocus.current = null;
    const frame = requestAnimationFrame(() => {
      if (document.activeElement !== document.body && document.activeElement !== request.opener) return;
      const target = showLibrary ? '.sidebar-library input[type=search]' : '.library-edge-handle';
      document.querySelector<HTMLElement>(target)?.focus({preventScroll: true});
    });
    return () => cancelAnimationFrame(frame);
  }, [showLibrary]);
  // Loading personal navigation can change both the menu position and the initial page.
  // Mount its keyboard controls once, in the layout the user will interact with.
  const functionMenu = profile || profileError
    ? <HierarchicalNavigation position={navigationPosition} page={page} category={analysisCategory}
        categories={categories} onPage={go} onPreviewPage={preloadVisualScreen} onAnalysis={goAnalysis} error={catalogError} retry={retryCatalog}/>
    : null;
  return <DatasetVersions.Provider value={versions}><PreparationChatHost.Provider value={{shell,visible:chatSurface==='preparation',open:()=>setChatSurface('preparation'),close:closePreparationChat}}><div ref={shell} data-navigation={navigationPosition} data-library={showLibrary} className={`app-shell ${page === 'dashboard' ? 'report-workspace' : ''} ${presenting ? 'presenting' : ''}`}>
    {!presenting&&<button data-library-shown={showLibrary} data-open={mobileMenu} className="library-edge-handle" aria-label={t("Show dataset and dashboard lists")} title={t("Show dataset and dashboard lists")} aria-expanded={false} onClick={()=>changeLibraryVisibility(true)}><ChevronRight size={17}/></button>}
    <a className="skip-link" href="#main-content">{t("Skip to main content")}</a>
    <input ref={fileInput} hidden tabIndex={-1} type="file" accept=".csv,.json,.jsonl,.ndjson,.parquet,.xlsx,.xls" onChange={upload} aria-label={t("데이터 파일 업로드")} disabled={busy || mode === 'loading'} />
    {(navigationPosition==='left'||showLibrary)&&<aside id="workspace-sidebar" className={`sidebar ${mobileMenu ? 'open' : ''}`} onKeyDown={event=>{
      if(mobileMenu&&event.key==='Escape'){
        setMobileMenu(false);
        mobileMenuButton.current?.focus();
      }
    }}>
      {navigationPosition==='left'&&functionMenu}
      {showLibrary&&<SidebarLibrary onHide={()=>changeLibraryVisibility(false)} onOpenDataset={openDatasetPage} onDeleteBoard={id=>{const target=boards.find(b=>b.id===id);if(target)setDeleteBoardTarget(target);}} datasets={datasets} boards={boards} page={page} selectedId={selectedId} boardId={boardId} disabled={busy||mode==='loading'} onDataset={selectDataset} onBoard={openBoard} onCreate={createBoard} onDelete={id=>{const target=datasets.find(item=>item.id===(id||selectedId));if(target)requestDatasetDelete(target);}} canDelete={!!profile?.can_manage_accounts}/>}
      {navigationPosition==='left'&&<div className="sidebar-bottom"><div className="local-info"><span className="status-dot" /><span>{mode === 'cluster' ? t("서버에 저장되는 워크스페이스") : t("로컬 서버에 저장되는 워크스페이스")}</span></div><button onClick={() => setShowHelp(true)}><CircleHelp size={17} />{t("시작 가이드")}<ArrowRight size={14} /></button><button className="profile profile-button" aria-label={t("프로필 및 설정")} onClick={()=>openSettings('profile')}><span className="avatar">{(profile?.display_name||t("나")).slice(0,2)}</span><div><strong>{profile?.display_name||t("내 프로필")}</strong><small>{profile?.role==='admin'?t("관리자 · 설정"):t("개인 설정")}</small></div><Settings2 size={16}/></button></div>}
    </aside>}
    <div className="workspace-body">
      <header className="topbar">
        {(navigationPosition==='left'||showLibrary)&&<button type="button" className="icon-button mobile-toggle" aria-label={mobileMenu?t('닫기'):t('메뉴 열기')} aria-expanded={mobileMenu} aria-controls="workspace-sidebar" ref={mobileMenuButton} onClick={()=>{
          setMobileMenu(!mobileMenu);
          if(!mobileMenu)requestAnimationFrame(()=>document.querySelector<HTMLElement>('#workspace-sidebar .navigation-category, #workspace-sidebar input[type=search]')?.focus());
        }}>
          {mobileMenu?<X size={18}/>:<Menu size={18}/>}
        </button>}
        <a className="workspace-home" href={homeHref(profile?.workspace)} onClick={event=>{
          if(!chartDirty||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
          event.preventDefault();
          confirmChartLeave(leaveWorkspace);
        }} aria-label={t('Home · switch workspace')} aria-describedby="workspace-current-name">
          <PrismBrand/>
          <span className="workspace-home-text">
            <strong id="workspace-current-name" title={workspaceName} dir="auto">{workspaceName}</strong>
            <span>{t('Home · switch workspace')}</span>
          </span>
        </a>
        {navigationPosition==='top'&&functionMenu}
        <div className="top-actions">
          <button type="button" className="workspace-search-trigger" aria-label={t('Search workspace')}
            title={t('Search workspace') + ' (' + searchShortcut + ')'} aria-haspopup="dialog" aria-expanded={searchOpen} aria-keyshortcuts="Control+K Meta+K"
            onClick={() => { setMobileMenu(false); setShowExport(false); setSearchOpen(true); }}>
            <Search size={16} aria-hidden="true"/><span>{t('검색')}</span>
            <kbd aria-hidden="true">{searchShortcut}</kbd>
          </button>
          <button className="button workspace-agent" disabled={!!board.shared && page === 'dashboard'} aria-label={t('AI 에이전트')} title={board.shared ? t("외부 공유에서는 저장된 AI 인사이트만 조회할 수 있습니다.") : t('AI 에이전트')} aria-expanded={!!chatSurface} onClick={() => {
            if(chatSurface){setAgentOpen(false);return;}
            setAgentWidgetId(undefined);
            if(page === 'dashboard' && !board.widgets.some(w => w.datasetId === selectedId)){
              const target=board.widgets.find(w => w.datasetId);
              if(target)setSelectedId(target.datasetId);
            }
            setAgentOpen(true);
          }}><Sparkles size={15}/><span>{t("AI 에이전트")}</span></button>
          <ThemeToggle onPreferenceChange={theme=>savePreference({theme:theme||'system'})}/>
          {navigationPosition==='left'&&<span className="private-label"><span className="status-dot"/>{syncState}</span>}
          <button className="icon-button help-button" aria-label={t('사용 가이드')} title={t('사용 가이드')} onClick={()=>setShowHelp(true)}><CircleHelp size={18}/></button>
          <button className="icon-button" aria-label={t('설정 열기')} title={t('설정 열기')} onClick={()=>openSettings('profile')}><Settings2 size={18}/></button>
        </div>
      </header>
      <main id="main-content" className={page==='builder'||analysisPage?'workbench-page':undefined} tabIndex={-1}>
        {page !== 'dashboard' && <header className="page-heading workspace-page-heading">
          <div className="workspace-page-identity">
            <div className="page-intro">
              <h1>{currentLabel}</h1>
              <HelpTip key={page + currentLabel} label={t('Page help')}>{t(pageHelp[page])}</HelpTip>
            </div>
            {(page === 'modeler' || page === 'builder' || analysisPage) && <div className="workspace-context" aria-label={t('Current workspace context')}>
              <Database size={13} aria-hidden="true"/><strong dir="auto" title={dataset?.name}>{dataset?.name || t('선택 없음')}</strong>
              {dataset && <small>{tx('{0}행 · {1}개 컬럼',[number(dataset.rows),dataset.columns.length])}</small>}
            </div>}
          </div>
          <div className="page-actions">
            {analysisPage && analysisCategory !== 'guide' && <button type="button" className="text-button" onClick={()=>goAnalysis('guide')}><CircleHelp size={15}/>{t('Choose by purpose')}</button>}
            {(page === 'data' || page === 'management') && dataset?.id===selectedId && !!selectedId && <button type="button" className="text-button" onClick={openGuideFromData}><FlaskConical size={15}/>{t('Choose an analysis')}</button>}
            {page !== 'relationships' && (page !== 'management' || !!dataset) && !(analysisPage && analysisCategory === 'guide') && exportControl}
          </div>
        </header>}
        {!presenting && (!showLibrary || navigationPosition === 'top') && <div className="workspace-resource-picker">
          {page === 'dashboard'
            ? <SelectField searchable label={t('대시보드')} value={boardId} options={boards.map(item=>({value:item.id,label:item.name}))} onChange={setBoardId}/>
            : <SelectField searchable label={t('데이터셋')} value={selectedId} options={datasets.map(item=>({value:item.id,label:item.name}))} onChange={selectDataset}/>}
        </div>}
      {readyRecommendation && !agentOpen && ['builder','data','management'].includes(page) && <div className="agent-recommendation"><Sparkles size={17}/><span>{tx("{0} 업로드 완료 · AI로 차트와 주요 컬럼을 찾아보세요.",[readyRecommendation.name])}</span><button className="button" onClick={() => setAgentOpen(true)}>{t("추천 받기")}</button><button className="icon-button" aria-label={t("추천 알림 닫기")} onClick={() => setRecommendation(undefined)}><X size={14}/></button></div>}
      {syncError && <div className="error-banner" role="alert"><span>{syncError}</span><button className="button" onClick={retrySync}>{t("저장 재시도")}</button><button className="button" onClick={reloadBoards}>{t("초안 보존 후 서버본 불러오기")}</button></div>}
      {error && <div className="error-banner" role="alert"><span>{error}</span><button className="icon-button" onClick={() => setError('')} aria-label={t("오류 닫기")}><X size={15} /></button></div>}
      {busy && <div className="busy-banner" role="status"><span className="pulse-dot" />{t("데이터를 불러오고 있습니다…")}</div>}
      {page !== 'dashboard' && !!dataset?.pinned_dependencies?.length && <section className="source-pin-note">
        <div className="context-help"><strong>{t('Source updates are not applied automatically to this dataset.')}</strong>
          <HelpTip label={t("생성 시점의 원본 버전에 고정된 파생 데이터셋")}>{t("원본 SQL 데이터셋이 갱신되어도 이 전처리·결합·가상 피벗 결과는 자동 갱신되지 않습니다. 새 데이터를 반영하려면 다시 생성하세요.")}</HelpTip>
        </div>
        <details><summary>{tx("고정된 원본 버전 {0}개",[dataset.pinned_dependencies.length])}</summary>
          {dataset.pinned_dependencies.map(item => <p key={`${item.dataset_id}:${item.version_id}`}>{datasets.find(source => source.id === item.dataset_id)?.name || item.dataset_id} · {item.version_id}</p>)}
        </details>
      </section>}
      {page === 'dashboard' && !board.shared && datasets.some(item => item.managed_source && board.widgets.some(widget => widget.datasetId === item.id)) && <details className="board-source-status"><summary>{tx("이 대시보드의 SQL 데이터 반영 상태 · 위젯별 조회 시점이 다를 수 있습니다{0}",[datasets.filter(item => item.managed_source && board.widgets.some(widget => widget.datasetId === item.id)).map(item => <span key={item.id} className={`badge ${item.managed_source?.status === 'failed' ? 'warning' : 'neutral'}`}>{item.name} · {sourceStatus(item.managed_source!)}</span>)])}</summary>{datasets.filter(item => item.managed_source && board.widgets.some(widget => widget.datasetId === item.id)).map(item => <ManagedSourcePanel key={item.id} source={item.managed_source!} onUpdated={refreshList} />)}</details>}
      {analysisPage&&analysisCategory==='guide'&&<DeferredView><AnalysisGuide dataset={dataset?.id===selectedId?dataset:null} answers={guideAnswers} descriptiveColumn={guideColumn} onChange={answers=>setGuideSession({datasetId:selectedId,answers,column:guideColumn})} onContext={recordGuideContext} onChoose={method=>chooseGuidedAnalysis(method,selectedId,guideColumn)} onExplore={inspectFromAnalysis} onManage={()=>go('management')} onRegressionSequence={launchRegressionSequence} onAnalysisSequence={launchAnalysisSequence} catalogReady={categories.length>0} availableMethods={availableAnalysisMethods} /></DeferredView>}
      {dataset&&analysisPage&&analysisCategory==='history'&&<AnalysisHistory datasetId={dataset.id} onOpen={openAnalysis}/>}
      {dataset&&<RetainedPanel key={`analysis:${dataset.id}`} active={analysisPage&&analysisCategory!=='history'&&analysisCategory!=='guide'}><DeferredView><Analysis initialPreparedConfig={currentAnalysisLaunch?.preparedConfig} onAnalyzePreparedDataset={analyzePreparedDataset} initialDescriptiveColumn={currentAnalysisLaunch?.column} initialGuidedComparison={currentAnalysisLaunch?.guidedComparison} initialRegressionSequence={currentAnalysisLaunch?.sequence} initialAnalysisSequence={currentAnalysisLaunch?.workflow} onAnalysisSequence={launchAnalysisSequence} availableMethods={availableAnalysisMethods} onRegressionSequence={launchRegressionSequence} guideSetup={guideSetup?.datasetId===dataset.id?guideSetup:undefined} guide={walkGuide(analysisCatalog.guidance as GuideSpec,guideAnswers)} onGuide={()=>goAnalysis('guide')} onPurpose={startPurpose} onExplore={inspectFromAnalysis} onChart={()=>{setEditing(null);go('builder');}} onConfig={setAnalysisConfig} key={`${dataset.id}:${currentAnalysisLaunch?.nonce??'default'}`} initialMethod={currentAnalysisLaunch?.method} category={category} requestedRun={requestedRun?.datasetId===dataset?.id?requestedRun.id:undefined} onRestored={method=>setAnalysisCategory(categories.find(c=>c.methods.includes(method))?.id||analysisCategory)} dataset={dataset} mining={page === 'mining'} onResult={setResult} shared={mode === 'cluster'} canSave={board.role !== 'viewer'} onOpenDataset={async id => { await refreshList(); latestChart.current.confirmChartLeave(()=>{changeDataset(id);navigate('builder');}); }} onSave={widget => { if(!canAddWidget(board.widgets)){setError(t('A dashboard supports up to 100 widgets.'));return;}updateBoard({ ...board, widgets: [...board.widgets, { ...widget, placed: false }] }); setDestination({boardId:board.id,widgetId:widget.id}); setNotice(tr`${widget.config.title} 결과를 ${board.name}의 미배치 위젯에 보냈습니다.`); }} /></DeferredView></RetainedPanel>}
      {relationshipsOpened&&profile&&<div hidden={page!=='relationships'}><DeferredView><RelationshipModel key={JSON.stringify([profile?.workspace,profile?.subject])} datasets={datasets} active={page==='relationships'} onManage={()=>go('management')} onCreated={async value=>{await refreshList();latestChart.current.confirmChartLeave(()=>{changeDataset(value.id);navigate('builder');setNotice(tr`${value.name}을 차트 빌더에서 열었습니다.`);});}}/></DeferredView></div>}
      {page === 'management' ? <DataManagement importedDatasetId={importedDatasetId} onImportRevealed={()=>setImportedDatasetId(undefined)} onSummarize={summarizeDataset} onConnections={profile?.can_manage_accounts?()=>{openSettings('connections');}:undefined} datasets={datasets} dataset={dataset} selectedId={selectedId} onSelect={id=>{setEditing(null);setSelectedId(id);}} onUpload={()=>fileInput.current?.click()} onFile={uploadDatasetFile} onDelete={setDeleteTarget} onCreated={async value=>{await refreshList();latestChart.current.confirmChartLeave(()=>{changeDataset(value.id);setImportedDatasetId(value.id);setNotice(tr`${value.name} 데이터셋이 준비되었습니다.`);});}} onExplore={id=>{setSelectedId(id);go('data');}} onPrepare={(id,edit)=>{setRecipeToEdit(edit?id:undefined);setSelectedId(id);go('modeler');}} shared={mode==='cluster'} refreshDatasets={refreshList} canDelete={!!profile?.can_manage_accounts} busy={busy||mode==='loading'}/> : page === 'relationships' ? null : page === 'modeler' ? <DeferredView><Modeler initialColumn={prepColumn?.datasetId===selectedId?prepColumn.name:undefined} onAnalyze={value=>{setSelectedId(value.id);setGuideSession({datasetId:value.id,answers:{}});goAnalysis('guide');}} recipeToEdit={recipeToEdit} clearRecipeToEdit={()=>setRecipeToEdit(undefined)} onSource={setSelectedId} shared={mode === 'cluster'} datasets={datasets} selectedId={selectedId} refreshDatasets={refreshList} onCreated={async value => { await refreshList(); latestChart.current.confirmChartLeave(()=>{changeDataset(value.id);navigate('builder');setNotice(tr`${value.name}을 차트 빌더에서 열었습니다.`);}); }} /></DeferredView> : page === 'dashboard' && dashboardPending ? <Loading/> : page === 'dashboard' ? <DeferredView><Dashboard onDestinationConsumed={id=>setDestination(current=>current?.boardId===board.id && current.widgetId===id ? null : current)} key={JSON.stringify([profile?.workspace,profile?.subject])} exportControl={exportControl} onDelete={()=>setDeleteBoardTarget(board)} destination={destination?.boardId===board.id?destination.widgetId:undefined} onSchedule={()=>{openSettings('reports');}} agentFilter={agentFilter} onAgent={widget => {if(board.shared)return;setAgentWidgetId(widget.id);setSelectedId(widget.datasetId);setAgentOpen(true);}} onContext={setActiveFilters} agentWidgetId={agentWidgetId} onChartDisplayScope={setChartDisplayScope} onPromptEvidence={setChartPromptEvidence} presenting={presenting} onPresentingChange={setPresenting} shared={mode === 'cluster'} board={board} datasets={datasets} update={updateBoard} add={() => { setEditing(null); go('builder'); }} create={createBoard} /></DeferredView> : analysisPage&&analysisCategory==='guide' ? null : !dataset && !selectedId ? <section className="panel onboarding"><div className="onboarding-art"><Database size={40} strokeWidth={1.2} /><span>+</span><BarChart3 size={40} strokeWidth={1.2} /></div><span className="eyebrow">{t("데이터로 시작하기")}</span><h2>{t("첫 번째 데이터를 불러오세요")}</h2><p>{t("파일을 올리고, 시각화하고, 분석하세요.")}<br />{t("CSV · JSON · Parquet · Excel을 지원합니다.")}</p><div className="button-row"><button className="button primary" disabled={busy || mode === 'loading'} onClick={() => fileInput.current?.click()}><Upload size={16} />{t("데이터 업로드")}</button><button className="button" onClick={()=>go('management')}>{t('Paste data or choose a connection')}</button></div><small>{t("파일 업로드 최대 5 GiB · 대용량은 서버 파일 가져오기 권장")}</small></section> : !dataset && selectedId ? <section className="panel"><Loading /></section> : page === 'builder' ? <DeferredView><Builder dataset={dataset} config={config} setConfig={setConfig} selection={builderSelection} onSelectionChange={setBuilderSelection} onSave={item=>saveCharts([item??config])} onSaveBatch={saveCharts} saving={chartSaving} boards={boards} boardId={boardId} setBoardId={setBoardId} editing={!!editing} onChart={value => { chart.current = value; }} /></DeferredView> : analysisPage ? null : dataset && <DataExploration onPrepare={name=>{setPrepColumn({datasetId:dataset.id,name});setRecipeToEdit(undefined);go('modeler');}} key={`explore:${dataset.id}`} dataset={dataset} onFocus={setExplorationFocus} onManage={()=>go('management')} onSummarize={column=>summarizeDataset(dataset.id,column)} onChart={openExplorationChart} onReturnToAnalysis={analysisOrigin?.datasetId===dataset.id ? resumeAnalysis : undefined}/>}
      </main>
    </div>
    {settingsOpen&&profile&&<DeferredView fallback={<SettingsLoading error="" retry={()=>{}} close={closeSettings}/>}><Settings initial={settingsInitial} onTabChange={onSettingsTabChange} canLeaveRef={canLeaveRef} reportBoardId={settingsInitial==='reports'?board.id:undefined} profile={profile} close={closeSettings} onSaved={value=>{clearPendingTheme();saveProfile(value);}} onOpenJobs={()=>{closeSettings();go('modeler');}} onModelsChanged={()=>setModelsVersion(n=>n+1)}/></DeferredView>}
    {settingsOpen&&!profile&&<SettingsLoading error={profileError} retry={()=>setProfileRetry(v=>v+1)} close={()=>closeSettings()}/> }
    {deleteBoardTarget&&<DeleteBoardDialog board={deleteBoardTarget} remove={deleteBoard} close={()=>setDeleteBoardTarget(null)} onDeleted={()=>{if(boardId===deleteBoardTarget.id)setBoardId(boards.find(b=>b.id!==deleteBoardTarget.id)?.id||'');setDeleteBoardTarget(null);setEditing(null);setNotice(t('휴지통으로 이동했습니다.'));}}/>}
    {deleteTarget&&<DeleteDatasetDialog dataset={deleteTarget} close={()=>setDeleteTarget(null)} onDeleted={ids=>{const remaining=datasets.filter(item=>!ids.includes(item.id));setDatasets(remaining);if(ids.includes(selectedId)){setSelectedId(remaining[0]?.id||'');setDataset(null);loadedId.current='';setResult(null);setEditing(null);}setDeleteTarget(null);setNotice(t('휴지통으로 이동했습니다.'));void reloadBoards();void refreshList().catch(error=>setError(error.message));}}/>}
    {agentOpen && !board.shared && <AgentHost onClose={()=>setAgentOpen(false)}>{(displayControls,headerControls)=><DeferredView><AgentPanel headerControls={headerControls} onServiceChange={refreshAppServices} displayControls={displayControls} consumeRecommendation={() => setRecommendation(undefined)} openModels={() => {openSettings('models');}} modelsVersion={modelsVersion} key={agentSessionKey} turns={agentSessions[agentSessionKey] || []} setTurns={action => setAgentSessions(previous => ({...previous,[agentSessionKey]: typeof action === 'function' ? action(previous[agentSessionKey] || []) : action}))} openAnalysis={openAnalysis} context={screenContext({uploadFocus,workspace:selectedWorkspace(),chartPromptEvidence:savedChartEvidence,explorationFocus,selectedDatasetId:selectedId,analysisSelection,chartDisplayScope,page,dataset:dataset?.id===selectedId?dataset:null,config:page==='builder'?activeBuilderConfig:config,builderCharts:page==='builder'?builderCharts:undefined,builderActiveIndex:builderSelection?.active_index,builderCollection:!!builderSelection?.charts,board,filters:activeFilters,currentResult:analysisView??undefined,analysis:analysisPage&&analysisCategory==='guide'?null:result,analysisConfig:analysisPage&&analysisCategory==='guide'?undefined:analysisConfig,analysisGuidance:analysisPage?(guideContext?.datasetId===selectedId?{node_id:guideContext.node_id,answers:guideContext.answers}:{node_id:'goal',answers:{}}):undefined,widgetId:page==='dashboard'&&board.widgets.some(widget=>widget.id===agentWidgetId)?agentWidgetId:undefined,analysisCategory:analysisPage?analysisCategory:undefined,navigationPath:[sectionLabel,currentLabel||page]})} saveAnalysis={widget => {if(board.role !== 'viewer'){if(!canAddWidget(board.widgets)){setError(t('A dashboard supports up to 100 widgets.'));return;}updateBoard({...board,widgets:[...board.widgets,widget]});setDestination({boardId:board.id,widgetId:widget.id});setNotice(t("분석 결과를 미배치 위젯에 추가했습니다."));}}} close={() => setAgentOpen(false)} apply={applyProposal} readonly={(page==='dashboard'&&board.role === 'viewer') || mode === 'loading'} recommendation={readyRecommendation} auto={autoAgent}/></DeferredView>}</AgentHost>}
    {destination && page!=='dashboard' && <div className="journey-action" role="status"><button className="button primary" onClick={()=>openBoard(destination.boardId)}>{t("Place in dashboard")}</button><button className="icon-button" aria-label={t("닫기")} onClick={()=>setDestination(null)}><X size={14}/></button></div>}
    {notice && <div className="toast" data-tone={noticeTone} role="status">{noticeTone==='warning'?<TriangleAlert size={18}/>:noticeTone==='info'?<Info size={18}/>:<CheckCircle2 size={18}/>}<span>{notice}</span><button className="icon-button" aria-label={t("알림 닫기")} onClick={() => setNotice('')}><X size={14} /></button></div>}
    {searchOpen && <WorkspaceSearch categories={categories} datasets={datasets} boards={mode === 'loading' ? [] : boards}
      onClose={() => setSearchOpen(false)} onOpen={destination => {
        setSearchOpen(false);
        if (destination.kind === 'dataset') openDatasetPage(destination.id,'data');
        else if (destination.kind === 'board') openBoard(destination.id);
        else if (destination.kind === 'analysis') goAnalysis(destination.id);
        else if (destination.kind === 'page') go(destination.id);
        if(!pendingChartLeave.current)requestAnimationFrame(() => document.getElementById('main-content')?.focus({preventScroll: true}));
      }}/>}
    {showHelp && <WorkspaceGuide hasDataset={!!dataset && dataset.id === selectedId} sharedWorkspace={mode === 'cluster'} close={() => setShowHelp(false)} navigate={next => {
      setShowHelp(false);
      if (next === 'guide') goAnalysis('guide');
      else go(next);
      if(!pendingChartLeave.current)requestAnimationFrame(() => document.getElementById('main-content')?.focus({preventScroll: true}));
    }}/>}
    {chartLeave&&<ChartDraftDialog close={keepEditing} discard={discardChart} send={()=>void sendChartAndContinue()} saving={chartSaving} canSend={canSendChart} error={chartLeaveError}/>}
  </div></PreparationChatHost.Provider></DatasetVersions.Provider>;
}
