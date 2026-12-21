import {PrepareAnalysisMissing} from './features/analytics/PrepareAnalysisMissing';
import {AnalysisSequenceStep} from './features/analytics/guidance/AnalysisSequences';
import type {AnalysisSequence} from './features/analytics/guidance/analysisSequencesState';
import {isRegressionCoefficientTable, regressionCoefficientTable, regressionCoefficientDetails} from './features/analytics/regressionPresentation';
import {descriptiveTable} from './features/analytics/descriptiveTable';
import {ResultInterpretation} from './features/analytics/ResultInterpretation';
import {hasOptionalAnalysisSettings,persistentAnalysisMethods} from './features/analytics/analysisOptionPolicy';
import {comparisonQuestion} from './features/analytics/guidance/comparisonMethods';
import {ComparisonQuestion} from './features/analytics/guidance/ComparisonQuestion';
import {AnalysisWorkflow} from './features/analytics/guidance/AnalysisWorkflow';
import {AnalysisFollowUps} from './features/analytics/AnalysisFollowUps';
import type {GuideAnswers,GuidePosition} from './features/analytics/guidance/guideGraph';
import {AnalysisPurposeEntry} from './features/analytics/guidance/AnalysisPurposeEntry';
import {RegressionSequenceStep} from './features/analytics/guidance/RegressionSequence';
import {regressionSequenceSetup,type RegressionSequenceInputs,type RegressionSequenceMethod} from './features/analytics/guidance/regressionSequenceState';
import {categoricalHypothesisReset} from './features/analytics/fundamentalInputs';
import {FundamentalTestSettings} from './features/analytics/FundamentalTestSettings';
import {analysisColumnOptions,unavailableReason} from './features/analytics/analysisAvailability';
import {AnalysisAvailabilityContext,useAnalysisAvailability} from './features/analytics/useAnalysisAvailability';
import {ResultReadingGuide} from './features/analytics/ResultReadingGuide';
import {analysisFeatureLabel} from './features/analytics/analysisInputLabels';
import {changedAnalysisSettings,resetAnalysisSettings} from './features/analytics/changedAnalysisSettings';
import {AdditionalModelOptions} from './features/analytics/AdditionalModelOptions';
import {AnalysisProgress} from './features/analytics/AnalysisProgress';
import {additionalIds,additionalFamily,additionalMethods} from './features/analytics/additionalMethods';
import {analysisFeatureLimit,descriptiveInitialFeatures,compatibleAnalysisFeatures,analysisRoleColumns,compatibleAnalysisGroup} from './features/analytics/featureSelectionPolicy';
import {analysisColumnMessage,analysisMetricLabel,pValueCellText,pValueMetricText} from './features/analytics/analysisPresentation';
import {DistributionDiagnosticReceipt} from './features/analytics/DistributionDiagnosticReceipt';
import {encodePositiveClass,decodePositiveClass,positiveClassOptions} from './features/analytics/classificationControls';
import {SurvivalReceipt} from './features/analytics/SurvivalReceipt';
import {diagnosticMetricText,diagnosticTable,diagnosticCellText} from './features/analytics/diagnosticPresentation';
import {InferenceEvidence,inferenceMetricText,inferenceTable,inferenceCellText} from './features/analytics/InferenceEvidence';
import {HotellingReferences} from './features/analytics/HotellingReferences';
import {DiagnosticPicker} from './features/analytics/DiagnosticPicker';
import {DiagnosticReceipt} from './features/analytics/DiagnosticReceipt';
import {selectDiagnostic} from './features/analytics/diagnosticSelection';
import {DensityReceipt,DensityPreflight} from './features/analytics/DensityReceipt';
import {BootstrapReceipt,BootstrapPreflight,bootstrapMetricText,bootstrapTablePresentation,bootstrapCellText} from './features/analytics/bootstrapPresentation';
import {AgglomerativeReceipt,AgglomerativePreflight,type AgglomerativeValidation} from './features/analytics/AgglomerativeReceipt';
import {agglomerativeTablePresentation} from './features/analytics/agglomerativePresentation';
import {seasonalTablePresentation} from './features/analytics/seasonalPresentation';
import {DecompositionReceipt,SeriesPreflight,ForecastReceipt} from './features/analytics/SeriesReceipt';
import {GroupMeans} from './features/analytics/GroupMeans';
import {WelchReceipt,WelchPreflight,type WelchCheck} from './features/analytics/WelchReceipt';
import {welchTablePresentation,welchMetricText,welchCellText} from './features/analytics/welchPresentation';
import {KsReceipt,KsGroupOrder} from './features/analytics/KsReceipt';
import {ksCellText,ksMetricText,ksTablePresentation,type KsGroup} from './features/analytics/ksPresentation';
import {MixtureReceipt} from './features/analytics/MixtureReceipt';
import {FisherInference} from './features/analytics/FisherInference';
import {confidenceOptions,fisherLimitedMetric,fisherMetricText} from './features/analytics/fisherPresentation';
import {allMutualInformationPredictors,analysisPayload,changeCategoricalRole,hasRequiredAnalysisFeatures} from './features/analytics/categoricalInputs';
import {HelpTip} from './features/inputs/HelpTip';
import {NumericParameter} from './features/analytics/NumericParameter';
import {AnalysisNotes} from './features/analytics/AnalysisNotes';
import {hasIncompleteNumbers,analysisValidationToken,analysisDatasetToken} from './features/analytics/numericValidity';
import {AppliedParameters} from './features/analytics/AppliedParameters';
import {ScopeReceipt} from './features/analytics/ScopeReceipt';
import {OrderColumns} from './features/analytics/OrderColumns';
import {AnalysisRows} from './features/analytics/AnalysisRows';
import { supportTable } from './features/analytics/inputSupport';
import { EvaluationDetails } from './features/analytics/EvaluationDetails';
import { randomHoldoutMethods } from './features/analytics/evaluation';
import {ColumnResults} from './features/analytics/ColumnResults';
import {initialColumnResultView,selectedColumnIndex} from './features/analytics/columnResults';
import {AnalysisScope,type ExecutionScope} from './features/analytics/AnalysisScope';
import {ToolbarDisclosure} from './features/workbench/ToolbarDisclosure';
import {useContextMenu} from './features/context-menu/ContextMenu';
import type { AnalysisCategory } from './features/navigation/WorkspaceNavigation';
import { AnalysisOptions, classifiers } from './features/analytics/AnalysisOptions';
import { ScenarioPanel } from './features/analytics/ScenarioPanel';
import { AnalysisCompare } from './AnalysisCompare';
import { ResultBasisView } from './ResultBasis';
import { useLocale, t, tr, tx, translateMessage } from './i18n';
import { formatDate } from './preferences';
import { FeatureRecommendations } from './features/analytics/FeatureRecommendations';
import {ScreeningHandoff} from './features/analytics/ScreeningHandoff';
import { FeatureScreening } from './features/analytics/FeatureScreening';
import './features/analytics/analysisLayout.css';
import { FeatureSelector } from './FeatureSelector';
import { MethodPicker } from './MethodPicker';
import {methodSampleReason} from './features/analytics/guidance/methodAvailability';
import { analysisPickerItems } from './pickerCatalog';
import {MethodGuidance,type FeaturePolicy} from './features/analytics/MethodGuidance';
import { uuid } from './types';
import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { ArrowDownToLine, LayoutDashboard, History, MoreHorizontal, Check, FlaskConical, Info, Play, Settings2, Sparkles } from 'lucide-react';
import { api, csvText, download, downloadJSON, number, post, waitJob } from './api';
import { methods } from './catalog';
import {ResultTablePicker} from './features/analytics/ResultTablePicker';
import {correlationCellText,correlationPlot} from './features/analytics/correlationPresentation';
import { AnalysisPlot } from './features/analytics/AnalysisPlot';
import { chartOption } from './features/charts/localizedChartOptions';
import { Empty, SelectField, Table } from './components';
import type { AnalysisConfig, AnalysisMethod, AnalysisResult, Dataset, Job, AnalysisRun, AnalysisRunInfo, Widget, SeriesCohort, VisibleAnalysisReference, DiagnosticKey, Cell } from './types';

type AnalysisPreflight={contrast_family?:Partial<import('./types').ContrastFamily>;class_levels?:{label:string;count:number}[];positive_class?:string|null;positive_class_source?:string;class_count?:number;class_levels_truncated?:boolean;cohort_validation?:AgglomerativeValidation;series_cohort?:SeriesCohort;test_status?:string;group_summaries?:WelchCheck["group_summaries"];group_counts?:KsGroup[];column_checks?:({column:string;group_counts?:KsGroup[]}&WelchCheck)[];valid:boolean;errors:string[];warnings:string[];valid_rows:number|null;scope?:ExecutionScope;automatic_selection?:AnalysisResult['automatic_selection'];category_levels?:{token:string;label:string;type:string}[];inference_budget?:{support_width:number;conditional_support_limit:number;effects_available:boolean;worker_timeout_seconds:number;p_available:boolean}};
const categoricalSingle=(method:AnalysisMethod)=>['binomial_test','chi_square_gof'].includes(method);
const categoricalPair=(method:AnalysisMethod)=>['chi_square','mcnemar','fisher_exact'].includes(method);
const regressions = [...additionalIds('regression'),'regression_compare','regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'];
const changes = ['cusum','pettitt'];

type AnalysisProps = {
  initialDescriptiveColumn?: string;
  initialGuidedComparison?: boolean;
  initialPreparedConfig?: AnalysisConfig;
  onAnalyzePreparedDataset: (id:string, config:AnalysisConfig, sourceId:string)=>void|Promise<void>;
  initialRegressionSequence?: RegressionSequenceInputs;
  initialAnalysisSequence?: AnalysisSequence;
  onAnalysisSequence: (sequence:AnalysisSequence)=>void;
  availableMethods: readonly AnalysisMethod[];
  onRegressionSequence: (method: RegressionSequenceMethod, inputs: RegressionSequenceInputs) => void;
  guideSetup?: {id:string;method:AnalysisMethod;confirmRoles:boolean};
  guide?: GuidePosition;
  onGuide?: () => void;
  onPurpose: (answers:GuideAnswers) => void;
  onExplore?: () => void;
  onChart?: () => void;
  category?: AnalysisCategory;
  requestedRun?: string;
  onRestored?: (method:AnalysisMethod) => void;
  onConfig?: (config:AnalysisConfig) => void;
  dataset: Dataset | null;
  mining: boolean;
  onResult: (result:AnalysisResult|null, reference?:VisibleAnalysisReference, selection?:'explicit'|'default'|'none') => void;
  initialMethod?: AnalysisMethod;
  onSave: (widget:Widget) => void;
  canSave?: boolean;
  shared?: boolean;
  onOpenDataset: (id:string) => Promise<void>;
};

export function Analysis({initialDescriptiveColumn,initialGuidedComparison=false,initialPreparedConfig,onAnalyzePreparedDataset,initialRegressionSequence,initialAnalysisSequence,onAnalysisSequence,availableMethods,onRegressionSequence,guideSetup,guide,onGuide,onPurpose,onExplore,onChart,category,requestedRun,onRestored,dataset,mining,onResult,initialMethod,onSave,canSave=true,shared=false,onOpenDataset,onConfig}:AnalysisProps) {
  const contextMenu=useContextMenu();
  const reuseComparison=guideSetup?.confirmRoles?guideSetup:undefined;
  const methodChoiceRef=useRef<HTMLDetailsElement>(null);
  const settingsRef=useRef<HTMLElement>(null);
  const settingsDisclosureRef=useRef<HTMLDetailsElement>(null);
  const runStatusId=useId();
  const [methodChoiceOpen,setMethodChoiceOpen]=useState(true);
  function showSettings(){
    if(settingsDisclosureRef.current)settingsDisclosureRef.current.open=true;
    settingsRef.current?.scrollIntoView({block:"start",behavior:"instant"});
    settingsRef.current?.focus({preventScroll:true});
  }
  const [confirmedComparison,setConfirmedComparison]=useState<string>();
  const resultsRef=useRef<HTMLElement>(null);
  const [featurePolicies,setFeaturePolicies]=useState<Record<string,FeaturePolicy>>({});
  useEffect(()=>{const controller=new AbortController();api<{feature_policies:typeof featurePolicies}>('/analysis-runs/catalog?view=inputs',{signal:controller.signal}).then(value=>setFeaturePolicies(value.feature_policies||{})).catch(()=>{});return()=>controller.abort();},[]);

  const [config, setConfig] = useState<AnalysisConfig>(()=>initialPreparedConfig?structuredClone(initialPreparedConfig):({ method: initialMethod || (analysisPickerItems(mining,category?.methods,category?.label)[0]?.id as AnalysisMethod) || (mining ? 'kmeans' : 'descriptive'), features: [], target: '', group: '', k: 3, eps: .7, min_samples: 5, contamination: .05, correlation: 'pearson', execution_mode: 'auto', sample_size: 50000, persist_model: false }));
  const [sequence,setSequence]=useState(initialRegressionSequence);
  const [workflow,setWorkflow]=useState(initialAnalysisSequence);
  const sequenceMethod=config.method==='correlation'||config.method==='vif'||config.method==='regression'?config.method:undefined;
  const screening=sequenceMethod==='vif'||sequenceMethod==='correlation';
  const reservedOutcome=screening&&dataset?.columns.some(column=>column.numeric&&column.name===sequence?.target)?sequence?.target:undefined;
  const availability=useAnalysisAvailability(dataset,config);
  const columnOptions=(role:string,kind:'any'|'numeric'|'category'|'order'='any',excluded:ReadonlySet<string>=new Set())=>analysisColumnOptions(dataset?.columns||[],availability?.roles[role],kind,t,excluded);
  const [storedResult, setResult] = useState<AnalysisResult | null>(null);
  useEffect(()=>{if(storedResult)setMethodChoiceOpen(false);},[storedResult]);
  useEffect(()=>{setMethodChoiceOpen(true);},[dataset?.id]);
  useEffect(()=>{if(!storedResult||category&&!category.methods.includes(storedResult.method))setMethodChoiceOpen(true);},[category?.id,mining]);
  const [diagnosticKey,setDiagnosticKey]=useState('');
  const selectedDiagnostic=useMemo(()=>selectDiagnostic(storedResult,diagnosticKey),[storedResult,diagnosticKey]);
  const result=selectedDiagnostic.result;
  const plottedColumnBatch=!!result?.column_results&&initialColumnResultView(result)==='column';
  const [qqSelection,setQQSelection]=useState<{result:AnalysisResult;index:number}>();
  const qqBatch=result?.method==='qq'&&!!result.column_results;
  const qqIndex=qqBatch?(qqSelection?.result===result?qqSelection.index:selectedColumnIndex(result)):undefined;
  const qqEntry=qqIndex===undefined?undefined:result?.column_results?.[qqIndex];
  const actionResult=qqBatch?qqEntry?.result:result;
  useEffect(()=>{
    setDiagnosticKey('');
    setTableIndex(String(Math.max(0,storedResult?.tables.findIndex(table=>isRegressionCoefficientTable(storedResult.method,table))??0)));
  },[storedResult]);
  const [busy, setBusy] = useState(false);
  const [preparingDataset,setPreparingDataset]=useState(false);
  const [restoring,setRestoring]=useState(false);
  const [activeJob,setActiveJob]=useState<Job|null>(null);
  const [cancelling,setCancelling]=useState(false),[cancelError,setCancelError]=useState('');
  const cancellation=useRef<AbortController|null>(null);
  const [error, setError] = useState('');
  const [tableIndex, setTableIndex] = useState('0');
  const [coefficientDetailsOpen, setCoefficientDetailsOpen] = useState(false);
  useEffect(() => setCoefficientDetailsOpen(false), [result, tableIndex]);
  const [runId, setRunId] = useState('');
  const [history, setHistory] = useState<AnalysisRunInfo[]>([]);
  const [historyError,setHistoryError]=useState(''),[historyLoading,setHistoryLoading]=useState(false);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [view, setView] = useState<'summary' | 'plot' | 'table'>('summary');
  const [historyVersion, setHistoryVersion] = useState(0);
  const [historyOpened,setHistoryOpened]=useState(false);
  const historyNeeded=historyOpened||!!storedResult;
  useEffect(()=>{if(result)setView(qqBatch||(diagnosticKey||result.method==='qq')&&result.plot?'plot':result.metrics.length?'summary':result.tables.length?'table':result.plot?'plot':'summary');},[result,diagnosticKey,qqBatch]);
  useEffect(() => { setHistoryOffset(0); }, [dataset?.id]);
  useEffect(() => {
    if (!dataset||!historyNeeded) return;
    const controller = new AbortController();setHistoryError('');setHistoryLoading(true);
    api<AnalysisRunInfo[]>(`/analysis-runs?dataset_id=${encodeURIComponent(dataset.id)}&limit=20&offset=${historyOffset}`, { signal: controller.signal }).then(setHistory).catch(e => { if (!controller.signal.aborted) setHistoryError(e.message); }).finally(()=>{if(!controller.signal.aborted)setHistoryLoading(false);});
    return () => controller.abort();
  }, [dataset?.id, historyOffset, historyVersion,historyNeeded]);
  async function restore(id: string) {
    if (!id) return;
    cancellation.current?.abort();cancellation.current=null;
    setSequence(undefined);setWorkflow(undefined);
    setError('');setCancelError('');setCancelling(false);setActiveJob(null);setRunId('');setResult(null);onResult(null);
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    submission.current=false;setRestoring(true);setBusy(true);
    try {
      const run = await api<AnalysisRun>(`/analysis-runs/${id}`, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setConfirmedComparison(reuseComparison?.id);
      onRestored?.(run.result.method); setConfig(run.result.parameters); setResult(run.result); onResult(run.result,{job_id:run.id}); setRunId(run.id); setTableIndex('0');
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : t("결과를 불러오지 못했습니다.")); }
    finally {if(pending.current===controller){setRestoring(false);setBusy(false);}}
  }
  function saveResult(savedView: typeof view = view) {
    if (!dataset || !result || !runId) return;
    const methodLabel = methods.find(m => m.method === result.method)?.label || result.method;
    onSave({ id: uuid(), kind: 'analysis', datasetId: dataset.id, runId,...(diagnosticKey?{diagnosticKey:diagnosticKey as import('./types').DiagnosticKey}:{}), view:savedView, tableIndex: +tableIndex, wide: savedView !== 'summary',
      config: { kind: result.plot?.kind || 'bar', title: `${methodLabel} · ${savedView === 'summary' ? t("요약") : savedView === 'plot' ? t("그림") : t(result.tables[+tableIndex]?.title || "테이블")}`, x: result.parameters.features[0], y: result.parameters.features[1], color: '#6c5ce7', group: '', size: '', aggregation: 'sum', bins: 15, filter_column: '', filter_op: 'contains', filter_value: '' } });
  }
  async function cancel() {
    if (!activeJob||restoring||!busy||!shared||cancellation.current) return;
    const owner=pending.current;
    const controller=new AbortController();cancellation.current=controller;setCancelling(true);setCancelError('');
    try {
      const job=await api<Job>(activeJob.cancel_url||`/jobs/${activeJob.id}/cancel`, { method: 'POST',signal:controller.signal });
      if(pending.current!==owner||controller.signal.aborted)return;
      // A result may finish before cancellation acquires the job lock. Keep polling it.
      if(job.status==='cancelled'){owner?.abort();submission.current=false;setActiveJob(job);setBusy(false);setError('');}
    }
    catch (e) { if(pending.current===owner&&!controller.signal.aborted)setCancelError(e instanceof Error ? e.message : t("취소 실패")); }
    finally {if(cancellation.current===controller){cancellation.current=null;setCancelling(false);}}
  }
  const pending = useRef<AbortController | null>(null);
  const submission=useRef(false);
  useEffect(() => () => {pending.current?.abort();cancellation.current?.abort();}, [dataset?.id]);
  useEffect(() => {onConfig?.(config);},[config,onConfig]);
  const descriptiveSelection=useRef<string[]|null>(null);
  const numeric = useMemo(()=>dataset?.columns.filter(col=>col.numeric)||[],[dataset?.columns]);
  useEffect(() => {
    pending.current=null;
    cancellation.current=null;
    submission.current=false;
    setBusy(false);
    setRestoring(false);
    setCancelling(false);
    setRunId('');
    setActiveJob(null);
    setError('');
    setCancelError('');
    const columns=dataset?.columns.filter(col=>col.numeric).map(col=>col.name)||[];
    if(initialPreparedConfig){
      setConfig(structuredClone(initialPreparedConfig));setResult(null);onResult(null);return;
    }
    if(initialAnalysisSequence){
      const names=new Set((dataset?.columns||[]).map(column=>column.name));
      const numericNames=new Set(columns);
      const carried=(initialAnalysisSequence.features||[]).filter(name=>numericNames.has(name));
      const features=initialMethod==='descriptive'&&initialAnalysisSequence.step===0?descriptiveInitialFeatures(dataset?.columns||[],featurePolicies,null):initialMethod==='paired_t'&&carried.length!==2?[]:carried;
      setConfig(previous=>({...previous,features,group:initialAnalysisSequence.group&&names.has(initialAnalysisSequence.group)?initialAnalysisSequence.group:'',order_column:initialAnalysisSequence.order_column&&names.has(initialAnalysisSequence.order_column)?initialAnalysisSequence.order_column:'',order_columns:(initialAnalysisSequence.order_columns||[]).filter(name=>names.has(name))}));
      setResult(null);onResult(null);return;
    }
    if(initialRegressionSequence&&(initialMethod==='correlation'||initialMethod==='vif'||initialMethod==='regression')){
      setConfig(previous=>({...previous,...regressionSequenceSetup(initialMethod,initialRegressionSequence,columns),group:''}));
      setResult(null);onResult(null);
      return;
    }
    const chooseRoles=initialGuidedComparison&&initialMethod&&comparisonQuestion(initialMethod);
    descriptiveSelection.current=initialDescriptiveColumn?[initialDescriptiveColumn]:null;
    const guidedModel=guideSetup?.method===initialMethod && !!initialMethod &&
      (regressions.includes(initialMethod)||classifiers.includes(initialMethod));
    const guidedPair=guideSetup?.method===initialMethod && !!initialMethod &&
      ['paired_t','wilcoxon','friedman','mcnemar'].includes(initialMethod);
    const target=guidedModel?'':columns.at(-1)||'';
    setConfig(previous=>{
      const pair=categoricalPair(previous.method);
      const group=chooseRoles||pair||additionalFamily(previous.method)==='optimization'?'':compatibleAnalysisGroup(previous.method,dataset?.columns.find(col=>!col.numeric&&col.unique>=2&&col.unique<=20)?.name||'',dataset?.columns||[]);
      const next={...previous,target:pair?'':target,group,positive_category:'',classification_positive_class:null,gof_expected:[],...(guidedModel&&guide?.answers.modeling_design==='independent'?{observation_unit:'independent' as const}:{})};
      const excluded=analysisRoleColumns(next);
      if(chooseRoles||guidedModel||guidedPair||pair||categoricalSingle(previous.method))next.features=[];
      else if(previous.method==='descriptive')next.features=descriptiveInitialFeatures(dataset?.columns||[],featurePolicies,descriptiveSelection.current);
      else next.features=columns.filter(name=>!excluded.has(name)).slice(0,Math.min(3,analysisFeatureLimit(previous.method,featurePolicies,columns.length)));
      return next;
    });
    setResult(null);onResult(null);
  },[dataset?.id]);
  useEffect(() => {
    if(!category||category.methods.includes(config.method))return;
    setSequence(undefined);setWorkflow(undefined);
    pending.current?.abort();cancellation.current?.abort();cancellation.current=null;submission.current=false;setRestoring(false);setBusy(false);setCancelling(false);setCancelError('');setActiveJob(null);
    if(config.method==='descriptive')descriptiveSelection.current=config.features;
    const method=(analysisPickerItems(mining,category.methods)[0]?.id as AnalysisMethod)||(mining?'kmeans':'descriptive');
    setConfig(previous=>({...previous,method,algorithm_parameters:{},objective:{},integer_features:[],persist_model:false,execution_mode:'auto',group:additionalFamily(method)==='optimization'?'':compatibleAnalysisGroup(method,previous.group,dataset?.columns||[]),features:method==='descriptive'?descriptiveInitialFeatures(dataset?.columns||[],featurePolicies,descriptiveSelection.current):categoricalPair(method)||categoricalSingle(method)?[]:compatibleAnalysisFeatures(method,categoricalPair(previous.method)?numeric.map(column=>column.name).slice(0,3):previous.features,dataset?.columns||[],featurePolicies,analysisRoleColumns({...previous,method})),tuning:{enabled:false},...(['ecdf','qq','onesample_t','ttest','paired_t','hotelling','hdbscan','bootstrap_mean_ci','agglomerative_clustering','welch_anova','seasonal_decompose'].includes(method)?{execution_mode:'auto' as const,persist_model:false}:{}),...(categoricalPair(method)?{execution_mode:'auto' as const,persist_model:false,target:'',group:''}:{})}));
    setResult(null);onResult(null);
  },[category?.id,mining]);
  const openedGuideSetup=useRef<string|undefined>(undefined);
  useEffect(()=>{
    if(!guideSetup || requestedRun || config.method!==guideSetup.method || openedGuideSetup.current===guideSetup.id)return;
    setMethodChoiceOpen(false);
    const frame=requestAnimationFrame(()=>{openedGuideSetup.current=guideSetup.id;showSettings();});
    return ()=>cancelAnimationFrame(frame);
  },[guideSetup?.id,requestedRun,config.method]);
  useEffect(()=>{if(requestedRun)void restore(requestedRun);},[requestedRun]);
  const language=useLocale();
  const option = useMemo(() => result?.plot ? chartOption({ kind: result.plot.kind, color: '#6c5ce7', x: result.method === 'pca' ? 'PC1' : result.parameters.features[0], y: result.method === 'pca' ? 'PC2' : result.parameters.features[1] }, correlationPlot(result)||result.plot) : null, [result,language]);
  const change = <K extends keyof AnalysisConfig>(key: K, value: AnalysisConfig[K]) => {
    if(busy)return;
    if(key==='method'&&value!==config.method){setConfirmedComparison(reuseComparison?.id);setSequence(undefined);setWorkflow(undefined);}
    setActiveJob(null);setError('');
    setConfig(previous=>{
      const next={...previous,[key]:value};
      if(key==='features'&&reservedOutcome)next.features=next.features.filter(name=>name!==reservedOutcome);
      if(key==='target'||key==='group')next.features=previous.features.filter(name=>name!==value);
      if(key==='features'&&previous.method==='descriptive')descriptiveSelection.current=value as string[];
      if(key==='method'){
        if(previous.method==='descriptive')descriptiveSelection.current=previous.features;
        if(additionalFamily(value as AnalysisMethod)==='optimization'&&additionalFamily(previous.method)!=='optimization')next.group='';
        next.algorithm_parameters={};next.objective={};next.integer_features=[];if(additionalMethods[value as AnalysisMethod]){next.execution_mode='auto';next.persist_model=false;}
        next.tuning={enabled:false};next.positive_category='';next.gof_expected=[];next.classification_positive_class=null;if(['ecdf','qq','onesample_t','ttest','paired_t','hotelling'].includes(String(value))||value==='hdbscan'||value==='bootstrap_mean_ci'||value==='agglomerative_clustering'||value==='welch_anova'||value==='seasonal_decompose'){next.execution_mode='auto';next.persist_model=false;}
        if(value==='ruptures'){next.execution_mode='exact';next.persist_model=false;}else if(previous.method==='ruptures'){next.execution_mode='auto';}
        const method = value as AnalysisMethod;
        const columns = dataset?.columns || [];
        const excludedRoles = analysisRoleColumns(next);
        const candidates = categoricalPair(previous.method)
          ? numeric.filter(column => !excludedRoles.has(column.name)).slice(0, 3).map(column => column.name)
          : previous.features;
        next.features = method === 'descriptive'
          ? descriptiveInitialFeatures(columns, featurePolicies, descriptiveSelection.current)
          : categoricalPair(method) ? [] : candidates;
        if (method === 'seasonal_decompose' || additionalFamily(method) === 'forecast') {
          const validOrder = columns.find(column => column.name === previous.order_column && (column.numeric || /^(DATE$|TIMESTAMP)/i.test(column.dtype)));
          const timeColumn = columns.find(column => /^(DATE$|TIMESTAMP)/i.test(column.dtype));
          const order = validOrder?.name || timeColumn?.name;
          const numericNames = new Set(numeric.map(column => column.name));
          const measure = candidates.find(name => name !== order && numericNames.has(name));
          next.order_columns = [];
          next.features = measure ? [measure] : [];
          next.order_column = order || numeric.find(column => column.name !== measure)?.name || '';
        }
        if(value==='chi_square'||value==='mcnemar'||value==='fisher_exact'){next.execution_mode='auto';next.persist_model=false;next.target='';next.group='';if(value==='fisher_exact'){next.confidence_level=previous.confidence_level??.95;next.sample_size=8000;}}
      }
      if(key==='method')next.group=compatibleAnalysisGroup(next.method,next.group,dataset?.columns||[]);
      if(key==='method'&&next.method!=='descriptive'&&!categoricalPair(next.method))next.features=compatibleAnalysisFeatures(next.method,next.features,dataset?.columns||[],featurePolicies,analysisRoleColumns(next));
      if(key==='features'){next.objective=Object.fromEntries(Object.entries(next.objective||{}).filter(([name])=>next.features.includes(name)));next.integer_features=(next.integer_features||[]).filter(name=>next.features.includes(name));}
      if(key==='target')next.classification_positive_class=null;
      if(key==='features')Object.assign(next,categoricalHypothesisReset(previous.method,previous.features,next.features));
      return next;
    });
    setResult(null);onResult(null);
  };

  const question=comparisonQuestion(config.method);
  const missingComparisonRoles=!!question&&(!config.group||config.features.length===0);
  const reviewComparison=!!reuseComparison&&reuseComparison.method===config.method&&reuseComparison.id!==confirmedComparison&&!requestedRun;
  const comparisonBlocked=missingComparisonRoles||reviewComparison;
  function editComparisonRole(role:'group'|'features'){
    if(settingsDisclosureRef.current)settingsDisclosureRef.current.open=true;
    const selector=role==='group'?'[data-comparison-group] [role="combobox"],[data-comparison-group] select':'.feature-selector .feature-search input';
    const target=settingsRef.current?.querySelector<HTMLElement>(selector);
    target?.focus({preventScroll:true});
    target?.scrollIntoView({block:'center',behavior:'instant'});
  }
  async function execute() {
    if (submission.current||busy||preparingDataset||comparisonBlocked||!dataset||checking||validatedKey!==validationKey||!preflight?.valid||!hasRequiredAnalysisFeatures(config))return;
    submission.current=true;
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    setRestoring(false);setBusy(true);setActiveJob(null);setCancelling(false);setCancelError('');setError(''); setResult(null); onResult(null); setRunId('');
    resultsRef.current?.scrollIntoView({block:'start',behavior:'instant'});resultsRef.current?.focus({preventScroll:true});
    try {
      const initial = await api<Job>(`/datasets/${dataset.id}/analysis?background=true`, { ...post({ ...analysisPayload(config), persist_model: !!config.persist_model && ['regression','kmeans','pca','dbscan','isolation_forest'].includes(config.method) }), signal: controller.signal });
      if(controller.signal.aborted)return;
      setRunId(initial.id);
      const job = await waitJob(initial, value=>{if(pending.current===controller&&!controller.signal.aborted)setActiveJob(previous=>previous?.id===value.id&&previous.status===value.status?previous:value);}, controller.signal);
      const value = job.result?.analysis;
      if (!value) throw new Error(t("분석 결과를 읽을 수 없습니다."));
      if (controller.signal.aborted) return;
      setResult(value); onResult(value,{job_id:initial.id}); setTableIndex('0'); setHistoryVersion(v => v + 1);
    } catch (error) { if (!controller.signal.aborted) setError(error instanceof Error ? error.message : t("분석 실패")); }
    finally { if(pending.current===controller){submission.current=false;cancellation.current?.abort();cancellation.current=null;setCancelling(false);if(!controller.signal.aborted)setBusy(false);} }
  }
  const [preflight,setPreflight]=useState<AnalysisPreflight|null>(null);
  const [checking,setChecking]=useState(false);
  const categoricalSource=useMemo(()=>analysisDatasetToken(dataset),[dataset]);
  const categoryLevelsKey=useMemo(()=>JSON.stringify([categoricalSource,config.method,config.features]),[categoricalSource,config.method,config.features]);
  const [categoryLevelCache,setCategoryLevelCache]=useState<{key:string;levels:NonNullable<AnalysisPreflight['category_levels']>}|null>(null);
  const classLevelsKey=useMemo(()=>classifiers.includes(config.method)?analysisValidationToken(categoricalSource,{...analysisPayload(config),classification_positive_class:null}):'', [categoricalSource,config]);
  const [classLevelCache,setClassLevelCache]=useState<{key:string;levels:NonNullable<AnalysisPreflight['class_levels']>}|null>(null);
  const previousCategoricalSource=useRef(categoricalSource);
  useEffect(()=>{if(previousCategoricalSource.current!==categoricalSource){previousCategoricalSource.current=categoricalSource;setConfig(previous=>previous.method==='mcnemar'||categoricalSingle(previous.method)?{...previous,positive_category:'',gof_expected:[]}:previous);}},[categoricalSource]);
  const guidedPrediction=guideSetup?.method===config.method &&
    (regressions.includes(config.method)||classifiers.includes(config.method));
  const missingPredictionRole=(guidedPrediction||config.method==='regression'||config.method==='mutual_information')&&!config.target?'target':guidedPrediction&&!config.features.length?'features':null;
  const targetLabel=classifiers.includes(config.method)?'Category to predict':config.method==='mutual_information'?'Numeric target (Y)':'Outcome to explain or predict (Y)';
  const validationKey=useMemo(()=>analysisValidationToken(categoricalSource,analysisPayload(config)),[categoricalSource,config]);
  const [validationRetry,setValidationRetry]=useState(0),[validationFailed,setValidationFailed]=useState(false);
  const [validatedKey,setValidatedKey]=useState('');
  useEffect(()=>{
    setPreflight(null);setValidationFailed(false);if(!dataset)return;
    if(missingComparisonRoles||missingPredictionRole){
      setChecking(false);setValidatedKey(validationKey);setPreflight(null);return;
    }
    if(hasIncompleteNumbers(analysisPayload(config))){setChecking(false);setValidatedKey(validationKey);setPreflight({valid:false,errors:[t('Complete numeric model settings before running the analysis.')],warnings:[],valid_rows:null});return;}
    const controller=new AbortController();setChecking(true);
    const timer=setTimeout(()=>{api<AnalysisPreflight>(`/datasets/${dataset.id}/analysis/validate`,{...post(analysisPayload(config)),signal:controller.signal}).then(value=>{if(controller.signal.aborted)return;setPreflight(value);setValidatedKey(validationKey);if(value.class_levels)setClassLevelCache({key:classLevelsKey,levels:value.class_levels});if(value.category_levels)setCategoryLevelCache({key:categoryLevelsKey,levels:value.category_levels});}).catch(error=>{if(!controller.signal.aborted){setValidationFailed(true);setValidatedKey(validationKey);setPreflight({valid:false,errors:[error instanceof Error?error.message:t('Input validation failed. Check the configuration or reload the dataset.')],warnings:[],valid_rows:null});}}).finally(()=>{if(!controller.signal.aborted)setChecking(false);});},500);
    return()=>{clearTimeout(timer);controller.abort();};
  },[dataset?.id,validationKey,validationRetry,missingPredictionRole]);
  useEffect(()=>{
    const scope=validatedKey===validationKey?preflight?.scope:undefined;
    if(!scope||busy||config.execution_mode!=='sample')return;
    if(!scope.sampling)setConfig(previous=>({...previous,execution_mode:previous.method==='ruptures'?'exact':'auto'}));
    else if((config.sample_size||50000)>scope.sample_limit)setConfig(previous=>({...previous,sample_size:scope.sample_limit}));
  },[preflight,validatedKey,validationKey,busy,config.execution_mode,config.sample_size]);
  const roleColumns=analysisRoleColumns(config);
  if(reservedOutcome)roleColumns.add(reservedOutcome);
  const inputPolicy=featurePolicies[config.method];
  const featureColumns=dataset?.columns||[];
  const unavailableFeatures=Object.fromEntries(columnOptions('features',config.method==='descriptive'?'any':categoricalSingle(config.method)?'category':'numeric',roleColumns).filter(option=>option.disabledReason).map(option=>[option.value,option.disabledReason!]));
  const featureLimit=analysisFeatureLimit(config.method,featurePolicies,featureColumns.length);
  const assessAllPredictors=allMutualInformationPredictors(config);
  function saveColumn(index:number,view:'summary'|'plot'|'table',childTableIndex=0){
    const entry=result?.column_results?.[index];if(!dataset||!runId||!entry?.result)return;
    onSave({id:uuid(),kind:'analysis',datasetId:dataset.id,runId,columnIndex:index,view,tableIndex:childTableIndex,wide:view!=='summary',config:{kind:entry.result.plot?.kind||'bar',title:`${method.label} · ${entry.column}`.slice(0,120),x:entry.column,y:'',group:'',size:'',aggregation:'sum',color:'#6c5ce7',bins:15,filter_column:'',filter_op:'contains',filter_value:''}});
  }
  const wasExecuting=useRef(false);
  const followCompletion=useRef(false);
  useEffect(()=>{
    if(busy&&!wasExecuting.current){
      followCompletion.current=true;
      resultsRef.current?.scrollIntoView({block:'start',behavior:'instant'});
      resultsRef.current?.focus({preventScroll:true});
    }
    wasExecuting.current=busy;
    if(!busy)return;
    const stopFollowing=()=>{followCompletion.current=false;};
    window.addEventListener('wheel',stopFollowing,{passive:true,capture:true});
    window.addEventListener('touchmove',stopFollowing,{passive:true,capture:true});
    document.addEventListener('pointerdown',stopFollowing,true);
    document.addEventListener('keydown',stopFollowing,true);
    return()=>{
      window.removeEventListener('wheel',stopFollowing,true);
      window.removeEventListener('touchmove',stopFollowing,true);
      document.removeEventListener('pointerdown',stopFollowing,true);
      document.removeEventListener('keydown',stopFollowing,true);
    };
  },[busy]);
  useEffect(()=>{
    if(busy||!storedResult||methodChoiceOpen||!followCompletion.current)return;
    // Completion changes both output height and disclosures. Follow after their
    // final layout, unless the user has moved elsewhere while the job ran.
    let secondFrame=0;
    const firstFrame=requestAnimationFrame(()=>{
      secondFrame=requestAnimationFrame(()=>{
        if(!followCompletion.current)return;
        followCompletion.current=false;
        const section=resultsRef.current;
        if(!section?.getClientRects().length)return;
        section.scrollIntoView({block:'start',behavior:'instant'});
        section.focus({preventScroll:true});
      });
    });
    return()=>{cancelAnimationFrame(firstFrame);cancelAnimationFrame(secondFrame);};
  },[busy,storedResult,methodChoiceOpen]);
  const modelMethod=persistentAnalysisMethods.includes(config.method);
  const method = methods.find(item => item.method === config.method)!;
  const selectedTable = result?.tables[+tableIndex];
  const regressionTable = !!selectedTable && isRegressionCoefficientTable(result?.method, selectedTable);
  const displayedTable = selectedTable && supportTable(regressionTable?regressionCoefficientTable(selectedTable,t):result?.method==='descriptive'?descriptiveTable(selectedTable,t):result?.diagnostic_key?diagnosticTable(selectedTable):(result?.mean_inference||result?.hotelling)?inferenceTable(selectedTable):result?.method==='bootstrap_mean_ci'?bootstrapTablePresentation(selectedTable):['hdbscan','agglomerative_clustering'].includes(result?.method||'')?agglomerativeTablePresentation(selectedTable,t):result?.method==='seasonal_decompose'?seasonalTablePresentation(selectedTable,t):result?.method==='welch_anova'?welchTablePresentation(selectedTable,t):result?.method==='ks_2samp'?ksTablePresentation(selectedTable,t):selectedTable,t);
  const hasExecution=!!(busy||result||error||selectedDiagnostic.error||activeJob?.status==='cancelled');
  const hasOptionalSettings=hasOptionalAnalysisSettings(config);
  const changedSettings=hasOptionalSettings?changedAnalysisSettings(config):[];
  const validationPending=checking||validatedKey!==validationKey;
  const requiredInputs=hasRequiredAnalysisFeatures(config);
  const runReady=!busy&&!preparingDataset&&!comparisonBlocked&&!!dataset&&requiredInputs&&!validationPending&&!!preflight?.valid;
  const runStatus=busy?t("분석 중…"):preparingDataset?t("Preparing dataset…"):missingPredictionRole?t(missingPredictionRole==='target'?(config.method==='regression'?'Select the outcome to explain or predict (Y).':targetLabel):'Predictors'):missingComparisonRoles?t(!config.group?'Choose a group column':'Choose measurements'):reviewComparison?t('Confirm the group and measurements to run this comparison.'):validationPending?t('Checking analysis inputs…'):runReady?t('분석 준비 완료'):!requiredInputs?t(config.method==='binomial_test'&&config.features[0]?'Success category':config.method==='mcnemar'&&config.features.every(Boolean)?'Positive state':'Select a column'):t("분석 조건을 확인해 주세요");
  function focusInputIssue(){
    if(settingsDisclosureRef.current)settingsDisclosureRef.current.open=true;
    if(missingComparisonRoles){editComparisonRole(!config.group?'group':'features');return;}
    const panel=settingsRef.current;
    if(!panel)return;
    const controls=[...panel.querySelectorAll<HTMLInputElement|HTMLSelectElement>('input:not([type=checkbox]),select')].filter(control=>!control.disabled);
    const featureCount=config.features.filter(Boolean).length;
    const invalidFeatureCount=!assessAllPredictors&&inputPolicy&&(featureCount<inputPolicy.minimum||inputPolicy.maximum!=null&&featureCount>inputPolicy.maximum);
    const missingCategoryState=config.method==='binomial_test'&&featureCount===1&&!config.positive_category?'Success category':config.method==='mcnemar'&&featureCount===2&&!config.positive_category?'Positive state':null;
    let target:HTMLElement|null|undefined;
    if(missingPredictionRole==='target')target=controls.find(control=>control.getAttribute('aria-label')===t(targetLabel));
    else if(missingPredictionRole==='features')target=panel.querySelector<HTMLElement>('.feature-search input');
    else if(reviewComparison)target=panel.querySelector<HTMLElement>('.comparison-question-confirm button');
    else if(validationFailed)target=panel.querySelector<HTMLElement>('[data-validation-retry]');
    else {
      target=panel.querySelector<HTMLElement>('[aria-invalid=true],input:invalid');
      if(!target&&missingCategoryState)target=controls.find(control=>control.getAttribute('aria-label')===t(missingCategoryState));
      if(!target&&(invalidFeatureCount||!featureCount&&!requiredInputs))target=panel.querySelector<HTMLElement>('.feature-search input')||controls.find(control=>!control.value&&control.matches('[role=combobox],select'));
      target||=panel.querySelector<HTMLElement>('.analysis-preflight');
    }
    if(!target){showSettings();return;}
    for(let parent=target.parentElement;parent&&panel.contains(parent);parent=parent.parentElement)if(parent instanceof HTMLDetailsElement)parent.open=true;
    target.scrollIntoView({block:'center',behavior:'instant'});target.focus({preventScroll:true});
  }
  function chooseDiagnostic(key:string){
    setDiagnosticKey(key);
    setTableIndex('0');
    if(storedResult&&runId)onResult(storedResult,{job_id:runId,...(key?{diagnostic_key:key as DiagnosticKey}:{})});
  }
  function followUpMethodReason(method:AnalysisMethod){
    return !availableMethods.includes(method)?t('Not available on this server'):methodSampleReason(method,dataset?.rows)||unavailableReason(availability?.methods[method],t);
  }
  function applyAnalysisFollowUp(next:AnalysisConfig){
    if(busy)return;
    onRestored?.(next.method);
    setConfirmedComparison(undefined);setSequence(undefined);setWorkflow(undefined);
    setActiveJob(null);setError('');setRunId('');setTableIndex('0');setDiagnosticKey('');
    setConfig(next);setResult(null);onResult(null);setMethodChoiceOpen(false);
    requestAnimationFrame(()=>showSettings());
  }
  function chooseAnotherMethod(){
    setMethodChoiceOpen(true);
    requestAnimationFrame(()=>{
      const picker=methodChoiceRef.current;
      picker?.scrollIntoView({block:'start'});
      picker?.querySelector('summary')?.focus({preventScroll:true});
    });
  }
  const sequenceStep=sequenceMethod&&<RegressionSequenceStep
    method={sequenceMethod} target={reservedOutcome||''} result={storedResult??undefined}
    diagnosticKey={diagnosticKey} reason={followUpMethodReason} onLaunch={onRegressionSequence} compact={!!storedResult}
    onDiagnostic={key=>{chooseDiagnostic(key);resultsRef.current?.focus({preventScroll:true});}}
  />;
  const analysisSettings=(<details ref={settingsDisclosureRef} className="panel analysis-settings-disclosure" open={!result}><summary><Settings2 size={16} aria-hidden="true"/>{t("분석 설정")}<span>{method.label}</span></summary><aside ref={settingsRef} tabIndex={-1} className="config-panel"><header className="analysis-settings-heading"><h2><Settings2 size={17} aria-hidden="true"/>{t("분석 설정")}</h2>
        <div className="analysis-run-action"><div id={runStatusId} className={`analysis-run-readiness ${runReady?'is-ready':''}`} role="status" aria-live="polite">{runReady?<><Check size={14} aria-hidden="true"/>{runStatus}</>:busy||preparingDataset||validationPending?<span>{runStatus}</span>:<button type="button" className="text-button" onClick={focusInputIssue}><Info size={14} aria-hidden="true"/>{runStatus}</button>}</div><button type="button" className="button primary" onClick={execute} disabled={!runReady} aria-describedby={runStatusId}><Play size={15} />{busy ? t("분석 중…") : t("분석 실행")}</button></div>
      </header>
      {workflow&&!storedResult&&<AnalysisSequenceStep sequence={workflow} config={config} hasResult={false} reason={method=>!availableMethods.includes(method)?t('Not available on this server'):methodSampleReason(method,dataset?.rows)||unavailableReason(availability?.methods[method],t)} onLaunch={onAnalysisSequence}/>}
      {sequence&&!storedResult&&sequenceStep}
      {question&&<ComparisonQuestion question={question} group={config.group||''} measurements={config.features}
        disabled={busy} needsConfirmation={reviewComparison} onEdit={editComparisonRole} onConfirm={()=>setConfirmedComparison(reuseComparison?.id)}/>}
      <div className="analysis-preflight" tabIndex={-1} role="status" aria-live="polite">{validationPending&&dataset&&!missingComparisonRoles&&!missingPredictionRole?<p>{t('Checking analysis inputs…')}</p>:validatedKey===validationKey&&preflight&&<>{preflight.errors.map(message=><p className="error-banner" data-preflight-severity="error" key={message}>{translateMessage(message)}</p>)}{preflight.warnings.filter(message=>config.method!=='welch_anova'||!/^Test will be unavailable_(group_size|zero_variance|numerical);/.test(message)).map(message=><p className="small-note analysis-preflight-warning" data-preflight-severity="warning" key={message}><Info size={13} aria-label={t('Warning')}/><span>{translateMessage(message)}</span></p>)}{config.method==='fisher_exact'&&preflight.inference_budget&&<p className="small-note" data-inference-budget="true">{t(!preflight.inference_budget.p_available?'The sample lost a population level. Observed counts remain available; inference is unavailable.':preflight.inference_budget.effects_available?'Conditional effects are within the component budget; the solver still has a time limit.':'Full counts remain available; conditional effects exceed the component budget. Choose an explicit sample to reduce the cohort.')}</p>}{config.method==='bootstrap_mean_ci'&&validatedKey===validationKey&&<BootstrapPreflight value={preflight.cohort_validation} checks={preflight.column_checks}/>} {config.method==='hdbscan'&&validatedKey===validationKey&&<DensityPreflight value={preflight.cohort_validation}/>} {config.method==='agglomerative_clustering'&&validatedKey===validationKey&&<AgglomerativePreflight value={preflight.cohort_validation}/>} {(config.method==='seasonal_decompose'||additionalFamily(config.method)==='forecast')&&validatedKey===validationKey&&<SeriesPreflight cohort={preflight.series_cohort}/>} {config.method==='welch_anova'&&preflight.contrast_family&&<p className="small-note" data-contrast-preflight>{t('Requested pairwise comparisons')}: {preflight.contrast_family.requested_comparisons??'—'} · {t('Holm across all selected features and group pairs')} · {t('Pointwise mean interval')}</p>} {config.method==='welch_anova'&&validatedKey===validationKey&&<WelchPreflight checks={preflight.column_checks||[{column:config.features[0]||'',test_status:preflight.test_status,group_summaries:preflight.group_summaries}]}/>} {config.method==='ks_2samp'&&validatedKey===validationKey&&<KsGroupOrder checks={preflight.column_checks||[{column:config.features[0]||'',group_counts:preflight.group_counts}]}/>}<ScopeReceipt value={preflight.automatic_selection}/>{validationFailed&&<button type="button" data-validation-retry className="text-button" onClick={()=>setValidationRetry(value=>value+1)}>{t("다시 조회")}</button>}</>}</div>
      {dataset&&<PrepareAnalysisMissing runReady={runReady} key={dataset.id} dataset={dataset} config={config} disabled={busy} onPrepared={onAnalyzePreparedDataset} onBusyChange={setPreparingDataset}/>}
<div className="config-section"><span className="config-label">{method.label}</span><MethodGuidance method={config.method} description={method.desc} policy={inputPolicy}/>{additionalMethods[config.method]&&<fieldset disabled={busy} className="analysis-role-settings"><AdditionalModelOptions config={config} dataset={dataset} rolesOnly change={next=>{if(busy)return;setConfig(next);setResult(null);onResult(null);}}/></fieldset>}{['welch_anova','ttest', 'anova', 'mannwhitney', 'kruskal', 'levene','ks_2samp'].includes(config.method) && <><div data-comparison-group><SelectField searchable label={t("집단 구분 열")} value={config.group} onChange={value => change('group', value)} disabled={busy} options={columnOptions('group',['welch_anova','ks_2samp'].includes(config.method)?'category':'any')} /></div><div className="context-help"><HelpTip label={t("집단 구분 열")}>{t("Numeric codes and text values can be group labels. The group column must differ from measured features. Each feature is tested separately; Welch t and Mann–Whitney require two groups.")}</HelpTip></div></>}
        {regressions.includes(config.method) && !additionalMethods[config.method] && <><SelectField searchable disabled={busy} label={t("Outcome to explain or predict (Y)")} value={config.target} onChange={value=>change('target',value)} options={columnOptions('target','numeric')} /><div className="context-help"><HelpTip label={t('Predictors')}>{t('Exclude the target from predictors. Adjust the holdout and seed in model parameters.')}</HelpTip></div></>}
        {changes.includes(config.method)&&<fieldset disabled={busy} className="analysis-order-settings"><OrderColumns config={config} dataset={dataset} change={next=>{setConfig(next);setResult(null);onResult(null);}}/></fieldset>}
        <fieldset disabled={busy} className="analysis-role-settings"><AnalysisOptions config={config} dataset={dataset} section="inputs" change={next=>{setConfig(next);setResult(null);onResult(null);}}/></fieldset>{categoricalSingle(config.method)?<><SelectField searchable disabled={busy} label={t('Category column')} value={config.features[0]||''} empty={t('Select a column')} options={columnOptions('features','category')} onChange={value=>change('features',value?[value]:[])}/>{dataset&&<FeatureRecommendations key={JSON.stringify([dataset.id,dataset.managed_source?.current_version_id,{...config,features:undefined}])} datasetId={dataset.id} config={config} disabled={busy} onSelect={value=>change('features',value)}/>}</>:categoricalPair(config.method)?<>{[0,1].map(index=><SelectField key={index} searchable disabled={busy} label={t(config.method==='mcnemar'?(index===0?'Before condition':'After condition'):(index===0?'Row category':'Column category'))} value={config.features[index]||''} empty={t('Select a column')} options={columnOptions('features','category',new Set([config.features[1-index]]))} onChange={value=>change('features',changeCategoricalRole(config.features,index,value))}/>) }{dataset&&<FeatureRecommendations key={JSON.stringify([dataset.id,dataset.managed_source?.current_version_id,{...config,features:undefined}])} datasetId={dataset.id} config={config} disabled={busy} onSelect={value=>change('features',value)}/>} {config.method==='mcnemar'&&<SelectField searchable disabled={busy||checking} label={t('Positive state')} value={categoryLevelCache?.key===categoryLevelsKey&&categoryLevelCache.levels.some(level=>level.token===config.positive_category)?config.positive_category||'':''} empty={t('Select a state')} options={(categoryLevelCache?.key===categoryLevelsKey?categoryLevelCache.levels:[]).map(level=>({value:level.token,label:level.label}))} onChange={value=>change('positive_category',value)}/>}</>:config.method!=='kaplan_meier'&&(assessAllPredictors?<p className="small-note">{tx('Numeric predictors in scope ({0})',[numeric.filter(column=>column.name!==config.target).length])}</p>:<><span className="config-label">{tx('Selected columns ({0})',[config.features.length])}</span>{config.method==='descriptive'&&<p className="small-note">{t('Descriptive statistics summarize each selected column by its data type. Review the selection, then run the analysis.')}</p>}<FeatureSelector key={dataset?.id} label={t(analysisFeatureLabel(config.method,regressions.includes(config.method)||classifiers.includes(config.method)||config.method==='cox_ph'))} options={featureColumns.map(col => col.name)} value={config.features} onChange={value => change('features', value)} limit={featureLimit} disabled={busy} unavailable={unavailableFeatures} recommendationControl={dataset&&<><FeatureRecommendations key={JSON.stringify([dataset.id,dataset.managed_source?.current_version_id,reservedOutcome,{...config,features:undefined}])} datasetId={dataset.id} config={config} disabled={busy} excludedColumn={reservedOutcome} onSelect={value=>change('features',value)}/>{(classifiers.includes(config.method)?dataset.columns.some(column=>column.name===config.target):(regressions.includes(config.method)||config.method==='mutual_information')&&dataset.columns.some(column=>column.numeric&&column.name===config.target))&&<FeatureScreening task={classifiers.includes(config.method)?'classification':'regression'} key={JSON.stringify([dataset.id,dataset.managed_source?.current_version_id,{...config,features:undefined}])} datasetId={dataset.id} config={config} limit={featureLimit} unavailable={unavailableFeatures} disabled={busy} onSelect={value=>change('features',value)}/>}</>} /></>)}</div>
      <fieldset className="config-section analysis-settings-fields" disabled={busy}>
        <FundamentalTestSettings key={categoryLevelsKey} config={config} levels={categoryLevelCache?.key===categoryLevelsKey?categoryLevelCache.levels:[]} change={next=>{setConfig(next);setResult(null);onResult(null);}}/>
        {(config.method==='onesample_t'||config.method==='hotelling'&&config.null_mean_by_feature==null) && <NumericParameter label={config.method==='onesample_t'?'Reference mean':'Reference mean (scalar fallback)'} value={config.null_mean??0} min={-Number.MAX_VALUE} max={Number.MAX_VALUE} step="any" onChange={value=>change('null_mean',value)}/>}
        {config.method==='hotelling'&&<HotellingReferences config={config} disabled={busy} change={next=>{setConfig(next);setResult(null);onResult(null);}}/>}{config.method === 'quantile_regression' && <NumericParameter label="목표 분위수 (0~1 사이)" value={config.quantile??.5} min={.01} max={.99} step="any" onChange={value=>change('quantile',value)}/>}
        {['paired_t','wilcoxon','friedman'].includes(config.method) && <p className="small-note">{t("각 행이 동일한 대상의 대응 관측이어야 합니다. 대응 t·Wilcoxon은 변수 2개, Friedman은 3개 이상을 선택하세요.")}</p>}
        {classifiers.includes(config.method)&&<><SelectField label={t('Positive class')} disabled={busy} value={encodePositiveClass(config.classification_positive_class)} options={positiveClassOptions(classLevelCache?.key===classLevelsKey?classLevelCache.levels:[],config.classification_positive_class,t)} onChange={value=>change('classification_positive_class',decodePositiveClass(value))}/><div className="context-help">{t('Binary reporting orientation')}<HelpTip label={t('Binary reporting orientation')}>{t('Select the actual binary event class. This changes probability and diagnostic orientation, not the fitted model, holdout or decision threshold. Multiclass reporting uses the legacy default; a binary positive class is unavailable.')}</HelpTip></div>{validatedKey===validationKey&&preflight?.positive_class!=null&&<p className="small-note" data-positive-class>{t('Positive class')}: {preflight.positive_class} · {t(preflight.positive_class_source==='explicit'?'Explicit selection':'Legacy class order (automatic)')}</p>}</>}
        {regressions.includes(config.method) && config.method !== 'regression' && <div className="context-help">{t('Model evaluation')}<HelpTip label={t('Model evaluation')}>{t('Evaluation uses an independent-observation holdout. Fitted coefficients are not significance tests.')}</HelpTip></div>}
        {(['onesample_t','ttest','paired_t','bootstrap_mean_ci','fisher_exact','binomial_test','sign_test','poisson_regression'].includes(config.method)||config.method==='welch_anova'&&config.welch_contrasts==='all_pairs')&&<SelectField disabled={busy} label={t('Confidence level')} value={String(config.confidence_level??.95)} onChange={value=>change('confidence_level',Number(value))} options={confidenceOptions(config.confidence_level)}/>}{config.method==='welch_anova'&&<div className="context-help"><label><input type="checkbox" aria-label={t('Pairwise mean contrasts')} disabled={busy} checked={config.welch_contrasts==='all_pairs'} onChange={event=>change('welch_contrasts',event.target.checked?'all_pairs':'none')}/> {t('Pairwise mean contrasts')}</label><HelpTip label={t('Pairwise mean contrasts')}>{t('All typed group pairs across every selected feature form one Holm family. Effects are first minus second. Confidence intervals are pointwise, not simultaneous. Contrasts do not require a significant omnibus test.')}</HelpTip></div>}{randomHoldoutMethods.has(config.method)&&<SelectField disabled={busy} label={t("Observation unit")} value={config.observation_unit||'unknown'} options={['unknown','independent','time','grouped'].map(value=>({value,label:t(value)}))} onChange={v=>change('observation_unit',v as AnalysisConfig['observation_unit'])}/>} {config.method === 'correlation' && <SelectField label={t("상관계수")} value={config.correlation} onChange={value => change('correlation', value as 'pearson' | 'spearman')} options={[{ value: 'pearson', label: t("Pearson · 선형 상관") }, { value: 'spearman', label: t("Spearman · 순위 상관") }]} />}
        <AnalysisScope disabled={busy} config={config} scope={validatedKey===validationKey?preflight?.scope:undefined} rows={dataset?.rows||0} change={patch=>{setConfig({...config,...patch});setResult(null);onResult(null);}} />{config.method==='kruskal'&&<p className="small-note">{t('Kruskal–Wallis excludes groups with fewer than 5 valid values in each selected numeric feature. At least two groups must remain. Excluded groups are shown before execution and in the result.')}</p>}
              </fieldset>{hasOptionalSettings&&<details className="analysis-optional-settings"><summary>{t('Optional model settings')}{changedSettings.length>0&&<span className="badge">{tx('{0} changed',[changedSettings.length])}</span>}</summary><fieldset disabled={busy} className="analysis-settings-fields">{['ridge','lasso','elasticnet','huber','quantile_regression','svr'].includes(config.method) && <NumericParameter label="규제 강도 / SVR C" value={config.alpha??1} min={.000001} max={100000} step="any" onChange={value=>change('alpha',value)}/>}
        {config.method === 'kmeans' && <NumericParameter label="군집 수 (K)" value={config.k??3} min={2} max={12} step={1} onChange={value=>change('k',value)}/>}
        {config.method === 'dbscan' && <><NumericParameter label="이웃 거리 (eps)" value={config.eps??.7} min={.000001} max={20} step="any" onChange={value=>change('eps',value)}/><NumericParameter label="최소 이웃 수" value={config.min_samples??5} min={2} max={100} step={1} onChange={value=>change('min_samples',value)}/></>}
        {['isolation_forest', 'lof'].includes(config.method) && <NumericParameter label="예상 이상치 비율" value={config.contamination??.05} min={.001} max={.5} step="any" onChange={value=>change('contamination',value)}/>}
        {['kmeans','dbscan','pca','isolation_forest'].includes(config.method) && <div className="context-help">{t('Input preprocessing')}<HelpTip label={t('Input preprocessing')}>{t('Standardizes features and excludes missing rows. Row counts and parameters appear in results.')}</HelpTip></div>}
<button type="button" className="button" disabled={!changedSettings.length||busy} onClick={()=>{setConfig(resetAnalysisSettings(config));setResult(null);onResult(null);}}>{t('Reset model settings')}</button><AnalysisOptions config={config} dataset={dataset} section="parameters" change={next=>{setConfig(next);setResult(null);onResult(null);}}/>{modelMethod && <label className="field analysis-persist-option"><span><input type="checkbox" aria-label={t("모델 보관 · 전체 행 결과 데이터셋 만들기")} checked={!!config.persist_model} disabled={busy} onChange={e => change('persist_model', e.target.checked)} /> {t("모델 보관 · 전체 행 결과 데이터셋 만들기")}</span><small>{t("Optional: creates an input snapshot and a full-row result dataset. Leave off for analysis and dashboard results. DBSCAN: up to 10,000 rows.")}</small></label>}</fieldset></details>}{changedSettings.length>0&&<p className="analysis-changed-settings">{changedSettings.join(' · ')}</p>}    </aside></details>);
  function formatResultCell(column:string,value:Cell,row:Record<string,Cell>){
    if(!result||!selectedTable)return undefined;
    const specialized=result.diagnostic_key?diagnosticCellText(column,value,row,t)
      :result.mean_inference||result.hotelling?inferenceCellText(column,value,row)
      :result.method==='bootstrap_mean_ci'?bootstrapCellText(column,value,row)
      :result.method==='welch_anova'?welchCellText(column,value,row,t)
      :result.method==='ks_2samp'?ksCellText(column,value,row,t)
      :correlationCellText(result,selectedTable,column,value,row,number);
    return specialized??pValueCellText(result.method,column,value,row,t);
  }
  const analysisResultTable=result&&!result.column_results&&result.tables.length>0&&
    <section className="analysis-result-table">
      <div className="section-heading">
        <div className="result-table-heading">
          <h2>{t("결과 테이블")}</h2>
          <ResultTablePicker tables={result.tables} value={tableIndex} onChange={setTableIndex}/>
        </div>
        {selectedTable&&<div className="result-table-actions">
          <button type="button" className="button" disabled={busy||!canSave||!runId} onClick={()=>saveResult('table')}>
            <LayoutDashboard size={16} aria-hidden="true"/>{t('Send selected table to dashboard')}
          </button>
          <button type="button" className="button" onClick={()=>download(csvText(selectedTable.rows,selectedTable.columns),`${result.method}-${tableIndex}.csv`,'text/csv')}>
            <ArrowDownToLine size={16} aria-hidden="true"/>{t("선택 테이블 CSV 내보내기")}
          </button>
        </div>}
      </div>
      {displayedTable&&selectedTable&&!(regressionTable&&coefficientDetailsOpen)&&<Table
        columns={displayedTable.columns} rows={displayedTable.rows} cellText={formatResultCell}
        translateHeaders={regressionTable||selectedTable.title==='Stepwise selection path'||!!result.mean_inference||!!result.hotelling||!!result.diagnostic_key||['hdbscan','bootstrap_mean_ci','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering','binomial_test','sign_test','chi_square_gof','poisson_regression'].includes(result.method) ? analysisColumnMessage : false}/>}
      {regressionTable&&selectedTable&&<details className="regression-coefficient-details" open={coefficientDetailsOpen} onToggle={event=>setCoefficientDetailsOpen(event.currentTarget.open)}>
        <summary>{t("Coefficient precision and status")}</summary>
        {coefficientDetailsOpen&&(()=>{const details=regressionCoefficientDetails(selectedTable,t);return <Table columns={details.columns} rows={details.rows} translateHeaders label={t("Coefficient precision and status")}/>;})()}
      </details>}
    </section>;
  const diagnosticPicker=storedResult&&<DiagnosticPicker result={storedResult} value={diagnosticKey} change={chooseDiagnostic}/>;
  const workflowControl=<AnalysisWorkflow guide={guide} method={config.method} busy={busy} hasResult={!!result}
    checking={checking||validatedKey!==validationKey} valid={!!preflight?.valid}
    onGuide={onGuide} onExplore={onExplore} onChart={onChart} onConfigure={showSettings}
    onRead={()=>{resultsRef.current?.scrollIntoView({block:'start'});resultsRef.current?.focus({preventScroll:true});}}/>;
  const analysisResultSummary=result&&<div className="analysis-result-summary">
    {!plottedColumnBatch&&<AnalysisRows result={result}/>}
    <ForecastReceipt result={result}/>
    <EvaluationDetails result={result} showRows={classifiers.includes(result.method)}/>
    <InferenceEvidence result={result}/>
    <FisherInference result={result}/>
    {!plottedColumnBatch&&<ResultInterpretation result={result}/>}
    {!result.column_results&&<GroupMeans result={result}/>}
    {result.metrics.length>0&&<div className="analysis-metrics">{result.metrics.map(metric=>{
      const pValue=pValueMetricText(metric,t);
      const fisher=fisherMetricText(result,metric,number,t);
      const formatted=diagnosticMetricText(result,metric,t)??inferenceMetricText(result,metric)
        ??bootstrapMetricText(result,metric)??welchMetricText(result,metric,t)??ksMetricText(result,metric,t)
        ??fisher??pValue;
      return <div key={metric.label}>
        <span>{analysisMetricLabel(result.method,metric.label,t,tx)}</span>
        <strong title={formatted!=null?String(metric.value??''):undefined}
          className={formatted!=null&&(fisher==null||fisherLimitedMetric(result,metric)||pValue!=null)?'inference-metric-status':undefined}>
          {formatted??number(metric.value)}
        </strong>
      </div>;
    })}</div>}
  </div>;
  const actionView=qqBatch&&view==='summary'?'plot':view;
  const analysisResults=<div className="analysis-main">
    <section ref={resultsRef} tabIndex={-1} className="panel analysis-results">
      <div className="section-heading">
        <div><FlaskConical size={18} aria-hidden="true"/><h2>{t("분석 결과")}</h2>{result&&<span className="badge">{t("완료")}</span>}</div>
        {actionResult&&runId&&<div className="analysis-result-actions">
          <select aria-label={t("대시보드 결과 종류")} value={actionView} onChange={event=>setView(event.target.value as typeof view)}>
            {!qqBatch&&<option value="summary">{t("지표 · 요약")}</option>}
            {actionResult.plot&&<option value="plot">{t("결과 그림")}</option>}
            {actionResult.tables.length>0&&<option value="table">{t("선택한 결과 테이블")}</option>}
          </select>
          <button type="button" className="button primary" disabled={busy||!canSave||actionView==='plot'&&!actionResult.plot}
            onClick={()=>qqIndex===undefined?saveResult(actionView):saveColumn(qqIndex,actionView)}>
            {t("Send to dashboard")}
          </button>
        </div>}
        {result&&<button type="button" className="icon-button" aria-label={t('Analysis result actions')} title={t('Analysis result actions')}
          aria-haspopup="menu" onClick={event=>contextMenu(event,[
            {label:t("JSON 내보내기"),run:()=>downloadJSON(qqEntry?.result??qqEntry??result,`${result.method}${qqEntry?`-${qqEntry.column}`:''}-result.json`)},
            ...(qqBatch?[{label:`${t("JSON 내보내기")} · ${t('Column comparison')}`,run:()=>downloadJSON(result,`${result.method}-result.json`)},
              ...(canSave&&runId?[{label:`${t("Send to dashboard")} · ${t('Column comparison')}`,run:()=>saveResult('table')}]:[])]:[]),
            ...(result.output_dataset_id?[{label:t("전체 행 결과를 차트로 열기"),run:()=>onOpenDataset(result.output_dataset_id!).catch(e=>setError(e.message))}]:[]),
          ])}>
          <MoreHorizontal size={18} aria-hidden="true"/>
        </button>}
      </div>
      {!busy&&storedResult&&workflow&&<AnalysisSequenceStep sequence={workflow} config={storedResult.parameters} hasResult compact reason={followUpMethodReason} onLaunch={onAnalysisSequence}/>}
      {!busy&&storedResult&&!workflow&&sequenceStep}
      {guide&&storedResult&&!workflow&&!sequence&&<details className="analysis-result-workflow">
        <summary>{t('Analysis steps')} · {t('Read and share')}</summary>
        {workflowControl}
      </details>}
      {diagnosticPicker}
      {busy?<AnalysisProgress restoring={restoring} status={activeJob?.status||null} cancelling={cancelling} error={cancelError}
        onCancel={!restoring&&shared&&activeJob&&['queued','running'].includes(activeJob.status)?()=>void cancel():undefined}/>
      :error||selectedDiagnostic.error?<div className="inline-error" role="alert">
        <Info size={22} aria-hidden="true"/><h3>{t("분석 조건을 확인해 주세요")}</h3><p>{error||t(selectedDiagnostic.error||'')}</p>
      </div>
      :activeJob?.status==='cancelled'?<Empty title={t("분석 작업을 취소했습니다.")}>{t("분석 방법과 변수를 선택하고 분석 실행을 누르세요.")}</Empty>
      :!result?<Empty title={t("데이터에서 새로운 인사이트를 발견하세요")}>
        {t("분석 방법과 변수를 선택하고 분석 실행을 누르세요.")}<br/>
        <button type="button" className="button analysis-start-settings" onClick={showSettings}><Sparkles size={15}/>{t("Go to analysis settings")}</button>
      </Empty>
      :<>
        <AnalysisNotes notes={result.notes} warnings/>
        {result.plot?<div className={`analysis-output-workspace ${analysisResultTable?'has-result-table':''}`}>
          <div className={`analysis-visual-review analysis-plot-${result.plot.kind}`}>
            {analysisResultSummary}
            <div className="analysis-primary-plot"><AnalysisPlot plot={result.plot} option={option} resultKey={JSON.stringify([runId,diagnosticKey])}/></div>
          </div>
          {analysisResultTable}
        </div>:<>{!plottedColumnBatch&&analysisResultSummary}{analysisResultTable}</>}
        {result.column_results&&<ColumnResults key={runId} result={result} selectedColumn={qqIndex}
          onColumnChange={qqBatch?index=>setQQSelection({result,index}):undefined}
          onSelect={(index,selection)=>{if(storedResult&&runId)onResult(storedResult,{job_id:runId,...(index!==null?{column_index:index}:{})},selection);}}
          onSave={saveColumn} canSave={canSave}/>}
        <ResultReadingGuide method={storedResult?.method||result.method}/>
        <details className="analysis-run-details">
          <summary>{t('Run details')}</summary>
          {plottedColumnBatch&&<AnalysisRows result={result}/>}
          <p className="small-note">{t("저장된 실행의 스냅샷 · 필터 변경 시 재학습하지 않음")}</p>
          <DiagnosticReceipt result={result}/><SurvivalReceipt result={result}/><DistributionDiagnosticReceipt result={result}/>
          <MixtureReceipt result={result}/><KsReceipt result={result}/><WelchReceipt result={result}/><DecompositionReceipt result={result}/>
          <AgglomerativeReceipt result={result}/><DensityReceipt result={result}/>{!result.column_results&&<BootstrapReceipt result={result}/>}
          <ResultBasisView basis={result.basis}/><AnalysisCompare key={runId} runId={runId} history={history}/>
          <AppliedParameters value={result.applied_parameters} centering={result.ols?.interaction_centering}/>
        </details>
        <AnalysisNotes notes={result.notes}/>
        {storedResult?.method==='mutual_information'&&dataset&&availableMethods.includes('regression')&&!(storedResult.basis?.filter_count)&&
          <ScreeningHandoff key={runId} result={storedResult} dataset={dataset} limit={analysisFeatureLimit('regression',featurePolicies,dataset.columns.length)} openRegression={inputs=>onRegressionSequence('regression',inputs)}/>}
        {storedResult&&<AnalysisFollowUps result={storedResult} dataset={dataset}
          availableMethods={availableMethods.filter(method=>!category||category.methods.includes(method)||!!onRestored)}
          guided={!!workflow||!!sequence} busy={busy} featureLimit={method=>analysisFeatureLimit(method,featurePolicies,dataset?.columns.length||0)}
          onSelect={applyAnalysisFollowUp} onChooseAnother={chooseAnotherMethod} reason={followUpMethodReason}/>}
      </>}
    </section>
    {result?.simulation&&runId&&<ScenarioPanel key={runId} result={result} runId={runId} onSave={onSave} canSave={canSave}/>}
  </div>;
  return <AnalysisAvailabilityContext.Provider value={availability}><div className="analysis-workbench"><div className={`analysis-layout ${hasExecution?'has-execution':'is-configuring'}`}><section className="panel workbench-method-row">
    {category&&!hasExecution&&!restoring&&methodChoiceOpen&&<AnalysisPurposeEntry category={category} onGuide={onPurpose}
      reason={id=>methodSampleReason(id,dataset?.rows)||unavailableReason(availability?.methods[id],t)}
      onMethod={id=>{if(id!==config.method)change('method',id);setMethodChoiceOpen(false);requestAnimationFrame(showSettings);}}/>}
    <details ref={methodChoiceRef} className="analysis-method-choice" open={methodChoiceOpen} onToggle={event=>setMethodChoiceOpen(event.currentTarget.open)}><summary><FlaskConical size={16} aria-hidden="true"/><strong>{method.label}</strong><span>{t("방법 선택")}</span></summary><MethodPicker responsivePreview key={`${mining?'mining':'statistics'}:${category?.id||'all'}`} title={category ? t(category.label) : mining ? t("마이닝 방법") : t("통계 분석 방법")} items={analysisPickerItems(mining,category?.methods,category?.label).map(item=>({...item,disabledReason:methodSampleReason(item.id,dataset?.rows)||unavailableReason(availability?.methods[item.id],t)}))} value={config.method} disabled={busy} onChange={id => change('method', id as AnalysisMethod)} /></details>{result&&<button type="button" className="button analysis-edit-settings" onClick={showSettings}><Settings2 size={15} aria-hidden="true"/>{t("분석 설정")}</button>}<ToolbarDisclosure closeOnSelect onOpenChange={open=>{if(open)setHistoryOpened(true);}} label={t("저장된 분석 실행")} icon={<History size={18}/>}><label className="field"><span>{t("저장된 분석 실행")}</span><select aria-label={t("저장된 분석 실행")} value="" disabled={busy||historyLoading} onChange={e => restore(e.target.value)}><option value="">{t("실행 결과를 선택해 복원하세요")}</option>{history.map(run => <option key={run.id} value={run.id}>{methods.find(m => m.method === run.method)?.label || run.method} · {formatDate(run.created_at)}</option>)}</select></label>{historyLoading&&<p role="status">{t("Loading…")}</p>}{historyError&&<p role="alert">{historyError}<button type="button" className="text-button" onClick={()=>setHistoryVersion(value=>value+1)}>{t("다시 조회")}</button></p>}<div className="button-row"><button className="text-button" disabled={historyOffset === 0 || busy || historyLoading} onClick={() => setHistoryOffset(v => Math.max(0, v - 20))}>{t("이전")}</button><button className="text-button" disabled={history.length < 20 || busy || historyLoading} onClick={() => setHistoryOffset(v => v + 20)}>{t("다음")}</button></div></ToolbarDisclosure>{!(guide&&storedResult&&!workflow&&!sequence)&&<details className="analysis-steps"><summary>{t('Analysis steps')}</summary>{workflowControl}</details>}</section>{hasExecution?<>{analysisResults}{analysisSettings}</>:analysisSettings}  </div></div></AnalysisAvailabilityContext.Provider>;
}
