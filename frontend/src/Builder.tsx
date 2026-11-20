import './features/charts/batchCharts.css';
import {BatchChartPreview} from './features/charts/BatchChartPreview';
import {batchChartKinds,builderSelectionCharts,batchPreviewKeys,type BuilderSelection} from './features/charts/batchCharts';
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
import {HelpTip} from './features/inputs/HelpTip';
import {recommendChartColumns} from './features/charts/chartRecommendations';
import {changeChartInput,chartComputation,chartQueryKey,chartResultKey,chartInputIssues,chartAvailability,temporal} from './features/charts/builderContract';
import {BuilderSectionNavigation,useBuilderSections} from './features/charts/BuilderSectionNavigation';
import {createPortal} from 'react-dom';
import {MetricPicker} from './features/metrics/MetricPicker';
import {metricChartKinds,type MetricVersion} from './features/metrics/model';
import {useContextMenu} from './features/context-menu/ContextMenu';
import { ChartInputs, chartDefaults } from './features/charts/ChartInputs';
import { useLocale, t, tr, tx } from './i18n';
import { useDatasetVersion } from './DatasetVersions';
import {ChartTypeGallery} from './features/charts/ChartTypeGallery';
import { chartPickerItems } from './pickerCatalog';
import { DatasetTable } from './features/tables/DatasetTable';
import { useEffect, useMemo, useState, type CSSProperties } from 'react';
import { ArrowDownToLine, Check, ChevronDown, Filter, Plus, Settings2, SlidersHorizontal } from 'lucide-react';
import { api, number, post } from './api';
import { ChartView, exportImage, type ChartInstance } from './features/charts/ChartView';
import { chartOption } from './features/charts/localizedChartOptions';
import { Empty, Loading, SelectField } from './components';
import type { Board, ChartConfig, ChartKind, ChartResult, Dataset } from './types';
const chartRoleLabels:Record<string,string>={group:'Series group',dimensions:'Dimensions',measures:'Additional measures',secondary_y:'Secondary Y (right axis)',lower:'Lower bound',upper:'Upper bound',target:'Target measure',size:'Point size',aggregation:'집계 방식'};

export function Builder({ dataset, config:baseConfig, setConfig:onConfigChange, selection, onSelectionChange, onSave, onSaveBatch, boards, boardId, setBoardId, editing, onChart, actionsTarget }: { actionsTarget?:HTMLElement|null; selection?:BuilderSelection|null; onSelectionChange?:(value:BuilderSelection|null)=>void; dataset: Dataset | null; config: ChartConfig; setConfig: (config: ChartConfig) => void; onSave: () => void; onSaveBatch?:(configs:ChartConfig[])=>void; boards: Board[]; boardId: string; setBoardId: (id: string) => void; editing: boolean; onChart: (chart: ChartInstance | null) => void }) {
  const contextMenu=useContextMenu();
  const sections=useBuilderSections();
  const dataVersion = useDatasetVersion(dataset?.id || '');
  const [chartsPerRow,setChartsPerRow]=useState(()=>{try{const value=localStorage.getItem('prism.batchChartColumns.v1');return value&&['auto','1','2','3','4'].includes(value)?value:'auto';}catch{return 'auto';}});
  const changeChartsPerRow=(value:string)=>{if(!['auto','1','2','3','4'].includes(value))return;setChartsPerRow(value);try{localStorage.setItem('prism.batchChartColumns.v1',value);}catch{/* Keep the layout for this session. */}};
  const [localSelection,setLocalSelection]=useState<BuilderSelection|null>(null);
  const batchSelection=selection===undefined?localSelection:selection;
  const setBatchSelection=(value:BuilderSelection|null)=>onSelectionChange?onSelectionChange(value):setLocalSelection(value);
  const batch=useMemo(()=>editing?[]:builderSelectionCharts(batchSelection,dataset,baseConfig,refreshAutomaticTitle),[batchSelection,dataset,baseConfig,editing]);
  const batchKeys=useMemo(()=>batchPreviewKeys(batch),[batch]);
  const customBatch=!!batchSelection?.charts&&batchSelection.scope===dataset?.id&&!editing;
  const activeIndex=customBatch?Math.min(batchSelection?.active_index||0,Math.max(0,batch.length-1)):0;
  const config=customBatch?batch[activeIndex]||baseConfig:baseConfig;
  const setConfig=(input:ChartConfig)=>{
    const next=refreshAutomaticTitle(input);
    if(customBatch&&batchSelection){const charts=batch.map((chart,index)=>index===activeIndex?next:chart);setBatchSelection({...batchSelection,charts});onConfigChange(charts[0]);}
    else onConfigChange(next);
  };
  const batchScope=`${dataset?.id}:${config.kind}`;
  const batchMode=customBatch||(!editing&&!config.metric&&batchChartKinds.has(config.kind)&&batchSelection?.scope===batchScope);
  const batchNames=batchMode&&!customBatch?batch.map(chart=>chart.y):[];
  const batchIssues=batch.flatMap(item=>chartInputIssues(item,dataset));
  const [computed, setComputed] = useState<{key:string;value:ChartResult}|null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [requestRevision,setRequestRevision]=useState(0);
  const [chart, setChart] = useState<ChartInstance | null>(null);
  const [tableVisible, setTableVisible] = useState(false);
  const [pinnedMetric,setPinnedMetric]=useState<MetricVersion|null>(null);
  const [metricError,setMetricError]=useState('');
  const matchingMetric=pinnedMetric&&config.metric?.id===pinnedMetric.id&&config.metric.version===pinnedMetric.version&&pinnedMetric.dataset_id===dataset?.id?pinnedMetric:null;
  const mappingDataset=dataset&&matchingMetric?.columns?{...dataset,columns:matchingMetric.columns,rows:matchingMetric.rows??dataset.rows}:dataset;
  const chartAvailabilityByKind=useMemo(()=>Object.fromEntries(chartPickerItems.map(item=>[item.id,chartAvailability(item.id as ChartKind,mappingDataset)])),[dataset,matchingMetric]);
  const columnRecommendation=useMemo(()=>mappingDataset&&!config.metric?recommendChartColumns(config,mappingDataset,{remapGeneric:true}):null,[config,dataset,matchingMetric]);
  const previewDataset=mappingDataset&&matchingMetric?.rows!=null?{...mappingDataset,id:matchingMetric.physical_version_id,rows:matchingMetric.rows}:dataset;
  const change = <K extends keyof ChartConfig>(key: K, value: ChartConfig[K]) => setConfig({ ...config, [key]: value });
  const computationKey=chartQueryKey(config);
  const computation=useMemo(()=>chartComputation(config),[computationKey]);
  const sourceVersion=config.metric?matchingMetric?.physical_version_id||'pending':dataVersion;
  const requestKey=chartResultKey(dataset?.id||'',sourceVersion,config);
  const inputIssues=config.metric&&!matchingMetric?[]:chartInputIssues(config,mappingDataset);
  const issueKey=inputIssues.join('\n');
  const result=computed?.key===requestKey&&!inputIssues.length?computed.value:null;
  const targetBoard=boards.find(board=>board.id===boardId);
  const canSave=!!dataset&&!!result&&!loading&&!error&&!!targetBoard&&targetBoard.role!=='viewer'&&(editing||canAddWidget(targetBoard.widgets));
  const save=()=>{if(canSave)onSave();};
  useEffect(() => {
    if (!dataset||batchMode) {setLoading(false);return;}
    if(config.metric&&!matchingMetric){setComputed(null);setLoading(!metricError);setError(metricError);return;}
    if(inputIssues.length){setComputed(null);setLoading(false);setError('');return;}
    const controller = new AbortController();
    setLoading(true); setError(''); setComputed(null);
    const timer = setTimeout(() => {
      api<ChartResult>(`/datasets/${dataset.id}/chart`, { ...post(computation), signal: controller.signal }).then(value => { if (!controller.signal.aborted) setComputed({key:requestKey,value}); }).catch(error => { if (!controller.signal.aborted) setError(error.message); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 250);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [requestKey, matchingMetric, metricError,issueKey,requestRevision,batchMode]);
  useEffect(()=>{if(batchMode){setChart(null);onChart(null);}},[batchMode]);
  const language=useLocale();
  const option = useMemo(() => result && result.kind === config.kind ? chartOption(config, result) : null, [config.kind, config.color, config.x, config.y, config.size, config.secondary_y, config.lower, config.upper, result, language]);
  const choices = (numeric = false, allowTime = false) => (mappingDataset?.columns || []).filter(col => !numeric || col.numeric || (allowTime && temporal(col.dtype))).map(col => ({ value: col.name, label: `${col.numeric ? '# ' : temporal(col.dtype) ? t("시간 ") : 'Aa '}${col.name}` }));
  const batchRoom=!!targetBoard&&targetBoard.role!=='viewer'&&targetBoard.widgets.length+batch.length<=MAX_BOARD_WIDGETS;
  const saveBatch=(items:ChartConfig[])=>{if(onSaveBatch&&targetBoard?.role!=='viewer'&&targetBoard&&items.length&&targetBoard.widgets.length+items.length<=MAX_BOARD_WIDGETS)onSaveBatch(items);};
  const saveActions=<div className="save-chart">{!batchMode&&!editing&&targetBoard&&!canAddWidget(targetBoard.widgets)&&<p role="status" className="small-note">{t("A dashboard supports up to 100 widgets.")}</p>}{!editing&&<SelectField label={t("보낼 대시보드")} value={boardId} onChange={setBoardId} options={boards.filter(b => b.role !== 'viewer').map(board => ({ value: board.id, label: board.name }))} />}<div className="context-action">{batchMode?<button type="button" className="button primary full" disabled={!onSaveBatch||!batchRoom||!batch.length||!!batchIssues.length} onClick={()=>saveBatch(batch)}><Plus size={16}/>{tx('Send {0} charts',[batch.length])}</button>:<button className="button primary full" onClick={save} disabled={!canSave}>{editing ? <Check size={16} /> : <Plus size={16} />}{editing ? t("저장") : t("대시보드로 보내기")}</button>}{!editing&&<HelpTip label={t('Dashboard placement')}>{t('보낸 차트는 대시보드의 미배치 위젯에서 위치와 크기를 정하세요.')}</HelpTip>}</div></div>;
  return <div className="builder-layout">
    {!editing&&<BuilderSectionNavigation sections={sections}/>}
    <ChartTypeGallery sectionRef={sections.gallery} id={sections.galleryId} availability={chartAvailabilityByKind} items={config.metric?chartPickerItems.filter(item=>metricChartKinds.has(item.id)):chartPickerItems} value={config.kind} onChange={id => {
          if(id===config.kind)return;
          const kind = id as ChartKind;
          setConfig({ ...chartDefaults(config,kind,mappingDataset), ...(config.metric?{y:config.y,aggregation:config.aggregation}:{}) });
        }} />
    <div className="builder-main">
      {batchMode&&dataset?<section ref={sections.preview} id={sections.previewId} tabIndex={0} className="batch-chart-section"><div className="batch-chart-toolbar"><h2>{tx('{0} charts',[batch.length])}</h2><div className="batch-chart-layout-controls"><span className="small-note">{t('Charts load as you scroll.')}</span><SelectField label={t('Charts per row')} value={chartsPerRow} options={[{value:'auto',label:t('Automatic')},...['1','2','3','4'].map(value=>({value,label:value}))]} onChange={changeChartsPerRow}/></div></div>{!batch.length?<Empty title={t('Select Y columns')}/>:<div className="batch-chart-grid" style={{'--batch-grid-columns':chartsPerRow==='auto'?'repeat(auto-fit,minmax(min(100%,360px),1fr))':`repeat(${chartsPerRow},minmax(0,1fr))`} as CSSProperties}>{batch.map((item,index)=><BatchChartPreview key={`${dataset.id}:${batchKeys[index]}`} dataset={dataset} version={sourceVersion} config={item} showTitle={customBatch} onSave={saveBatch} onEdit={()=>{setBatchSelection({scope:dataset.id,names:[],charts:batch,active_index:index});sections.settings.current?.scrollIntoView({block:'start',behavior:'smooth'});sections.settings.current?.focus({preventScroll:true});}} canSave={!!targetBoard&&targetBoard.role!=='viewer'&&canAddWidget(targetBoard.widgets)&&!!onSaveBatch}/>)}</div>}</section>:<section ref={sections.preview} id={sections.previewId} tabIndex={0} onContextMenu={event=>contextMenu(event,[{label:t("대시보드로 보내기"),disabled:!canSave,run:save},{label:t('PNG 이미지'),disabled:!chart||!result||loading,run:()=>exportImage(chart,config.title,'png')},{label:t('SVG 벡터 이미지'),disabled:!chart||!result||loading,run:()=>exportImage(chart,config.title,'svg')}])} className="panel chart-preview"><div className="preview-heading"><div><h2>{config.title || t("제목 없는 차트")}</h2></div><div className="preview-actions"><button className="icon-button" aria-label={t("차트 이미지 내보내기")} title={t("차트 이미지 내보내기")} aria-haspopup="menu" onClick={event=>contextMenu(event,[{label:t('PNG 이미지'),disabled:!chart||loading,run:()=>exportImage(chart,config.title,'png')},{label:t('SVG 벡터 이미지'),disabled:!chart||loading,run:()=>exportImage(chart,config.title,'svg')}])} disabled={!result||loading}><ArrowDownToLine size={17}/></button></div></div>
        {!dataset ? <Empty title={t("데이터를 불러와 시작하세요")}>{t("Upload a file or select a connected dataset.")}</Empty> : inputIssues.length ? <Empty title={t('Complete the required chart inputs.')}>{t('Check the input requirements under data mapping.')}</Empty> : loading ? <Loading text={t(config.metric&&!matchingMetric?'Loading metric definition…':'전체 데이터로 차트를 계산하고 있습니다…')} /> : error ? <div className="inline-error" role="alert"><SlidersHorizontal size={22} /><h3>{t("Unable to load the chart.")}</h3><p>{error}</p><button type="button" className="button" onClick={()=>{setMetricError('');setRequestRevision(value=>value+1);}}>{t("다시 시도")}</button></div> : option && <ChartView option={option} onReady={instance => { setChart(instance); onChart(instance); }} />}
        <div className="chart-caption">{result ? <details><summary>{tx("전체 {0}행 기준",[number(result.source_rows)])}</summary><p>{result.note}</p></details> : <span>{t("오른쪽 패널에서 축과 집계를 설정하세요.")}</span>}{result?.truncated && <span className="badge warning">{t("일부 결과 표시")}</span>}</div>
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
    <aside ref={sections.settings} id={sections.settingsId} tabIndex={-1} className="config-panel panel"><div className="config-title"><Settings2 size={17} /><h2>{t("차트 설정")}</h2><div className="source-pill"><span className="status-dot" /><span>{dataset?.name || t("데이터 선택 필요")}</span></div></div>


      {!customBatch&&<MetricPicker retryRevision={requestRevision} dataset={dataset} config={config} setConfig={setConfig} onPinnedDefinition={setPinnedMetric} onPinnedError={setMetricError}/>}
      {config.metric&&<div className="metric-mapping-note"><span className="badge neutral">{t('Snapshot metric')} · v{config.metric.version}</span><p>{t('Scheduled refreshes do not change this metric. Apply a new metric version to update its data.')}</p><p>{t('The metric fixes the measure, aggregation and base filters. Detach it to edit them.')}</p></div>}
      <div className="config-section"><span className="config-label"><SlidersHorizontal size={13} /> {t("데이터 매핑")}</span>
        {customBatch&&<SelectField searchable label={t('Chart to edit')} value={String(activeIndex)} options={batch.map((chart,index)=>({value:String(index),label:`${index+1}. ${chart.title||chart.kind}`}))} onChange={value=>setBatchSelection({...batchSelection!,active_index:Number(value)})}/>}
        {customBatch&&<button type="button" className="text-button" onClick={()=>{setBatchSelection(null);onConfigChange(config);}}>{t('Open selected chart only')}</button>}
        {!customBatch&&!editing&&!config.metric&&batchChartKinds.has(config.kind)&&<div className="batch-mode-control" role="group" aria-label={t('Chart creation mode')}><button type="button" className={!batchMode?'active':''} aria-pressed={!batchMode} onClick={()=>setBatchSelection(null)}>{t('Single chart')}</button><button type="button" className={batchMode?'active':''} aria-pressed={batchMode} onClick={()=>{if(!batchMode)setBatchSelection({scope:batchScope,names:[...new Set([config.y,...(config.measures||[])])].filter(Boolean)});}}>{t('Multiple charts')}</button></div>}
        {columnRecommendation&&<details className="chart-column-recommendations"><summary>{t('Recommended columns')}</summary><p className="small-note">{t('Suggestions use cached column types, coverage and variation. Confirm domain roles and joint values before use.')}</p>{Object.entries(columnRecommendation.suggested).filter(([key])=>['x','y','group','dimensions','measures','secondary_y','lower','upper','target','size','aggregation'].includes(key)).length>0&&<dl>{Object.entries(columnRecommendation.suggested).filter(([key])=>['x','y','group','dimensions','measures','secondary_y','lower','upper','target','size','aggregation'].includes(key)).map(([key,value])=><div key={key}><dt>{key==='x'||key==='y'?key.toUpperCase():t(chartRoleLabels[key]||key)}</dt><dd>{Array.isArray(value)?value.join(', ')||'—':String(value||'—')}</dd></div>)}</dl>}{!!columnRecommendation.missingRoles.length&&<p role="status">{t('Review required roles')}: {columnRecommendation.missingRoles.map(role=>t(role)).join(', ')}</p>}<button type="button" className="text-button" disabled={columnRecommendation.confidence==='unavailable'} onClick={()=>setConfig(columnRecommendation.config)}>{t('Auto configure')}</button></details>}
        <ChartInputs ySelection={batchMode&&!customBatch?{value:batchNames,onChange:names=>{setBatchSelection({scope:batchScope,names});if(names[0]&&names[0]!==config.y)setConfig(changeChartInput(config,mappingDataset,'y',names[0]));}}:undefined} issues={batchMode?[]:inputIssues} dataset={mappingDataset} config={config} setConfig={setConfig} />
        {batchMode&&!!batchIssues.length&&<ul className="chart-input-issues" role="alert">{[...new Set(batchIssues)].map(message=><li key={message}>{t(message)}</li>)}</ul>}
      </div>
      <div className="config-section"><span className="config-label">{t("기본 설정")}</span><label className="field"><span>{t("차트 제목")}</span><input value={config.title} maxLength={120} onChange={event => setConfig({...config,title:event.target.value,auto_title:false})} /></label></div>
      <details className="advanced-settings"><summary>{tx("고급 설정 · 필터와 스타일{0}",[config.filter_column ? t(" (필터 적용 중)") : ''])}</summary><div className="config-section"><span className="config-label"><Filter size={13} /> {t("데이터 필터")}</span><SelectField label={t("필터 열")} disabled={!!config.metric} value={config.filter_column} onChange={value => change('filter_column', value)} options={choices()} empty={t("필터 없음")} />{config.filter_column && <><SelectField label={t("조건")} disabled={!!config.metric} value={config.filter_op} onChange={value => change('filter_op', value as ChartConfig['filter_op'])} options={[{ value: 'contains', label: t("문자열 포함") }, { value: 'eq', label: t("같음") }, { value: 'gt', label: t("숫자 초과 (>)") }, { value: 'lt', label: t("숫자 미만 (<)") }]} /><label className="field"><span>{t("기준값")}</span><input disabled={!!config.metric} value={config.filter_value} placeholder={t("비어 있으면 전체 데이터")} onChange={e => change('filter_value', e.target.value)} /></label></>}</div>
      <div className="config-section"><span className="config-label">{t("차트 컬러")}</span><div className="color-swatches">{['#6c5ce7', '#38b9a0', '#68a6f1', '#f2ad58', '#e67b9e', '#334155'].map(color => <button key={color} style={{ background: color }} aria-label={tr`차트 색상 ${color}`} aria-pressed={config.color === color} onClick={() => change('color', color)}>{config.color === color && <Check size={14} />}</button>)}<input type="color" aria-label={t("사용자 지정 색상")} value={config.color} onChange={e => change('color', e.target.value)} /></div></div>
      </details>{batchMode&&targetBoard&&targetBoard.role!=='viewer'&&targetBoard.widgets.length+batch.length>MAX_BOARD_WIDGETS&&<p role="status" className="small-note">{t('A dashboard supports up to 100 widgets.')}</p>}{actionsTarget?createPortal(saveActions,actionsTarget):saveActions}
    </aside>
  </div>;
}
