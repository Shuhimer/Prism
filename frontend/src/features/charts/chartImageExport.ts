import type { EChartsOption, SeriesOption } from 'echarts';

/** Exports are captured and disposed synchronously, before another animation frame. */
export function chartImageExportOption(option: EChartsOption): EChartsOption {
  const series = option.series;
  const snapshotSeries = (item: SeriesOption) => ({ ...item, progressive: 0 });
  return {
    ...option,
    animation: false,
    // animation:false does not disable ECharts' progressive Canvas painting.
    // Finish every point before getDataURL(), including restored WebGL series.
    ...(series ? { series: Array.isArray(series) ? series.map(snapshotSeries) : snapshotSeries(series) } : {}),
  };
}
