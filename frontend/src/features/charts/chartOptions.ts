import { extendedOptions } from './extendedOptions';
/** Pure option construction: no React, DOM, runtime renderer or locale state. */
import type { EChartsOption } from 'echarts';
import type { ChartConfig, ChartResult } from '../../types';

export type ChartLabels = { size: string; outliers: string };

const palette = ['#6c5ce7', '#38b9a0', '#f2ad58', '#68a6f1', '#e67b9e', '#8b9aaf', '#9b79d2'];
type Datum = { label: string; value: number | null; x: number; y: number; size: number; group: string; values: number[]; outliers: number[] };

export function chartOption(config: Pick<ChartConfig, 'kind' | 'color' | 'x' | 'y'> & Partial<Pick<ChartConfig, 'size'>>, payload: ChartResult, interactive = false, compact = false, labels: ChartLabels = { size: 'Size', outliers: 'Outliers' }): EChartsOption {
  if(payload.extended)return extendedOptions(config,payload,interactive,compact);
  config = { ...config, x: payload.x_label || config.x, y: payload.y_label || config.y };
  const data = payload.data as Datum[];
  const axisType = payload.x_axis_type || (['scatter', 'bubble'].includes(config.kind) ? 'value' : 'category');
  const continuous = axisType !== 'category';
  const color = config.color || palette[0];
  const item = <T,>(value: T, index: number) => ({ value, linkedSelection: payload.selections?.[index] });
  const option: EChartsOption = {
    animation: false, useUTC: true, color: [color, ...palette.filter(c => c !== color)],
    textStyle: { fontFamily: 'Inter, Pretendard, system-ui, sans-serif', color: '#7d8598', fontSize: 11 },
    tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: '#e9eaf1', textStyle: { color: '#32354d' }, confine: true },
    grid: { top: 30, right: 30, bottom: 55, left: 75, containLabel: false },
    xAxis: { type: 'category', data: data.map(row => row.label), axisLine: { lineStyle: { color: '#e7eaf1' } }, axisTick: { show: false }, axisLabel: { hideOverlap: true, width: 90, overflow: 'truncate' } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eff0f6', type: 'dashed' } }, axisLabel: { formatter: (value: number) => new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 2 }).format(value) } },
    aria: { enabled: true },
  };
  if (continuous) option.xAxis = { type: axisType, scale: payload.x_axis_scale === true, name: axisType === 'time' ? `${config.x} (UTC)` : config.x, nameLocation: 'middle', nameGap: 30, axisLabel: { hideOverlap: true } };
  if (['bar', 'line', 'area', 'horizontal', 'histogram'].includes(config.kind)) {
    const horizontal = config.kind === 'horizontal';
    if (horizontal) { option.yAxis = { type: axisType, name: axisType === 'time' ? `${config.x} (UTC)` : undefined, ...(continuous ? {} : { data: data.map(row => row.label) }), axisTick: { show: false }, axisLine: { lineStyle: { color: '#e7eaf1' } }, axisLabel: { width: 100, overflow: 'truncate' } }; option.xAxis = { type: 'value', splitLine: { lineStyle: { color: '#eff0f6' } } }; option.grid = { left: 120, right: 35, top: 20, bottom: 40 }; }
    option.series = [{ type: config.kind === 'line' || config.kind === 'area' ? 'line' : 'bar', name: config.y, data: data.map((row, index) => item(continuous ? (horizontal ? [row.value, row.x] : [row.x, row.value]) : row.value, index)), smooth: false, step: payload.step, symbolSize: 6, barMaxWidth: 56, itemStyle: { borderRadius: config.kind === 'histogram' ? 0 : [5, 5, 0, 0] }, ...(config.kind === 'area' ? { areaStyle: { opacity: .13 } } : {}) }];
  } else if (config.kind === 'stacked') {
    const labels = [...new Set(data.map(row => row.label))];
    const groups = [...new Set(data.map(row => row.group))];
    option.xAxis = { ...option.xAxis as object, data: labels };
    option.legend = { bottom: 0, type: 'scroll' };
    // Preserve the first matching row and original selection index without
    // rescanning all source rows for every group/category pair.
    const indexes = new Map<string, Map<string, number>>();
    data.forEach((row, index) => {
      if (!indexes.has(row.group)) indexes.set(row.group, new Map());
      const group = indexes.get(row.group)!;
      if (!group.has(row.label)) group.set(row.label, index);
    });
    option.series = groups.map(group => ({ type: 'bar', name: group, stack: 'total', barMaxWidth: 60, data: labels.map(label => { const index = indexes.get(group)?.get(label) ?? -1; return item(data[index]?.value ?? 0, index); }) }));
  } else if (config.kind === 'scatter' || config.kind === 'bubble') {
    option.grid = { top: 35, right: 30, bottom: 80, left: 75 };
    option.xAxis = { type: axisType, name: axisType === 'time' ? `${config.x} (UTC)` : config.x, nameLocation: 'middle', nameGap: 30, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.yAxis = { type: 'value', name: config.y, splitLine: { lineStyle: { color: '#f0f1f6' } } };
    option.tooltip = { trigger: 'item', confine: true };
    option.legend = { bottom: 0, type: 'scroll' };
    if (interactive) option.brush = { xAxisIndex: 0, yAxisIndex: 0, brushMode: 'single', transformable: true, removeOnClick: false, brushStyle: { borderColor: color, color: `${color}18` }, outOfBrush: { colorAlpha: .2 } };
    const maximum = data.reduce((maximum, row) => Math.max(maximum, Math.abs(row.size || 1)), 1);
    const grouped = new Map<string, ReturnType<typeof item<number[]>>[]>();
    data.forEach((row, index) => {
      if (!grouped.has(row.group)) grouped.set(row.group, []);
      grouped.get(row.group)!.push(item([row.x, row.y, row.size], index));
    });
    option.series = [...grouped].map(([group, points]) => ({ type: 'scatter', name: group, dimensions: [{ name: config.x || 'X', type: axisType === 'time' ? 'time' : 'float' }, { name: config.y || 'Y', type: 'float' }, { name: config.size || labels.size, type: 'float' }], encode: { x: 0, y: 1, tooltip: config.kind === 'bubble' ? [0, 1, 2] : [0, 1] }, data: points, symbolSize: config.kind === 'bubble' ? (value: number[]) => 8 + Math.sqrt(Math.abs(value[2] || 0) / maximum) * 34 : 8, itemStyle: { opacity: .72 } }));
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
      const maximum = Math.max(...top.map(item => item.value), 1) * 1.2;
      option.radar = { indicator: top.map(item => ({ name: item.name, max: maximum })), radius: '64%', splitArea: { areaStyle: { color: ['#faf9ff', '#fff'] } } };
      option.series = [{ type: 'radar', data: [{ value: top.map(item => item.value), name: config.y }], areaStyle: { opacity: .16 } }];
    }
  } else if (config.kind === 'box') {
    option.series = [{ type: 'boxplot', data: data.map((row, index) => item(row.values, index)), itemStyle: { color: `${color}24`, borderColor: color } }, { type: 'scatter', name: labels.outliers, data: data.flatMap((row, i) => row.outliers.map(value => ({ value: [i, value], linkedSelection: payload.selections?.[i] ? { label: `${payload.selections[i].label} · ${config.y}=${value}`, conditions: [...payload.selections[i].conditions, { column: config.y, operator: 'range', lower: value, upper: value }] } : undefined }))), symbolSize: 5 }];
  } else if (config.kind === 'heatmap') {
    const labels = payload.labels || [];
    option.xAxis = { type: 'category', name: payload.x_label, data: labels, axisLabel: { rotate: 25, interval: 0 } };
    option.yAxis = { type: 'category', name: payload.y_label, data: labels };
    option.grid = { top: 20, right: 25, bottom: 85, left: 100 };
    option.tooltip = { position: 'top', confine: true };
    option.visualMap = { min: payload.value_min ?? -1, max: payload.value_max ?? 1, calculable: true, orient: 'horizontal', bottom: 0, left: 'center', inRange: { color: ['#38b9a0', '#f4f4fa', color] } };
    option.series = [{ type: 'heatmap', data: payload.data as number[][], label: { show: labels.length <= 8, formatter: (params: unknown) => { const v = (params as { value: number[] }).value[2]; return v == null ? '—' : payload.value_format === 'count' ? String(v) : v.toFixed(2); } }, itemStyle: { borderColor: '#fff', borderWidth: 3 } }];
  } else if (config.kind === 'waterfall') {
    let total = 0;
    const base: number[] = [], values: number[] = [];
    for (const row of data) { const value = row.value ?? 0; base.push(value >= 0 ? total : total + value); values.push(Math.abs(value)); total += value; }
    option.series = [{ type: 'bar', stack: 'total', silent: true, itemStyle: { color: 'transparent' }, data: base }, { type: 'bar', name: config.y, stack: 'total', data: values.map((value, i) => ({ value, linkedSelection: payload.selections?.[i], itemStyle: { color: (data[i].value ?? 0) < 0 ? '#e67b9e' : color } })), barMaxWidth: 55 }];
  }
  if (compact) {
    option.textStyle = { ...option.textStyle, fontSize: 12 };
    if (['bar', 'line', 'area', 'histogram'].includes(config.kind)) {
      option.grid = { top: 18, right: 24, bottom: 30, left: 60 };
      option.yAxis = { ...option.yAxis as object, splitNumber: 3 };
    }
    if (config.kind === 'donut' || config.kind === 'pie') {
      option.series = [{ ...(option.series as object[])[0], label: { show: false }, center: ['50%', '42%'], radius: config.kind === 'donut' ? ['42%', '68%'] : '68%' }];
    }
  }
  for (const key of ['xAxis','yAxis'] as const) {
    const axis=option[key];
    if(axis && !Array.isArray(axis) && axis.type==='time') axis.axisLabel={...axis.axisLabel,hideOverlap:true,formatter:{year:'{yyyy}',month:'{MMM} {yyyy}',day:'{MMM} {d}',hour:'{HH}:{mm}',minute:'{HH}:{mm}',second:'{HH}:{mm}:{ss}',millisecond:'{HH}:{mm}:{ss}.{SSS}'}};
  }
  if(payload.change_points?.length&&Array.isArray(option.series))option.series=option.series.map(series=>({...series,markLine:{silent:true,symbol:['none','none'],label:{show:false},lineStyle:{type:'dashed',color,opacity:.65},data:payload.change_points!.map(x=>({xAxis:x}))}}));
  return option;
}
