import './features/charts/batchCharts.css';
import './features/charts/scatterDensity.css';
import {chartExportActions} from './features/charts/chartExport';
import {canDrillDensityCell,densityCellConditions,densityCellScatterConfig,densityOverviewConfig,keepsDensityCell,scatterDensityConfig,withoutDensityCell} from './features/charts/scatterDensity';
import {BatchChartPreview} from './features/charts/BatchChartPreview';
import {batchChartKinds,batchColumns,batchColumnCount,builderSelectionCharts,batchPreviewKeys,type BuilderSelection} from './features/charts/batchCharts';
import {refreshAutomaticTitle} from './features/charts/chartTitle';
import {ChartEvidenceData} from './features/charts/ChartEvidenceData';
import {ForestData} from './features/charts/ForestData';
import {MissingnessData} from './features/charts/MissingnessData';
import {QqData} from './features/charts/QqData';
import {NetworkData} from './features/charts/NetworkData';
import {GanttData} from './features/charts/GanttData';
import {AcfData} from './features/charts/AcfData';
import {BumpData} from './features/charts/BumpData';
import {AgreementData} from './features/charts/AgreementData';
import {OhlcData} from './features/charts/OhlcData';
import {MosaicData} from './features/charts/MosaicData';
import {ComparisonData} from './features/charts/ComparisonData';
import {DistributionData} from './features/charts/DistributionData';
import {canAddWidget,MAX_BOARD_WIDGETS} from './features/dashboards/widgetPolicy';
import {hasPointSample} from './features/charts/chartOptions';
import {chartGuidance} from './features/charts/chartGuidance';
import {HelpTip} from './features/inputs/HelpTip';
import {rankChartColumns,recommendChartColumns} from './features/charts/chartRecommendations';
import {updateChartPresentation} from './features/charts/chartPresentation';
import {ChartPresentationControls,ScatterLineControl} from './features/charts/ChartPresentationControls';
import {ColumnRecommendations} from './features/charts/ColumnRecommendations';
import {changeChartInput,chartComputation,chartQueryKey,chartRenderKey,chartResultKey,chartInputIssues,chartAvailabilityFromProfile,chartAvailabilityProfile,categoryBarShortcuts,rankCategoryBars,rotateCategoryBars,temporal} from './features/charts/builderContract';
import {BuilderSectionNavigation,useBuilderSections} from './features/charts/BuilderSectionNavigation';
import {createPortal} from 'react-dom';
import {MetricPicker} from './features/metrics/MetricPicker';
import {metricChartKinds,type MetricVersion} from './features/metrics/model';
import {useContextMenu} from './features/context-menu/ContextMenu';
import { ChartInputs, chartDefaults } from './features/charts/ChartInputs';
import { useLocale, t, tr, tx } from './i18n';
import { useDatasetVersion } from './DatasetVersions';
import {ChartResultCache} from './features/charts/chartResultCache';
import {ChartTypeGallery} from './features/charts/ChartTypeGallery';
import { chartPickerItems } from './pickerCatalog';
import { DatasetTable } from './features/tables/DatasetTable';
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ArrowDownToLine, Check, ChevronDown, Filter, Plus, Settings2, SlidersHorizontal } from 'lucide-react';
import {frameTask} from './lib/async/frameTask';
import { api, number, post } from './api';
import { ChartView, type ChartInstance } from './features/charts/ChartViewLazy';
import { chartOption } from './features/charts/localizedChartOptions';
import { Empty, Loading, SelectField } from './components';
import type { Board, ChartConfig, ChartKind, ChartResult, ChartSelection, Dataset } from './types';

export function Builder({ dataset, config:baseConfig, setConfig:onConfigChange, selection, onSelectionChange, onSave, onSaveBatch, saving=false, boards, boardId, setBoardId, editing, onChart, actionsTarget }: { actionsTarget?:HTMLElement|null; selection?:BuilderSelection|null; onSelectionChange?:(value:BuilderSelection|null)=>void; dataset: Dataset | null; config: ChartConfig; setConfig: (config: ChartConfig) => void; onSave: (config?:ChartConfig) => void; saving?:boolean; onSaveBatch?:(configs:ChartConfig[])=>void; boards: Board[]; boardId: string; setBoardId: (id: string) => void; editing: boolean; onChart: (chart: ChartInstance | null) => void }) {
  const contextMenu=useContextMenu();
  const sections=useBuilderSections();
  const dataVersion = useDatasetVersion(dataset?.id || '');
  const [collapsedScope,setCollapsedScope]=useState<string|null>(null);
  const [batchWidth,setBatchWidth]=useState(0);
  const [typeNotice,setTypeNotice]=useState<{datasetId:string|undefined;kind:ChartKind;messages:string[]}|null>(null);
  const [chartsPerRow,setChartsPerRow]=useState(()=>{try{const value=localStorage.getItem('prism.batchChartColumns.v1');return value&&['auto','1','2','3','4'].includes(value)?value:'auto';}catch{return 'auto';}});
  const changeChartsPerRow=(value:string)=>{if(!['auto','1','2','3','4'].includes(value))return;setChartsPerRow(value);try{localStorage.setItem('prism.batchChartColumns.v1',value);}catch{/* Keep the layout for this session. */}};
  const [localSelection,setLocalSelection]=useState<BuilderSelection|null>(null);
  const batchSelection=selection===undefined?localSelection:selection;
  const setBatchSelection=(value:BuilderSelection|null)=>onSelectionChange?onSelectionChange(value):setLocalSelection(value);
  const batch=useMemo(()=>editing?[]:builderSelectionCharts(batchSelection,dataset,baseConfig,refreshAutomaticTitle),[batchSelection,dataset,baseConfig,editing]);
  const batchKeys=useMemo(()=>batchPreviewKeys(batch),[batch]);
  const customBatch=!!batchSelection?.charts&&batchSelection.scope===dataset?.id&&!editing;
  const activeIndex=customBatch?Math.min(batchSelection?.active_index||0,Math.max(0,batch.length-1)):0;
  const [pointPreview,setPointPreview]=useState<{datasetId:string;base:ChartConfig;config:ChartConfig}>();
  const preview=pointPreview&&pointPreview.datasetId===dataset?.id&&pointPreview.base===baseConfig?pointPreview.config:undefined;
  const config=customBatch?batch[activeIndex]||baseConfig:preview??baseConfig;
  const [pointViews,setPointViews]=useState<{
    datasetId:string;
    origin?:Pick<ChartConfig,'point_mode'|'max_points'>;
    drill?:{selection:ChartSelection;version:string;previous:Pick<ChartConfig,'cross_filters'|'point_mode'|'max_points'>};
  }|null>(null);
  const pointView=pointViews?.datasetId===dataset?.id?pointViews:null;
  const drill=config.kind==='scatter'&&pointView?.drill?.selection.conditions.every(condition=>config.cross_filters?.includes(condition))?pointView.drill:null;
  const staleDrill=!!drill&&drill.version!==dataVersion;
  const setConfig=(input:ChartConfig)=>{
    setTypeNotice(null);
    setPointPreview(undefined);
    if(drill&&!keepsDensityCell(config,input)){
      input=withoutDensityCell(input,drill.selection.conditions,drill.previous.cross_filters);
      setPointViews(null);
    }else if(config.kind==='density2d'&&input.kind!==config.kind)setPointViews(null);
    const next=refreshAutomaticTitle(input);
    if(customBatch&&batchSelection){const charts=batch.map((chart,index)=>index===activeIndex?next:chart);setBatchSelection({...batchSelection,charts});onConfigChange(charts[0]);}
    else onConfigChange(next);
  };
  const batchScope=`${dataset?.id}:${config.kind}`;
  const batchMode=customBatch||(!editing&&!config.metric&&batchChartKinds.has(config.kind)&&batchSelection?.scope===batchScope);
  const settingsCollapsed=batchMode&&batch.length>1&&collapsedScope!==null&&collapsedScope===dataset?.id;
  useEffect(()=>{if(!settingsCollapsed&&collapsedScope!==null)setCollapsedScope(null);},[settingsCollapsed,collapsedScope]);
  const visibleColumns=batchColumnCount(batchWidth,batch.length,chartsPerRow);
  useLayoutEffect(()=>{
    const node=sections.preview.current;
    if(!batchMode||!node)return;
    const measure=()=>setBatchWidth(node.clientWidth);
    measure();
    if(typeof ResizeObserver==='undefined')return;
    const task=frameTask(measure);
    const observer=new ResizeObserver(()=>task.request());
    observer.observe(node);
    return()=>{observer.disconnect();task.cancel();};
  },[batchMode,sections.preview]);
  const batchNames=batchMode&&!customBatch?batch.map(chart=>chart.y):[];
  const batchIssues=useMemo(()=>[...new Set(batch.flatMap(item=>chartInputIssues(item,dataset)))],[batch,dataset]);
  const [computed, setComputed] = useState<{key:string;value:ChartResult}|null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [requestRevision,setRequestRevision]=useState(0);
  const hasRequestedPreview=useRef(false);
  const [chart, setChart] = useState<ChartInstance | null>(null);
  const handleChartReady = useCallback((instance: ChartInstance | null) => { setChart(instance); onChart(instance); }, [onChart]);
  const [tableVisible, setTableVisible] = useState(false);
  const [pinnedMetric,setPinnedMetric]=useState<MetricVersion|null>(null);
  const [metricError,setMetricError]=useState('');
  const matchingMetric=pinnedMetric&&config.metric?.id===pinnedMetric.id&&config.metric.version===pinnedMetric.version&&pinnedMetric.dataset_id===dataset?.id?pinnedMetric:null;
  const mappingDataset=useMemo(()=>dataset&&matchingMetric?.columns?{...dataset,columns:matchingMetric.columns,rows:matchingMetric.rows??dataset.rows}:dataset,[dataset,matchingMetric]);
  const chartAvailabilityByKind=useMemo(()=>{
    const profile=chartAvailabilityProfile(mappingDataset);
    return Object.fromEntries(chartPickerItems.map(item=>[item.id,chartAvailabilityFromProfile(item.id as ChartKind,profile)]));
  },[mappingDataset]);
  const recommendationDataset=config.metric?null:mappingDataset;
  const ranking=useMemo(()=>recommendationDataset?rankChartColumns(recommendationDataset):undefined,[recommendationDataset]);
  const columnRecommendation=useMemo(()=>mappingDataset&&ranking?recommendChartColumns(config,mappingDataset,{remapGeneric:true,ranking}):null,[config,mappingDataset,ranking]);
  const previewDataset=mappingDataset&&matchingMetric?.rows!=null?{...mappingDataset,id:matchingMetric.physical_version_id,rows:matchingMetric.rows}:dataset;
  const change = <K extends keyof ChartConfig>(key: K, value: ChartConfig[K]) => setConfig({ ...config, [key]: value });
  const computationKey=chartQueryKey(config);
  const computation=useMemo(()=>chartComputation(config),[computationKey]);
  const sourceVersion=config.metric?matchingMetric?.physical_version_id||'pending':dataVersion;
  const requestKey=chartResultKey(dataset?.id||'',sourceVersion,config);
  // Source version alone cannot identify a live related filter or an upstream join.
  const reusable=dataset?.kind==='file'&&!config.metric&&!config.related_filters?.length;
  // Batched previews include preview-only receipts. Keep their LRU separate
  // from the single-chart cache and release it when leaving batch mode.
  const batchCache=useMemo(()=>batchMode?new ChartResultCache<ChartResult>({maxEntries:100,maxBytes:16*1024*1024,maxEntryBytes:2*1024*1024}):null,[batchMode,dataset,sourceVersion]);
  const previewCache=useMemo(()=>new ChartResultCache<ChartResult>({maxEntries:6,maxBytes:6*1024*1024,maxEntryBytes:2*1024*1024}),[dataset,sourceVersion]);

  const inputIssues=config.metric&&!matchingMetric?[]:chartInputIssues(config,mappingDataset);
  const issueKey=inputIssues.join('\n');
  const result=computed?.key===requestKey&&!inputIssues.length?computed.value:null;
  const targetBoard=boards.find(board=>board.id===boardId);
  const canSave=!saving&&!!dataset&&!!result&&!loading&&!error&&!!targetBoard&&targetBoard.role!=='viewer'&&(editing||canAddWidget(targetBoard.widgets));
  const save=()=>{if(canSave)onSave(config);};
  useEffect(() => {
    if (staleDrill&&drill&&pointView) {
      setPointViews({...pointView,drill:undefined});
      switchPointView(densityOverviewConfig(config,drill.selection,drill.previous));
      return;
    }
    if (!dataset||batchMode) {setLoading(false);return;}
    if(config.metric&&!matchingMetric){setComputed(null);setLoading(!metricError);setError(metricError);return;}
    if(inputIssues.length){setComputed(null);setLoading(false);setError('');return;}
    const recent=reusable?previewCache.get(requestKey):undefined;
    if(recent){setComputed({key:requestKey,value:recent});setError('');setLoading(false);return;}
    const controller = new AbortController();
    setLoading(true); setError(''); setComputed(null);
    const timer = setTimeout(() => {
      hasRequestedPreview.current=true;
      api<ChartResult>(`/datasets/${dataset.id}/chart`, { ...post(computation), signal: controller.signal }).then(value => { if (!controller.signal.aborted) {
        if(reusable)previewCache.set(requestKey,value);
        setComputed({key:requestKey,value});
      } }).catch(error => { if (!controller.signal.aborted) setError(error.message); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, hasRequestedPreview.current ? 250 : 0);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [requestKey, matchingMetric, metricError,issueKey,requestRevision,batchMode,reusable,previewCache,staleDrill]);
  useEffect(()=>{if(pointViews&&pointViews.datasetId!==dataset?.id)setPointViews(null);},[dataset?.id,pointViews]);
  useEffect(()=>{if(batchMode){setChart(null);onChart(null);}},[batchMode]);
  const language=useLocale();
  const renderKey=chartRenderKey(config);
  const option = useMemo(() => result && result.kind === config.kind ? chartOption(config, result) : null, [renderKey, result, language]);
  const densityConfig=!batchMode&&!drill?scatterDensityConfig(config,mappingDataset):null;
  const densityCells=useMemo(()=>{
    if(!result?.density2d||!canDrillDensityCell(config))return [];
    return (result.selections||[]).flatMap((selection,index)=>{
      const row=result.data[index] as {value?:number}|undefined;
      return row?.value&&densityCellConditions(config,selection)
        ?[{value:String(index),label:`${selection.label} · ${t('Count')} ${number(row.value)}`}]:[];
    });
  },[config,result,language]);
  const switchPointView=(next:ChartConfig)=>{
    if(dataset)setPointPreview({datasetId:dataset.id,base:baseConfig,config:refreshAutomaticTitle(next)});
    sections.preview.current?.focus({preventScroll:true});
  };
  const drillDensityCell=densityCells.length&&dataset?(selection:ChartSelection)=>{
    const next=densityCellScatterConfig(config,selection);
    if(!next)return;
    const {cross_filters,point_mode,max_points}=config;
    setPointViews({datasetId:dataset.id,origin:pointView?.origin,drill:{selection,version:dataVersion,previous:{cross_filters,point_mode,max_points}}});
    switchPointView(next);
  }:undefined;
  const choices = (numeric = false, allowTime = false) => (mappingDataset?.columns || []).filter(col => !numeric || col.numeric || (allowTime && temporal(col.dtype))).map(col => ({ value: col.name, label: `${col.numeric ? '# ' : temporal(col.dtype) ? t("시간 ") : 'Aa '}${col.name}` }));
  const batchRoom=!saving&&!!targetBoard&&targetBoard.role!=='viewer'&&targetBoard.widgets.length+batch.length<=MAX_BOARD_WIDGETS;
  const saveBatch=(items:ChartConfig[])=>{if(!saving&&onSaveBatch&&targetBoard?.role!=='viewer'&&targetBoard&&items.length&&targetBoard.widgets.length+items.length<=MAX_BOARD_WIDGETS)onSaveBatch(items);};
  const saveActions=<div className="save-chart">{!editing&&targetBoard?.role!=='viewer'&&targetBoard&&targetBoard.widgets.length+(batchMode?batch.length:1)>MAX_BOARD_WIDGETS&&<p role="status" className="small-note">{t("A dashboard supports up to 100 widgets.")}</p>}{!editing&&<SelectField label={t("Destination dashboard")} value={boardId} onChange={setBoardId} options={boards.filter(b => b.role !== 'viewer').map(board => ({ value: board.id, label: board.name }))} />}<div className="context-action">{batchMode?<button type="button" className="button primary full" disabled={!onSaveBatch||!batchRoom||!batch.length||!!batchIssues.length} onClick={()=>saveBatch(batch)}><Plus size={16}/>{tx('Send {0} charts',[batch.length])}</button>:<button className="button primary full" onClick={save} disabled={!canSave}>{editing ? <Check size={16} /> : <Plus size={16} />}{editing ? t("저장") : t("Send to dashboard")}</button>}{!editing&&<HelpTip label={t('Dashboard placement')}>{t('보낸 차트는 대시보드의 미배치 위젯에서 위치와 크기를 정하세요.')}</HelpTip>}</div></div>;
  const changeKind=(id:string)=>{
    const kind=id as ChartKind;
    if(kind===config.kind)return;
    const next={...chartDefaults(config,kind,mappingDataset),...(config.metric?{y:config.y,aggregation:config.aggregation}:{})};
    const changedInputs=(['x','y','group'] as const).flatMap(key=>{
      if(!config[key]||config[key]===next[key])return [];
      const label=key==='x'?'X':key==='y'?'Y':t('Series group');
      const input=`${label} · ${config[key]}`;
      return [next[key]
        ?tr`${input} changed because this chart requires a different column type or role.`
        :tr`${input} was cleared because the selected chart uses different inputs.`];
    });
    if(batchMode&&!customBatch){
      const available=new Set(batchChartKinds.has(kind)?batchColumns(mappingDataset,next):[]);
      const names=batchNames.filter(name=>available.has(name));
      const removed=batchNames.filter(name=>!available.has(name));
      if(removed.length){
        changedInputs.push(tr`Y columns cleared for the selected chart type: ${removed.join(', ')}.`);
      }
      if(batchChartKinds.has(kind))setBatchSelection({scope:`${dataset?.id}:${kind}`,names});
      else setBatchSelection(null);
    }
    setConfig(next);
    if(changedInputs.length)setTypeNotice({kind,datasetId:dataset?.id,messages:changedInputs});
  };
  const revealSettings=()=>{
    setCollapsedScope(null);
    requestAnimationFrame(()=>{
      sections.settings.current?.focus({preventScroll:true});
      sections.settings.current?.scrollIntoView({block:'start',behavior:'instant'});
    });
  };
  return <div className="builder-workspace"><div className="builder-layout" data-settings-collapsed={settingsCollapsed}>
    {!editing&&<BuilderSectionNavigation sections={sections} onSettings={revealSettings}/>}
    <ChartTypeGallery sectionRef={sections.gallery} id={sections.galleryId} availability={chartAvailabilityByKind} items={config.metric?chartPickerItems.filter(item=>metricChartKinds.has(item.id)):chartPickerItems} value={config.kind} onChange={changeKind}/>
    <div className="builder-main">
      {batchMode&&batchCache&&dataset?<section ref={sections.preview} id={sections.previewId} tabIndex={0} className="batch-chart-section">
        <div className="batch-chart-toolbar">
          <h2>{tx('{0} charts',[batch.length])}</h2>
          <div className="batch-chart-layout-controls">
            <SelectField label={t('Charts per row')} searchable={false} required value={chartsPerRow} onChange={changeChartsPerRow} options={[
              {value:'auto',label:chartsPerRow==='auto'&&batch.length?tr`Automatic (${visibleColumns} columns)`:t('Automatic')},
              ...['1','2','3','4'].map(value=>({value,label:value})),
            ]}/>
            {chartsPerRow!=='auto'&&visibleColumns<Math.min(batch.length,Number(chartsPerRow))&&<span className="small-note">{tx('{0} columns shown',[visibleColumns])}</span>}
            {batch.length>1&&<button type="button" className="button batch-settings-toggle" aria-expanded={!settingsCollapsed} aria-controls={sections.settingsId}
              onClick={()=>setCollapsedScope(settingsCollapsed?null:dataset.id)}>{t(settingsCollapsed?'Show chart settings':'Collapse settings to compare')}</button>}
          </div>
          {settingsCollapsed&&!actionsTarget&&<div className="batch-comparison-actions">{saveActions}</div>}
        </div>
        {!batch.length?<Empty title={t('Select Y columns')}/>:<div className="batch-chart-grid" style={{gridTemplateColumns:`repeat(${visibleColumns},minmax(0,1fr))`}}>
          {batch.map((item,index)=><BatchChartPreview cache={batchCache} key={`${dataset.id}:${batchKeys[index]}`} dataset={dataset} version={sourceVersion} config={item} showTitle={customBatch} onSave={saveBatch}
            onEdit={()=>{setBatchSelection({scope:dataset.id,names:[],charts:batch,active_index:index});revealSettings();}}
            canSave={!saving&&!!targetBoard&&targetBoard.role!=='viewer'&&canAddWidget(targetBoard.widgets)&&!!onSaveBatch}/>)}
        </div>}
      </section>:<section ref={sections.preview} id={sections.previewId} tabIndex={0} onContextMenu={event=>contextMenu(event,[{label:t("Send to dashboard"),disabled:!canSave,run:save},...chartExportActions(result&&!loading?chart:null,loading?null:result,config.title)])} className="panel chart-preview"><div className="preview-heading"><div className="chart-preview-title"><h2>{config.title || t("제목 없는 차트")}</h2><HelpTip label={t('How to read this chart')}>{t(chartGuidance[config.kind].read)}</HelpTip></div><div className="preview-actions"><button className="icon-button" aria-label={t("Export chart")} title={t("Export chart")} aria-haspopup="menu" onClick={event=>contextMenu(event,chartExportActions(chart,result,config.title))} disabled={!result||loading}><ArrowDownToLine size={17}/></button></div></div>
        {categoryBarShortcuts(config,mappingDataset)&&<div className="chart-bar-actions" role="group" aria-label={t('Bar chart actions')}><button type="button" className="button" onClick={()=>setConfig(rankCategoryBars(config))}>{t(config.sort_by==='value'&&config.sort_desc?'Sort by value ascending':'Sort by value descending')}</button><button type="button" className="button" onClick={()=>setConfig(rotateCategoryBars(config))}>{t(config.kind==='bar'?'Switch to horizontal bars':'Switch to vertical bars')}</button></div>}
        {(densityConfig||drill||config.kind==='density2d'&&(pointView?.origin||drillDensityCell))&&<div className="scatter-density-controls">
          {densityConfig&&dataset&&<button type="button" className="button" onClick={()=>{
            setPointViews({datasetId:dataset.id,origin:{point_mode:config.point_mode,max_points:config.max_points}});
            switchPointView(densityConfig);
          }}>{t('Show full 2D density')}</button>}
          {config.kind==='density2d'&&pointView?.origin&&<button type="button" className="button" onClick={()=>{
            switchPointView({...config,kind:'scatter',...pointView.origin});
            setPointViews(null);
          }}>{t('Back to scatter')}</button>}
          {drillDensityCell&&<div className="density-cell-picker">
            <p className="small-note">{t('Click an occupied cell to see its raw points.')}</p>
            <SelectField label={t('Density cell')} value="" options={densityCells} searchable required onChange={value=>{
              const selection=result?.selections?.[Number(value)];
              if(selection)drillDensityCell(selection);
            }}/>
          </div>}
          {drill&&pointView&&<><button type="button" className="button" onClick={()=>{
            switchPointView(densityOverviewConfig(config,drill.selection,drill.previous));
            setPointViews({...pointView,drill:undefined});
          }}>{t('Back to full density')}</button><p className="small-note" role="status">{tx('Density cell: {0}',[drill.selection.label])}</p></>}
        </div>}
        {!dataset ? <Empty title={t("데이터를 불러와 시작하세요")}>{t("Upload a file or select a connected dataset.")}</Empty> : inputIssues.length ? <Empty title={t('Complete the required chart inputs.')}>{t('Check the input requirements under data mapping.')}</Empty> : loading ? <Loading text={t(config.metric&&!matchingMetric?'Loading metric definition…':'전체 데이터로 차트를 계산하고 있습니다…')} /> : error ? <div className="inline-error" role="alert"><SlidersHorizontal size={22} /><h3>{t("Unable to load the chart.")}</h3><p>{error}</p><button type="button" className="button" onClick={()=>{setMetricError('');setRequestRevision(value=>value+1);}}>{t("다시 시도")}</button></div> : option && <ChartView option={option} onSelect={drillDensityCell} accessibleLabel={drillDensityCell?t('Click an occupied cell to see its raw points.'):undefined} onReady={handleChartReady} />}
        {result&&<div className="chart-caption">
          <span className="chart-row-scope">
            {result.basis?.filter_count&&result.total_rows!=null
              ? tx('Rows matching filters: {0} of {1}',[number(result.source_rows),number(result.total_rows)])
              : <>{t('Source rows')} · {number(result.source_rows)}</>}
            {result.note&&<HelpTip label={t('Calculation basis')}>{t(result.note)}</HelpTip>}
          </span>
          {result.truncated&&!hasPointSample(result)&&<span className="badge warning">{t("일부 결과 표시")}</span>}
        </div>}
        {result?.distribution&&<DistributionData result={result}/>}
        {result?.comparison&&<ComparisonData result={result}/>}
        {result?.mosaic&&<MosaicData result={result}/>}
        {result?.ohlc&&<OhlcData result={result}/>}
        {result&&(result.aggregation||result.distribution_summary||result.density2d||result.histogram)&&<ChartEvidenceData result={result}/>} {result?.forest&&<ForestData result={result}/>} {result?.gantt&&<GanttData result={result}/>} {result?.network&&<NetworkData result={result}/>} {result?.qq&&<QqData result={result}/>} {result?.missingness&&<MissingnessData result={result}/>}
        {(result?.acf||result?.pacf)&&<AcfData result={result!}/>}
        {result?.bump&&<BumpData result={result}/>}
        {result?.agreement&&<AgreementData result={result}/>}
      </section>}
      <section className="panel data-preview"><div className="section-heading"><div><h2>{t("원본 데이터 미리보기")}</h2><span className="muted">{tx("화면 영역 조회 / 전체 {0}행",[number(previewDataset?.rows)])}</span></div><button className="text-button" aria-expanded={tableVisible} aria-controls="builder-data-preview" onClick={() => setTableVisible(!tableVisible)}>{tableVisible ? t("접기") : t("펼치기")} <ChevronDown size={13} /></button></div>{tableVisible && previewDataset && <div id="builder-data-preview"><DatasetTable key={previewDataset.id} dataset={previewDataset} /></div>}</section>
    </div>
    <aside ref={sections.settings} id={sections.settingsId} tabIndex={-1} className="config-panel panel" hidden={settingsCollapsed}><div className="config-title"><Settings2 size={17} /><h2>{t("차트 설정")}</h2><div className="source-pill"><span className="status-dot" /><span title={dataset?.name}>{dataset?.name || t("데이터 선택 필요")}</span></div></div>


      <div className="config-section"><span className="config-label"><SlidersHorizontal size={13} /> {t("데이터 매핑")}<HelpTip label={t('Chart input guide')}>{t(chartGuidance[config.kind].inputs)}</HelpTip></span>
        {customBatch&&<SelectField searchable label={t('Chart to edit')} value={String(activeIndex)} options={batch.map((chart,index)=>({value:String(index),label:`${index+1}. ${chart.title||chart.kind}`}))} onChange={value=>setBatchSelection({...batchSelection!,active_index:Number(value)})}/>}
        {customBatch&&<button type="button" className="text-button" onClick={()=>{setBatchSelection(null);onConfigChange(config);}}>{t('Open selected chart only')}</button>}
        {!customBatch&&!editing&&!config.metric&&batchChartKinds.has(config.kind)&&<div className="batch-mode-control" role="group" aria-label={t('Chart creation mode')}><button type="button" className={!batchMode?'active':''} aria-pressed={!batchMode} onClick={()=>setBatchSelection(null)}>{t('Single chart')}</button><button type="button" className={batchMode?'active':''} aria-pressed={batchMode} onClick={()=>{if(!batchMode)setBatchSelection({scope:batchScope,names:[...new Set([config.y,...(config.measures||[])])].filter(Boolean)});}}>{t('Multiple charts')}</button></div>}
        {typeNotice?.kind===config.kind&&typeNotice.datasetId===dataset?.id&&<ul className="chart-input-issues" role="status">{typeNotice.messages.map(message=><li key={message}>{message}</li>)}</ul>}
        <ChartInputs ySelection={batchMode&&!customBatch?{value:batchNames,onChange:names=>{setBatchSelection({scope:batchScope,names});if(names[0]&&names[0]!==config.y)setConfig(changeChartInput(config,mappingDataset,'y',names[0]));}}:undefined} issues={batchMode?[]:inputIssues} dataset={mappingDataset} config={config} setConfig={setConfig} />
        {columnRecommendation&&<ColumnRecommendations key={config.kind} recommendation={columnRecommendation} sharedY={batchMode&&!customBatch} onApply={next=>setConfig(batchMode&&!customBatch?{...next,y:config.y}:next)}/>}
        {config.kind==='scatter'&&<ScatterLineControl config={config} onChange={setConfig}/>}
        {config.kind==='combo'&&<label className="chart-mark-toggle">
          <input type="checkbox" checked={!!config.presentation?.combo_points}
            onChange={event=>setConfig(updateChartPresentation(config,{combo_points:event.target.checked?true:undefined}))}/>
          {t('Show primary measure as points')}
        </label>}
        {batchMode&&!!batchIssues.length&&<ul className="chart-input-issues" role="alert">{batchIssues.map(message=><li key={message}>{t(message)}</li>)}</ul>}
      </div>
      {!customBatch&&<MetricPicker retryRevision={requestRevision} dataset={dataset} config={config} setConfig={setConfig} onPinnedDefinition={setPinnedMetric} onPinnedError={setMetricError}/>}
      {config.metric&&<div className="metric-mapping-note"><span className="badge neutral">{t('Snapshot metric')} · v{config.metric.version}</span><p>{t('Scheduled refreshes do not change this metric. Apply a new metric version to update its data.')}</p><p>{t('The metric fixes the measure, aggregation and base filters. Detach it to edit them.')}</p></div>}
      <div className="config-section"><span className="config-label">{t("기본 설정")}</span><label className="field"><span>{t("차트 제목")}</span><input value={config.title} maxLength={120} onChange={event => setConfig({...config,title:event.target.value,auto_title:false})} /></label></div>
      <details className="advanced-settings"><summary>{tx("고급 설정 · 필터와 스타일{0}",[config.filter_column ? t(" (필터 적용 중)") : ''])}</summary><div className="config-section"><span className="config-label"><Filter size={13} /> {t("데이터 필터")}</span><SelectField label={t("필터 열")} disabled={!!config.metric} value={config.filter_column} onChange={value => setConfig({...config,filter_column:value,filter_value:''})} options={choices()} empty={t("필터 없음")} />{config.filter_column && <><SelectField label={t("조건")} disabled={!!config.metric} value={config.filter_op} onChange={value => change('filter_op', value as ChartConfig['filter_op'])} options={[{ value: 'contains', label: t("문자열 포함") }, { value: 'eq', label: t("같음") }, { value: 'gt', label: t("숫자 초과 (>)") }, { value: 'lt', label: t("숫자 미만 (<)") }]} /><label className="field"><span>{t("기준값")}</span><input disabled={!!config.metric} value={config.filter_value} placeholder={t("비어 있으면 전체 데이터")} onChange={e => change('filter_value', e.target.value)} /></label></>}</div>
      <ChartPresentationControls config={config} dataset={mappingDataset} preview={option} batch={batchMode} onChange={setConfig}/>
      <div className="config-section"><span className="config-label">{t("차트 컬러")}</span><div className="color-swatches">{['#6c5ce7', '#38b9a0', '#68a6f1', '#f2ad58', '#e67b9e', '#334155'].map(color => <button key={color} style={{ background: color }} aria-label={tr`차트 색상 ${color}`} aria-pressed={config.color === color} onClick={() => change('color', color)}>{config.color === color && <Check size={14} />}</button>)}<input type="color" aria-label={t("사용자 지정 색상")} value={config.color} onChange={e => change('color', e.target.value)} /></div></div>
      </details>{actionsTarget?createPortal(saveActions,actionsTarget):!settingsCollapsed&&saveActions}
    </aside>
  </div></div>;
}
