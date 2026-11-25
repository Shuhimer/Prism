import type { EChartsOption } from 'echarts';
import type { ChartResult } from '../../types';

export const axisDimensions = ['x', 'y'] as const;
export type AxisDimension = typeof axisDimensions[number];
export type AxisKind = 'value' | 'time';
export type AxisLimits = { min?: number; max?: number };
export type PlotLimits = Partial<Record<AxisDimension, AxisLimits>>;
export type PlotAxes = Partial<Record<AxisDimension, AxisKind>>;
type Extent = { min: number; max: number };

function finite(value: number) {
  return Math.max(-Number.MAX_VALUE, Math.min(Number.MAX_VALUE, value));
}

function padding(min: number, max: number, type: AxisKind) {
  const span = max - min;
  if (span > 0) return Math.max(Number.MIN_VALUE, Number.isFinite(span) ? span * .05 : max * .05 - min * .05);
  if (type === 'time') return 60000;
  return min === 0 ? 1 : Math.max(Number.MIN_VALUE, Math.abs(min) * .05);
}

export function paddedAxisExtent(data: Extent, type: AxisKind, zeroBaseline = false): Extent | undefined {
  if (!Number.isFinite(data.min) || !Number.isFinite(data.max) || data.min > data.max) return;
  const min = zeroBaseline ? Math.min(data.min, 0) : data.min;
  const max = zeroBaseline ? Math.max(data.max, 0) : data.max;
  const pad = padding(min, max, type);
  return {
    min: zeroBaseline && min === 0 ? 0 : finite(min - pad),
    max: zeroBaseline && max === 0 && min < 0 ? 0 : finite(max + pad),
  };
}

export function resolveAxisExtent(automatic: Extent | undefined, limits: AxisLimits, type: AxisKind): AxisLimits {
  let min = limits.min ?? automatic?.min;
  let max = limits.max ?? automatic?.max;
  if (limits.min !== undefined && limits.max === undefined && (max === undefined || max <= limits.min || !Number.isFinite(max - limits.min))) {
    max = finite(limits.min + padding(limits.min, limits.min, type));
  }
  if (limits.max !== undefined && limits.min === undefined && (min === undefined || min >= limits.max || !Number.isFinite(limits.max - min))) {
    min = finite(limits.max - padding(limits.max, limits.max, type));
  }
  return { min, max };
}

function axisAt(option: EChartsOption, dimension: AxisDimension) {
  const axes = option[`${dimension}Axis`];
  return Array.isArray(axes) ? axes[0] : axes;
}

export function editablePlotAxes(option: EChartsOption): PlotAxes {
  const axes: PlotAxes = {};
  for (const dimension of axisDimensions) {
    const axis = axisAt(option, dimension);
    if ((axis?.type === 'value' || axis?.type === 'time') && axis.show !== false && axis.axisLabel?.show !== false) axes[dimension] = axis.type;
  }
  return axes;
}

/** ECharts supplies rendered data extents, including stacks and encoded interval endpoints. */
export function analysisAxisOption(option: EChartsOption, plot: ChartResult, limits: PlotLimits, language: string): EChartsOption {
  const result = { ...option };
  const axes = editablePlotAxes(option);
  const frequencyPlot = plot.kind === 'histogram' || plot.diagnostic_key === 'residual_distribution';
  for (const dimension of axisDimensions) {
    const type = axes[dimension];
    if (!type) continue;
    const axis = axisAt(option, dimension);
    if (axis?.type !== 'value' && axis?.type !== 'time') continue;
    const config = limits[dimension] ?? {};
    const baseline = type === 'value' && dimension === 'y' && frequencyPlot;
    const bounded = plot.kind === 'ecdf' ? dimension === 'y' : plot.kind !== 'scatter' && plot.kind !== 'bubble';
    const fixedMin = bounded && typeof axis.min === 'number' ? axis.min : undefined;
    const fixedMax = bounded && typeof axis.max === 'number' ? axis.max : undefined;
    let formatExtent: AxisLimits = { min: config.min, max: config.max };
    const formatters = new Map<string, Intl.NumberFormat>();
    const format = (value: number) => {
      const magnitude = Math.abs(value);
      const span = (formatExtent.max ?? NaN) - (formatExtent.min ?? NaN);
      // Keep guard digits beyond the approximate tick interval, including
      // for large offsets where the range is small relative to the values.
      const digits = magnitude && span > 0 && Number.isFinite(span)
        ? Math.max(3, Math.min(17, Math.floor(Math.log10(magnitude)) - Math.floor(Math.log10(span / 5)) + 3))
        : 15;
      const notation = magnitude >= 1e12 || magnitude > 0 && magnitude < 1e-6 ? 'scientific' : 'standard';
      const key = `${notation}:${digits}`;
      let formatter = formatters.get(key);
      if (!formatter) {
        formatter = new Intl.NumberFormat(language, { notation, maximumSignificantDigits: digits });
        formatters.set(key, formatter);
      }
      return formatter.format(value);
    };
    const autoExtent = (data: Extent) => {
      const padded = paddedAxisExtent(data, type, baseline);
      if (!padded) return fixedMin !== undefined && fixedMax !== undefined ? { min: fixedMin, max: fixedMax } : undefined;
      return { min: fixedMin ?? padded.min, max: fixedMax ?? padded.max };
    };
    const bounds = {
      mainType: undefined,
      min: config.min ?? ((data: Extent) => { formatExtent = resolveAxisExtent(autoExtent(data), config, type); return formatExtent.min ?? fixedMin; }),
      max: config.max ?? ((data: Extent) => { formatExtent = resolveAxisExtent(autoExtent(data), config, type); return formatExtent.max ?? fixedMax; }),
    };
    const updated = axis.type === 'value' ? {
      ...axis,
      ...bounds,
      scale: true,
      ...(plot.diagnostic_key === 'residual_vs_fitted' && dimension === 'y' ? { dataMin: 0, dataMax: 0 } : {}),
      ...(fixedMin === undefined || fixedMax === undefined
        ? { axisLabel: { ...axis.axisLabel, formatter: axis.axisLabel?.formatter ?? format, hideOverlap: true } } : {}),
    } : { ...axis, ...bounds };
    if (dimension === 'x') result.xAxis = Array.isArray(option.xAxis) ? [updated, ...option.xAxis.slice(1)] : updated;
    else result.yAxis = Array.isArray(option.yAxis) ? [updated, ...option.yAxis.slice(1)] : updated;
  }
  return result;
}
