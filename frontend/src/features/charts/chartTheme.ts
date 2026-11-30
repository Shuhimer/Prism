import type { EChartsOption } from 'echarts';

export type ChartTheme = { surface: string; mutedSurface: string; text: string; muted: string; border: string; accent: string; grid?: string };
export function readChartTheme(): ChartTheme {
  const style = typeof document === 'undefined' ? null : getComputedStyle(document.documentElement);
  const token = (name: string, fallback: string) => style?.getPropertyValue(name).trim() || fallback;
  return { surface: token('--surface', '#ffffff'), mutedSurface: token('--surface-muted', '#f5f6fa'), text: token('--text', '#32354d'), muted: token('--text-muted', '#737b91'), border: token('--border', '#e7eaf1'), accent: token('--accent', '#075fb8'), grid: token('--divider', '#d5d5d5') };
}

// Only presentation nodes are copied: callbacks, data, selections and user colors remain intact.
// ECharts' heterogeneous component options use different unions for the same style nodes.
type Style = { [key: string]: any };
function components(value: any, update: (value: Style) => Style): any {
  return Array.isArray(value) ? value.map(update) : update(value || {});
}
export function themedChartOption(source: EChartsOption, theme: ChartTheme): EChartsOption {
  const option: Style = { ...source, backgroundColor: theme.surface, textStyle: { ...source.textStyle, color: theme.text } };
  if (Array.isArray(source.graphic) && source.graphic.some(item=>item.id==='point-sample')) {
    option.graphic=source.graphic.map(item=>item.id==='point-sample'&&'style' in item?{...item,style:{...item.style,fill:theme.muted}}:item);
  }
  option.tooltip = components(option.tooltip, item => ({ ...item, backgroundColor: theme.surface, borderColor: theme.border, textStyle: { ...item.textStyle, color: theme.text }, axisPointer: { ...item.axisPointer, lineStyle: { ...item.axisPointer?.lineStyle, color: theme.muted }, crossStyle: { ...item.axisPointer?.crossStyle, color: theme.muted }, label: { ...item.axisPointer?.label, color: theme.surface, backgroundColor: theme.text } } }));
  for (const key of ['xAxis', 'yAxis', 'angleAxis', 'radiusAxis', 'parallelAxis']) if (option[key]) option[key] = components(option[key], item => ({ ...item,
    nameTextStyle: { ...item.nameTextStyle, color: theme.muted }, axisLabel: { ...item.axisLabel, color: theme.muted },
    axisLine: { ...item.axisLine, lineStyle: { ...item.axisLine?.lineStyle, color: theme.border } }, axisTick: { ...item.axisTick, lineStyle: { ...item.axisTick?.lineStyle, color: theme.border } },
    splitLine: { ...item.splitLine, lineStyle: { ...item.splitLine?.lineStyle, color: theme.grid || theme.border } }, splitArea: { ...item.splitArea, areaStyle: { ...item.splitArea?.areaStyle, color: [theme.surface, theme.mutedSurface] } },
  }));
  if (option.calendar) option.calendar = components(option.calendar, item => ({...item, itemStyle:{...item.itemStyle,color:theme.mutedSurface,borderColor:theme.surface},dayLabel:{...item.dayLabel,color:theme.muted},monthLabel:{...item.monthLabel,color:theme.muted},yearLabel:{...item.yearLabel,color:theme.text}}));
  if (option.geo) option.geo = components(option.geo,item=>({...item,itemStyle:{...item.itemStyle,areaColor:theme.mutedSurface,borderColor:theme.border}}));
  if (option.grid) option.grid = components(option.grid, item => ({ ...item, backgroundColor: theme.surface, borderColor: theme.border }));
  if (option.legend) option.legend = components(option.legend, item => ({ ...item, textStyle: { ...item.textStyle, color: theme.text }, inactiveColor: theme.muted, pageTextStyle: { ...item.pageTextStyle, color: theme.text }, pageIconColor: theme.text, pageIconInactiveColor: theme.border }));
  if (option.radar) option.radar = components(option.radar, item => ({ ...item, axisName: { ...item.axisName, color: theme.muted }, axisLine: { ...item.axisLine, lineStyle: { ...item.axisLine?.lineStyle, color: theme.border } }, splitLine: { ...item.splitLine, lineStyle: { ...item.splitLine?.lineStyle, color: theme.grid || theme.border } }, splitArea: { ...item.splitArea, areaStyle: { ...item.splitArea?.areaStyle, color: [theme.surface, theme.mutedSurface] } } }));
  if (option.visualMap) option.visualMap = components(option.visualMap, item => ({ ...item, textStyle: { ...item.textStyle, color: theme.text }, borderColor: theme.border, backgroundColor: theme.surface }));
  if (option.dataZoom) option.dataZoom = components(option.dataZoom, item => ({ ...item, backgroundColor: theme.mutedSurface, borderColor: theme.border, textStyle: { ...item.textStyle, color: theme.text }, dataBackground: { ...item.dataBackground, lineStyle: { ...item.dataBackground?.lineStyle, color: theme.muted }, areaStyle: { ...item.dataBackground?.areaStyle, color: theme.border } }, handleStyle: { ...item.handleStyle, color: theme.surface, borderColor: theme.muted }, moveHandleStyle: { ...item.moveHandleStyle, color: theme.muted } }));
  if(option.graphic)option.graphic=components(option.graphic,item=>item.type==='text'?{...item,style:{...item.style,fill:theme.text}}:item);
  if (option.title) option.title = components(option.title, item => ({ ...item, textStyle: { ...item.textStyle, color: theme.text }, subtextStyle: { ...item.subtextStyle, color: theme.muted } }));
  if (option.series) option.series = components(option.series, series => {
    const inside = ['heatmap', 'funnel', 'treemap'].includes(series.type) || series.label?.position === 'inside';
    const result: Style = { ...series, label: { ...series.label, color: inside ? '#ffffff' : theme.text, ...(inside ? { textBorderColor: '#202432', textBorderWidth: 2 } : {}) } };
    if (['prism-reference-line','prism-bar-average-line'].includes(series.id)&&series.markLine) result.markLine={...series.markLine,
      lineStyle:{...series.markLine.lineStyle,color:theme.text},label:{...series.markLine.label,color:theme.text,backgroundColor:theme.surface}};
    if (['bar', 'line', 'scatter'].includes(series.type)) result.itemStyle = { ...series.itemStyle, borderColor: theme.muted, borderWidth: series.itemStyle?.borderWidth ?? 0.5 };
    if (['pie', 'heatmap', 'treemap'].includes(series.type)) result.itemStyle = { ...series.itemStyle, borderColor: theme.surface };
    return result;
  });
  return option as EChartsOption;
}

export function chartExportOptions(theme: ChartTheme) {
  return { type: 'png' as const, pixelRatio: 2, backgroundColor: theme.surface };
}
