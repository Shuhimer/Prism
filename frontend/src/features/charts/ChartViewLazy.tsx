import {Suspense, lazy, memo, type ComponentProps} from 'react';
import {Loading} from '../../components';
import type {ChartView as ChartViewImpl, ChartInstance} from './ChartView';

// ECharts is large; keep it out of the entry and screen chunks until a chart is actually rendered.
const LoadedChartView = lazy(() => import('./ChartView').then(module => ({default: module.ChartView})));

export type {ChartInstance};
export const ChartView = memo(function ChartView(props: ComponentProps<typeof ChartViewImpl>) {
  return <Suspense fallback={<Loading />}><LoadedChartView {...props} /></Suspense>;
});

export async function exportImage(chart: ChartInstance | null, name: string, type: 'png' | 'svg') {
  if (!chart) return;
  const module = await import('./ChartView');
  module.exportImage(chart, name, type);
}
