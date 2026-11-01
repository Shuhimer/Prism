import { useEffect, useRef } from 'react';
import * as echarts from 'echarts/core';
import { BarChart, LineChart, ScatterChart, PieChart, BoxplotChart, HeatmapChart, RadarChart, FunnelChart, TreemapChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent, VisualMapComponent, RadarComponent, AriaComponent } from 'echarts/components';
import { CanvasRenderer, SVGRenderer } from 'echarts/renderers';
import type { EChartsOption } from 'echarts';
import type { ChartConfig, ChartResult } from './types';
import { download } from './api';

echarts.use([BarChart, LineChart, ScatterChart, PieChart, BoxplotChart, HeatmapChart, RadarChart, FunnelChart, TreemapChart, GridComponent, TooltipComponent, LegendComponent, VisualMapComponent, RadarComponent, AriaComponent, CanvasRenderer, SVGRenderer]);
export type ChartInstance = ReturnType<typeof echarts.init>;
const palette = ['#6c5ce7', '#38b9a0', '#f2ad58', '#68a6f1', '#e67b9e', '#8b9aaf', '#9b79d2'];
type Datum = { label: string; value: number | null; x: number; y: number; size: number; group: string; values: number[]; outliers: number[] };

export function chartOption(config: Pick<ChartConfig, 'kind' | 'color' | 'x' | 'y'>, payload: ChartResult): EChartsOption {
  const data = payload.data as Datum[];
  const color = config.color || palette[0];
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
    option.series = [{ type: config.kind === 'line' || config.kind === 'area' ? 'line' : 'bar', name: config.y, data: data.map(row => row.value), smooth: .25, symbolSize: 6, barMaxWidth: 56, itemStyle: { borderRadius: config.kind === 'histogram' ? 0 : [5, 5, 0, 0] }, ...(config.kind === 'area' ? { areaStyle: { opacity: .13 } } : {}) }];
  } else if (config.kind === 'stacked') {
    const labels = [...new Set(data.map(row => row.label))];
    const groups = [...new Set(data.map(row => row.group))];
    option.xAxis = { ...option.xAxis as object, data: labels };
    option.legend = { bottom: 0, type: 'scroll' };
    option.series = groups.map(group => ({ type: 'bar', name: group, stack: 'total', barMaxWidth: 60, data: labels.map(label => data.find(row => row.label === label && row.group === group)?.value ?? 0) }));
  } else if (config.kind === 'scatter' || config.kind === 'bubble') {
    option.grid = { top: 35, right: 30, bottom: 80, left: 75 };
    option.xAxis = { type: 'value', name: config.x, nameLocation: 'middle', nameGap: 30, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.yAxis = { type: 'value', name: config.y, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.tooltip = { trigger: 'item', confine: true };
    option.legend = { bottom: 0, type: 'scroll' };
    const maximum = Math.max(...data.map(row => Math.abs(row.size || 1)), 1);
    option.series = [...new Set(data.map(row => row.group))].map(group => ({ type: 'scatter', name: group, data: data.filter(row => row.group === group).map(row => [row.x, row.y, row.size]), symbolSize: config.kind === 'bubble' ? (value: number[]) => 8 + Math.sqrt(Math.abs(value[2] || 0) / maximum) * 34 : 8, itemStyle: { opacity: .72 } }));
  } else if (['pie', 'donut', 'funnel', 'treemap', 'radar'].includes(config.kind)) {
    delete option.xAxis; delete option.yAxis; delete option.grid;
    option.tooltip = { trigger: 'item', confine: true };
    const items = data.map(row => ({ name: row.label, value: row.value ?? 0 }));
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
    option.series = [{ type: 'boxplot', data: data.map(row => row.values), itemStyle: { color: `${color}24`, borderColor: color } }, { type: 'scatter', name: '이상치', data: data.flatMap((row, i) => row.outliers.map(value => [i, value])), symbolSize: 5 }];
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
    option.series = [{ type: 'bar', stack: 'total', silent: true, itemStyle: { color: 'transparent' }, data: base }, { type: 'bar', name: config.y, stack: 'total', data: values.map((value, i) => ({ value, itemStyle: { color: (data[i].value ?? 0) < 0 ? '#e67b9e' : color } })), barMaxWidth: 55 }];
  }
  return option;
}

export function ChartView({ option, onReady, className = '' }: { option: EChartsOption; onReady?: (chart: ChartInstance | null) => void; className?: string }) {
  const container = useRef<HTMLDivElement>(null);
  const instance = useRef<ChartInstance | null>(null);
  const ready = useRef(onReady);
  ready.current = onReady;
  useEffect(() => {
    if (!container.current) return;
    const chart = echarts.init(container.current, undefined, { renderer: 'canvas' });
    instance.current = chart;
    ready.current?.(chart);
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(container.current);
    return () => { observer.disconnect(); ready.current?.(null); chart.dispose(); instance.current = null; };
  }, []);
  useEffect(() => { instance.current?.setOption(option, { notMerge: true }); }, [option]);
  return <div className={`chart-canvas ${className}`} ref={container} role="img" aria-label="데이터 시각화 차트" />;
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
