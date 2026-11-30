import {useChartActivation} from './useChartActivation';
import {hasEnterableTooltip,listenForTooltipDismissal,pointerTooltipOption} from './tooltipPointerPolicy';
import {brushAreasNeedUpdate,brushCursorNeedsUpdate} from './brushState';
import {selectionHighlights} from './selectionHighlights';
import {frameTask} from '../../lib/async/frameTask';
import {brushAreaWithAxisEndpoints,type BrushArea,type BrushMode,type BrushAxisEndpoints} from './chartInteraction';
import {useWorldMap} from './useWorldMap';
import { recordMeasurement } from '../../measurements';
import { useLocale, t } from '../../i18n';
import { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts/core';
import { BarChart, LineChart, CandlestickChart, ScatterChart, PieChart, BoxplotChart, HeatmapChart, RadarChart, FunnelChart, TreemapChart, CustomChart, SankeyChart, SunburstChart, ParallelChart } from 'echarts/charts';
import { GraphicComponent, GridComponent, TooltipComponent, MarkLineComponent, LegendComponent, VisualMapComponent, RadarComponent, AriaComponent, BrushComponent, DataZoomComponent, CalendarComponent, ParallelComponent, GeoComponent } from 'echarts/components';
import { LabelLayout } from 'echarts/features';
import { CanvasRenderer, SVGRenderer } from 'echarts/renderers';
import type { EChartsOption } from 'echarts';
import type { ChartSelection } from '../../types';
import { GpuScatter, hasScatterRenderer, originalChartOption, type ChartRenderer, type ChartRendererMode } from './GpuScatter';
import { download } from '../../api';
import { chartExportOptions, readChartTheme, themedChartOption } from './chartTheme';
import { chartImageExportOption } from './chartImageExport';

echarts.use([LabelLayout, BarChart, LineChart, CandlestickChart, ScatterChart, PieChart, BoxplotChart, HeatmapChart, RadarChart, FunnelChart, TreemapChart, CustomChart, SankeyChart, SunburstChart, ParallelChart, CalendarComponent, ParallelComponent, GeoComponent, GraphicComponent, GridComponent, TooltipComponent, MarkLineComponent, LegendComponent, VisualMapComponent, RadarComponent, AriaComponent, BrushComponent, DataZoomComponent, CanvasRenderer, SVGRenderer]);
export type ChartInstance = ReturnType<typeof echarts.init>;
export function ChartView({ defer=false, compact = false, option, onReady, className = '', accessibleLabel, onSelect, onRangeSelect, selection, rangeSelection = false, onBrushSelect, brushType='rect', axisSelections,onParallelRange }: {
  defer?:boolean;compact?: boolean; option: EChartsOption; onReady?: (chart: ChartInstance | null) => void; className?: string;
  accessibleLabel?:string;
  onParallelRange?:(index:number,range:number[]|null)=>void;
  axisSelections?:ChartSelection[];
  onBrushSelect?: (area:BrushArea|null)=>void; brushType?:BrushMode;
  onSelect?: (selection: ChartSelection) => void;
  onRangeSelect?: (bounds: [[number, number], [number, number]] | null) => void;
  selection?: ChartSelection | null; rangeSelection?: boolean;
}) {
  const language=useLocale();
  const [rendererMode, setRendererMode] = useState<ChartRendererMode>(() => { try { const saved = localStorage.getItem('prism.chartRenderer.v1'); return saved === 'webgl' || saved === 'canvas' || saved === 'fast-canvas' ? saved : 'auto'; } catch { return 'auto'; } });
  const [activeRenderer, setActiveRenderer] = useState<ChartRenderer>('canvas');
  const modeRef = useRef(rendererMode); modeRef.current = rendererMode;
  const scatter = hasScatterRenderer(option);
  const container = useRef<HTMLDivElement>(null);
  const visible=useChartActivation(container,defer);
  const geo = Array.isArray(option.geo) ? option.geo : [option.geo];
  const map = useWorldMap(visible && geo.some(component => component?.map === 'prism-world'));
  const awake = visible && map.ready;
  const instance = useRef<ChartInstance | null>(null);
  const gpu = useRef<GpuScatter | null>(null);
  const submitted = useRef<{ chart: ChartInstance; option: EChartsOption; language: string } | null>(null);
  const interacting = useRef(false);
  const interactionActive = Boolean(selection || rangeSelection);
  interacting.current = interactionActive;
  const highlighted = useRef<{selection:ChartSelection;series:EChartsOption['series'];batch:ReturnType<typeof selectionHighlights>} | null>(null);
  const pendingSelection = useRef<(()=>void)|null>(null);
  const appliedTheme = useRef('');
  const callbacks = useRef({ onReady, onSelect, onRangeSelect, onBrushSelect,axisSelections,onParallelRange });
  callbacks.current = { onReady, onSelect, onRangeSelect, onBrushSelect,axisSelections,onParallelRange };
  const dismissTooltip=useRef(true);dismissTooltip.current=!hasEnterableTooltip(option);
  useEffect(() => {
    if (!container.current||!awake) return;
    const node=container.current;node.dataset.chartReady='false';
    const chart = echarts.init(node, undefined, { renderer: 'canvas' });
    instance.current = chart;
    const stopTooltipDismissal=listenForTooltipDismissal(node,chart,()=>dismissTooltip.current);
    const scatterRenderer = new GpuScatter(chart, node, setActiveRenderer);
    gpu.current = scatterRenderer;
    chart.getZr().on('click', scatterRenderer.prepareClick);
    const finished=()=>{
      node.dataset.chartReady='true';
      const apply=pendingSelection.current;
      if(apply)queueMicrotask(()=>{
        if(pendingSelection.current!==apply || chart.isDisposed() || progressivePaintPending(chart))return;
        pendingSelection.current=null;
        apply();
      });
    };chart.on('finished',finished);
    callbacks.current.onReady?.(chart);
    chart.on('click', event => {
      const radarEvent=event as unknown as {componentType?:string;name?:string;radarIndex?:number};
      if(radarEvent.componentType==='radar'){const radar=(chart.getOption().radar as {indicator?:{name:string}[]}[])?.[radarEvent.radarIndex||0];const index=radar?.indicator?.findIndex(item=>item.name===radarEvent.name)??-1;const choice=callbacks.current.axisSelections?.[index];if(choice?.conditions.length)callbacks.current.onSelect?.(choice);return;}
      const candidate = (event as { data?: { linkedSelection?: ChartSelection } }).data?.linkedSelection;
      if (candidate?.conditions.length) callbacks.current.onSelect?.(candidate);
    });
    chart.on('axisareaselected', event=>{const value=event as {parallelAxisId?:string;intervals?:number[][]};const index=Number(value.parallelAxisId?.replace('prism-dimension-',''));if(Number.isInteger(index)&&value.intervals&&value.intervals.length<=1)callbacks.current.onParallelRange?.(index,value.intervals[0]||null);});
    chart.on('brushEnd', event => {
      const rawArea = (event as { areas?: BrushArea[] }).areas?.[0];
      const endpoints=(dimension:'x'|'y'):BrushAxisEndpoints|undefined=>{
        const index=dimension==='x'?rawArea?.xAxisIndex??0:rawArea?.yAxisIndex??0;
        if(!Number.isInteger(index)||index<0)return undefined;
        const runtime=chart as unknown as {getModel:()=>{getComponent:(type:string,index:number)=>{axis?:{scale:{type:string;getExtent:()=>number[]}}}|undefined}};
        const axis=runtime.getModel().getComponent(`${dimension}Axis`,index)?.axis;
        if(!axis||!['interval','time'].includes(axis.scale.type))return undefined;
        const values=axis.scale.getExtent(),pixels=values.map(value=>chart.convertToPixel({[`${dimension}AxisIndex`]:index},value));
        return pixels.every(value=>typeof value==='number'&&Number.isFinite(value))?{values,pixels:pixels as number[]}:undefined;
      };
      const area=rawArea?brushAreaWithAxisEndpoints(rawArea,[endpoints('x'),endpoints('y')]):undefined;
      if(callbacks.current.onBrushSelect){callbacks.current.onBrushSelect(area||null);return;}
      if (!area) { callbacks.current.onRangeSelect?.(null); return; }
      const bounds = area.coordRange;
      if (bounds?.length === 2 && bounds.every(axis => Array.isArray(axis) && axis.length === 2 && axis.every(Number.isFinite))) {
        callbacks.current.onRangeSelect?.(bounds.map(axis => [...axis as number[]].sort((a, b) => a - b)) as [[number, number], [number, number]]);
      }
    });
    const resizeTask=frameTask(()=>{
      const node=container.current;if(!node||chart.isDisposed())return;
      const width=node.clientWidth,height=node.clientHeight;
      if(width<=0||height<=0)return;
      if(Math.abs(chart.getWidth()-width)<.5&&Math.abs(chart.getHeight()-height)<.5)return;
      node.dataset.chartReady='false';gpu.current?.invalidate();chart.resize({width,height,animation:{duration:0}});
    });
    const observer = new ResizeObserver(() => resizeTask.request());
    observer.observe(container.current);
    const themeTask=frameTask(()=>{
      if(chart.isDisposed())return;
      const theme=readChartTheme(),key=JSON.stringify(theme);
      if(appliedTheme.current===key)return;
      appliedTheme.current=key;
      const themed=pointerTooltipOption(themedChartOption(originalChartOption(chart),theme));
      node.dataset.chartReady='false';chart.setOption(gpu.current?.apply(themed,interacting.current,modeRef.current)||themed);
    });
    const updateTheme=()=>themeTask.request();
    const themeObserver = new MutationObserver(updateTheme);
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    window.addEventListener('prism-theme-change', updateTheme);
    return () => { pendingSelection.current=null; stopTooltipDismissal();resizeTask.cancel(); themeTask.cancel(); themeObserver.disconnect(); window.removeEventListener('prism-theme-change', updateTheme); observer.disconnect(); callbacks.current.onReady?.(null);chart.off('finished',finished); chart.getZr().off('click', scatterRenderer.prepareClick); scatterRenderer.dispose(); gpu.current = null; /* Flush an empty frame to supersede progressive paints before disposal. */ chart.clear(); chart.getZr().flush(); chart.dispose(); instance.current = null; };
  }, [awake]);
  useEffect(() => {
    const chart = instance.current;
    if (!chart) return;
    const previous = submitted.current;
    const sameOption = previous?.chart === chart && previous.option === option;
    const started=performance.now();
    let rendered: EChartsOption;
    if (sameOption && previous.language === language) {
      const changed = gpu.current?.updateRenderer(interactionActive, rendererMode);
      if (!changed) return;
      rendered = changed;
    } else {
      const source = sameOption ? originalChartOption(chart) : option;
      const theme = readChartTheme();
      appliedTheme.current = JSON.stringify(theme);
      const themed = pointerTooltipOption(themedChartOption(source, theme));
      rendered = gpu.current?.apply(themed, interactionActive, rendererMode) || themed;
      submitted.current = { chart, option, language };
    }
    if(container.current)container.current.dataset.chartReady='false';
    chart.setOption(rendered, { notMerge: true });
    highlighted.current=null;
    recordMeasurement('chart_option_submission',performance.now()-started);
    const painted=requestAnimationFrame(()=>recordMeasurement('chart_next_frame',performance.now()-started));
    // Next-frame latency includes scheduling; it is not GPU completion time.
    return () => cancelAnimationFrame(painted);
  }, [awake, language, option, interactionActive, rendererMode]);
  useEffect(() => {
    const chart = instance.current;
    if (!chart) return;
    if ((onRangeSelect || onBrushSelect) && brushCursorNeedsUpdate(chart,rangeSelection ? brushType : false)) {
      chart.dispatchAction({ type: 'takeGlobalCursor', key: 'brush', brushOption: { brushType: rangeSelection ? brushType : false, brushMode: 'single' } });
    }
  },[awake,language,option,interactionActive,rangeSelection,!!onRangeSelect,!!onBrushSelect,brushType,rendererMode]);
  useEffect(()=>{
    const chart=instance.current;if(!chart)return;
    if(onParallelRange){const axes=(Array.isArray(option.parallelAxis)?option.parallelAxis:[option.parallelAxis]).filter(Boolean) as {id:string;name:string}[];axes.forEach(axis=>{const condition=selection?.conditions.find(c=>c.column===axis.name&&c.operator==='range');chart.dispatchAction({type:'axisAreaSelect',parallelAxisId:axis.id,intervals:condition?[[condition.lower,condition.upper]]:[]},{silent:true});});}
    const applyHighlight=()=>{
      const previous=highlighted.current;
      if(previous && previous.selection===selection && previous.series===option.series){
        // A cursor change may recreate symbols while the selected rows stay the same.
        if(previous.batch.length)chart.dispatchAction({type:'highlight',batch:previous.batch});
        return;
      }
      if(previous?.batch.length)chart.dispatchAction({type:'downplay',batch:previous.batch});
      highlighted.current=null;
      if(selection){
        const series=(Array.isArray(option.series)?option.series:[option.series]) as {data?:{linkedSelection?:ChartSelection}[]}[];
        const batch=selectionHighlights(series,selection);
        if(batch.length)chart.dispatchAction({type:'highlight',batch});
        highlighted.current={selection,series:option.series,batch};
      }
    };
    const afterPaint=(apply:()=>void)=>{
      if(selection && gpu.current?.usesProgressiveInteraction && progressivePaintPending(chart)){
        pendingSelection.current=apply;
      }else apply();
    };
    afterPaint(()=>{
      // Native brush membership and emphasis both need the last progressive chunk.
      // Updating brush geometry can schedule another paint before emphasis is applied.
      if((onRangeSelect||onBrushSelect)&&brushAreasNeedUpdate(chart,selection?.bounds))chart.dispatchAction({ type: 'brush', areas: selection?.bounds ? [{ brushType: 'rect', xAxisIndex: 0, yAxisIndex: 0, coordRange: selection.bounds }] : [] });
      afterPaint(applyHighlight);
    });
    return ()=>{pendingSelection.current=null;};
  }, [awake, language, option, selection, rangeSelection, !!onRangeSelect, !!onBrushSelect, !!onParallelRange, brushType, rendererMode]);
  const rendererStatus = activeRenderer === 'webgl' ? t('WebGL 활성') : activeRenderer === 'fast-canvas' ? t('빠른 Canvas 활성') : t('Canvas 활성');
  return <>{map.failed && <div role="alert">{t("Unable to load the chart.")} <button type="button" onClick={map.retry}>{t("다시 시도")}</button></div>}{scatter && !compact && <label style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 6, fontSize: 11, color: 'var(--text-muted)' }}>
    {t('차트 렌더러')}
    <select aria-label={t('차트 렌더러')} value={rendererMode} onChange={event => {
      const mode = event.target.value as ChartRendererMode;
      setRendererMode(mode);
      try { localStorage.setItem('prism.chartRenderer.v1', mode); } catch { /* Storage may be disabled. */ }
    }} style={{ color: 'var(--text)', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 4 }}>
      <option value="auto">{t('자동')}</option>
      <option value="webgl">WebGL</option>
      <option value="canvas">Canvas</option>
      <option value="fast-canvas">{t('빠른 Canvas')}</option>
    </select>
    <span role="status" title={rendererMode === 'fast-canvas' ? t('Fast Canvas applies to scatter series with at least 10,000 uniform circle markers. Canvas handles other series, active selections, and brushing.') : undefined}>{rendererStatus}</span>
  </label>}<div className={`chart-canvas ${onSelect ? 'interactive-chart' : ''} ${className}`} ref={container} aria-busy={!awake && !map.failed} data-chart-deferred={awake?undefined:"true"} style={{ position: 'relative' }} title={accessibleLabel ?? (compact ? undefined : t("자동 모드는 산점도·버블 차트의 점이 1,000개 이상이고 소프트웨어 렌더러로 감지되지 않는 WebGL을 사용할 수 있을 때 활성화됩니다. 선택·브러시 조작 중이거나 WebGL을 사용할 수 없으면 Canvas로 표시합니다."))} role="img" aria-label={accessibleLabel ?? (onSelect ? t("항목을 클릭하면 다른 차트가 필터링되는 시각화") : t("데이터 시각화 차트"))} /></>;
}


function progressivePaintPending(chart:ChartInstance) {
  return (chart as unknown as {_scheduler?:{unfinished?:boolean}})._scheduler?.unfinished===true;
}

export function exportImage(chart: ChartInstance | null, name: string, type: 'png' | 'svg') {
  if (!chart||chart.isDisposed()) return;
  const theme = readChartTheme();
  const option = themedChartOption(originalChartOption(chart), theme);
  const renderer = echarts.init(type === 'svg' ? null : document.createElement('div'), undefined, { renderer: type === 'svg' ? 'svg' : 'canvas', ssr: type === 'svg', width: chart.getWidth(), height: chart.getHeight() });
  try {
    renderer.setOption(chartImageExportOption(option));
    if (type === 'png') {
      const link = document.createElement('a');
      link.href = renderer.getDataURL(chartExportOptions(theme));
      link.download = `${name}.png`; link.click();
    } else download(renderer.renderToSVGString(), `${name}.svg`, 'image/svg+xml');
  } finally { renderer.dispose(); }
}
