import { useEffect, useRef } from 'react';
import * as echarts from 'echarts/core';
import { BarChart, LineChart, ScatterChart, PieChart, BoxplotChart, HeatmapChart, RadarChart, FunnelChart, TreemapChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent, VisualMapComponent, RadarComponent, AriaComponent, BrushComponent } from 'echarts/components';
import { CanvasRenderer, SVGRenderer } from 'echarts/renderers';
import type { EChartsOption } from 'echarts';
import type { ChartConfig, ChartResult, ChartSelection } from './types';
import { download } from './api';

echarts.use([BarChart, LineChart, ScatterChart, PieChart, BoxplotChart, HeatmapChart, RadarChart, FunnelChart, TreemapChart, GridComponent, TooltipComponent, LegendComponent, VisualMapComponent, RadarComponent, AriaComponent, BrushComponent, CanvasRenderer, SVGRenderer]);
export type ChartInstance = ReturnType<typeof echarts.init>;
const palette = ['#6c5ce7', '#38b9a0', '#f2ad58', '#68a6f1', '#e67b9e', '#8b9aaf', '#9b79d2'];
type Datum = { label: string; value: number | null; x: number; y: number; size: number; group: string; values: number[]; outliers: number[] };

export function chartOption(config: Pick<ChartConfig, 'kind' | 'color' | 'x' | 'y'>, payload: ChartResult, interactive = false): EChartsOption {
  const data = payload.data as Datum[];
  const color = config.color || palette[0];
  const item = <T,>(value: T, index: number) => ({ value, linkedSelection: payload.selections?.[index] });
  const option: EChartsOption = {
    animation: false, color: [color, ...palette.filter(c => c !== color)],
    textStyle: { fontFamily: 'Inter, Pretendard, system-ui, sans-serif', color: '#7d8598', fontSize: 11 },
    tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: '#e9eaf1', textStyle: { color: '#32354d' }, confine: true },
    grid: { top: 30, right: 30, bottom: 55, left: 75, containLabel: false },
    xAxis: { type: 'category', data: data.map(row => row.label), axisLine: { lineStyle: { color: '#e7eaf1' } }, axisTick: { show: false }, axisLabel: { hideOverlap: true, width: 90, overflow: 'truncate' } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eff0f6', type: 'dashed' } }, axisLabel: { formatter: (value: number) => Math.abs(value) >= 1000 ? `${(value / 1000).toFixed(0)}k` : String(value) } },
    aria: { enabled: true },
  };
  if (['bar', 'line', 'area', 'horizontal', 'histogram'].includes(config.kind)) {
    const horizontal = config.kind === 'horizontal';
    if (horizontal) { option.yAxis = { type: 'category', data: data.map(row => row.label), axisTick: { show: false }, axisLine: { lineStyle: { color: '#e7eaf1' } }, axisLabel: { width: 100, overflow: 'truncate' } }; option.xAxis = { type: 'value', splitLine: { lineStyle: { color: '#eff0f6' } } }; option.grid = { left: 120, right: 35, top: 20, bottom: 40 }; }
    option.series = [{ type: config.kind === 'line' || config.kind === 'area' ? 'line' : 'bar', name: config.y, data: data.map((row, index) => item(row.value, index)), smooth: .25, symbolSize: 6, barMaxWidth: 56, itemStyle: { borderRadius: config.kind === 'histogram' ? 0 : [5, 5, 0, 0] }, ...(config.kind === 'area' ? { areaStyle: { opacity: .13 } } : {}) }];
  } else if (config.kind === 'stacked') {
    const labels = [...new Set(data.map(row => row.label))];
    const groups = [...new Set(data.map(row => row.group))];
    option.xAxis = { ...option.xAxis as object, data: labels };
    option.legend = { bottom: 0, type: 'scroll' };
    option.series = groups.map(group => ({ type: 'bar', name: group, stack: 'total', barMaxWidth: 60, data: labels.map(label => { const index = data.findIndex(row => row.label === label && row.group === group); return item(data[index]?.value ?? 0, index); }) }));
  } else if (config.kind === 'scatter' || config.kind === 'bubble') {
    option.grid = { top: 35, right: 30, bottom: 80, left: 75 };
    option.xAxis = { type: 'value', name: config.x, nameLocation: 'middle', nameGap: 30, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.yAxis = { type: 'value', name: config.y, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.tooltip = { trigger: 'item', confine: true };
    option.legend = { bottom: 0, type: 'scroll' };
    if (interactive) option.brush = { xAxisIndex: 0, yAxisIndex: 0, brushMode: 'single', transformable: true, removeOnClick: false, brushStyle: { borderColor: color, color: `${color}18` }, outOfBrush: { colorAlpha: .2 } };
    const maximum = Math.max(...data.map(row => Math.abs(row.size || 1)), 1);
    option.series = [...new Set(data.map(row => row.group))].map(group => ({ type: 'scatter', name: group, data: data.flatMap((row, index) => row.group === group ? [item([row.x, row.y, row.size], index)] : []), symbolSize: config.kind === 'bubble' ? (value: number[]) => 8 + Math.sqrt(Math.abs(value[2] || 0) / maximum) * 34 : 8, itemStyle: { opacity: .72 } }));
  } else if (['pie', 'donut', 'funnel', 'treemap', 'radar'].includes(config.kind)) {
    delete option.xAxis; delete option.yAxis; delete option.grid;
    option.tooltip = { trigger: 'item', confine: true };
    const items = data.map((row, index) => ({ name: row.label, value: row.value ?? 0, linkedSelection: payload.selections?.[index] }));
    if (config.kind === 'pie' || config.kind === 'donut') {
      option.legend = { bottom: 0, type: 'scroll', icon: 'circle' };
      option.series = [{ type: 'pie', radius: config.kind === 'donut' ? ['48%', '72%'] : '70%', center: ['50%', '45%'], itemStyle: { borderColor: '#fff', borderWidth: 4, borderRadius: 5 }, label: { show: data.length <= 20, formatter: '{b}\n{d}%', color: '#737b91' }, data: items }];
    } else if (config.kind === 'funnel') {
      option.series = [{ type: 'funnel', left: '15%', width: '70%', top: 20, bottom: 20, label: { position: 'inside', formatter: '{b}: {c}' }, data: items }];
    } else if (config.kind === 'treemap') {
      option.series = [{ type: 'treemap', roam: false, nodeClick: false, breadcrumb: { show: false }, label: { formatter: '{b}\n{c}' }, data: items }];
    } else {
      const top = items.slice(0, 20);
      option.radar = { indicator: top.map(item => ({ name: item.name, max: Math.max(...top.map(item => item.value), 1) * 1.2 })), radius: '64%', splitArea: { areaStyle: { color: ['#faf9ff', '#fff'] } } };
      option.series = [{ type: 'radar', data: [{ value: top.map(item => item.value), name: config.y }], areaStyle: { opacity: .16 } }];
    }
  } else if (config.kind === 'box') {
    option.series = [{ type: 'boxplot', data: data.map((row, index) => item(row.values, index)), itemStyle: { color: `${color}24`, borderColor: color } }, { type: 'scatter', name: '이상치', data: data.flatMap((row, i) => row.outliers.map(value => ({ value: [i, value], linkedSelection: payload.selections?.[i] ? { label: `${payload.selections[i].label} · ${config.y}=${value}`, conditions: [...payload.selections[i].conditions, { column: config.y, operator: 'range', lower: value, upper: value }] } : undefined }))), symbolSize: 5 }];
  } else if (config.kind === 'heatmap') {
    const labels = payload.labels || [];
    option.xAxis = { type: 'category', data: labels, axisLabel: { rotate: 25, interval: 0 } };
    option.yAxis = { type: 'category', data: labels };
    option.grid = { top: 20, right: 25, bottom: 85, left: 100 };
    option.tooltip = { position: 'top', confine: true };
    option.visualMap = { min: -1, max: 1, calculable: true, orient: 'horizontal', bottom: 0, left: 'center', inRange: { color: ['#38b9a0', '#f4f4fa', color] } };
    option.series = [{ type: 'heatmap', data: payload.data as number[][], label: { show: labels.length <= 8, formatter: (params: unknown) => { const v = (params as { value: number[] }).value[2]; return v == null ? '—' : v.toFixed(2); } }, itemStyle: { borderColor: '#fff', borderWidth: 3 } }];
  } else if (config.kind === 'waterfall') {
    let total = 0;
    const base: number[] = [], values: number[] = [];
    for (const row of data) { const value = row.value ?? 0; base.push(value >= 0 ? total : total + value); values.push(Math.abs(value)); total += value; }
    option.series = [{ type: 'bar', stack: 'total', silent: true, itemStyle: { color: 'transparent' }, data: base }, { type: 'bar', name: config.y, stack: 'total', data: values.map((value, i) => ({ value, linkedSelection: payload.selections?.[i], itemStyle: { color: (data[i].value ?? 0) < 0 ? '#e67b9e' : color } })), barMaxWidth: 55 }];
  }
  return option;
}

export function ChartView({ option, onReady, className = '', onSelect, onRangeSelect, selection, rangeSelection = false }: {
  option: EChartsOption; onReady?: (chart: ChartInstance | null) => void; className?: string;
  onSelect?: (selection: ChartSelection) => void;
  onRangeSelect?: (bounds: [[number, number], [number, number]] | null) => void;
  selection?: ChartSelection | null; rangeSelection?: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const instance = useRef<ChartInstance | null>(null);
  const callbacks = useRef({ onReady, onSelect, onRangeSelect });
  callbacks.current = { onReady, onSelect, onRangeSelect };
  useEffect(() => {
    if (!container.current) return;
    const chart = echarts.init(container.current, undefined, { renderer: 'canvas' });
    instance.current = chart;
    callbacks.current.onReady?.(chart);
    chart.on('click', event => {
      const candidate = (event as { data?: { linkedSelection?: ChartSelection } }).data?.linkedSelection;
      if (candidate?.conditions.length) callbacks.current.onSelect?.(candidate);
    });
    chart.on('brushEnd', event => {
      const area = (event as { areas?: { coordRange?: number[][] }[] }).areas?.[0];
      if (!area) { callbacks.current.onRangeSelect?.(null); return; }
      const bounds = area.coordRange;
      if (bounds?.length === 2 && bounds.every(axis => axis.length === 2 && axis.every(Number.isFinite))) {
        callbacks.current.onRangeSelect?.(bounds.map(axis => [...axis].sort((a, b) => a - b)) as [[number, number], [number, number]]);
      }
    });
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(container.current);
    return () => { observer.disconnect(); callbacks.current.onReady?.(null); chart.dispose(); instance.current = null; };
  }, []);
  useEffect(() => {
    const chart = instance.current;
    if (!chart) return;
    chart.setOption(option, { notMerge: true });
    if (onRangeSelect) {
      chart.dispatchAction({ type: 'takeGlobalCursor', key: 'brush', brushOption: { brushType: rangeSelection ? 'rect' : false, brushMode: 'single' } });
      chart.dispatchAction({ type: 'brush', areas: selection?.bounds ? [{ brushType: 'rect', xAxisIndex: 0, yAxisIndex: 0, coordRange: selection.bounds }] : [] });
    }
    if (selection) {
      const series = chart.getOption().series as { data?: { linkedSelection?: ChartSelection }[] }[];
      series?.forEach((item, seriesIndex) => item.data?.forEach((datum, dataIndex) => {
        if (datum.linkedSelection && selectionMatches(datum.linkedSelection, selection)) chart.dispatchAction({ type: 'highlight', seriesIndex, dataIndex });
      }));
    }
  }, [option, selection, rangeSelection, !!onRangeSelect]);
  return <div className={`chart-canvas ${onSelect ? 'interactive-chart' : ''} ${className}`} ref={container} role="img" aria-label={onSelect ? '항목을 클릭하면 다른 차트가 필터링되는 시각화' : '데이터 시각화 차트'} />;
}

function selectionMatches(candidate: ChartSelection, selected: ChartSelection) {
  return selected.conditions.every(condition => {
    const item = candidate.conditions.find(item => item.column === condition.column && item.operator === condition.operator);
    if (!item) return false;
    if (condition.operator === 'in') return item.values?.every(value => condition.values?.includes(value));
    const lower = condition.lower ?? -Infinity;
    const upper = condition.upper ?? Infinity;
    return item.lower != null && item.upper != null && item.lower >= lower && item.upper <= upper && !(condition.upper_inclusive === false && item.upper_inclusive !== false && item.upper === upper);
  });
}

export function exportImage(chart: ChartInstance | null, name: string, type: 'png' | 'svg') {
  if (!chart) return;
  if (type === 'png') {
    const link = document.createElement('a');
    link.href = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#ffffff' });
    link.download = `${name}.png`; link.click();
  } else {
    const renderer = echarts.init(null, undefined, { renderer: 'svg', ssr: true, width: 1200, height: 650 });
    try { renderer.setOption(chart.getOption()); download(renderer.renderToSVGString(), `${name}.svg`, 'image/svg+xml'); }
    finally { renderer.dispose(); }
  }
}
