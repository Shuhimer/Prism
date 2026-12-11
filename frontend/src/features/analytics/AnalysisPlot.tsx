import { useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import type { ChartResult } from '../../types';
import { useLocale } from '../../i18n';
import { ChartView } from '../charts/ChartViewLazy';
import { AxisLimitsEditor } from './AxisLimitsEditor';
import { ResponseSurface, type SurfaceData } from './ResponseSurface';
import { analysisAxisOption, editablePlotAxes, type PlotLimits } from './analysisAxisLimits';

const autoLimits: PlotLimits = {};

export function AnalysisPlot({ plot, option, resultKey, compact, onSurfaceView }: {
  plot: ChartResult;
  option: EChartsOption | null;
  resultKey: string;
  compact?: boolean;
  onSurfaceView?: (view: Partial<Pick<SurfaceData, 'display' | 'rotation' | 'elevation'>>) => void;
}) {
  const language = useLocale();
  const [byResult, setByResult] = useState<Record<string, PlotLimits>>({});
  const limits = byResult[resultKey] ?? autoLimits;
  const surface = plot.surface;
  const base = surface ? null : option;
  const shown = useMemo(() => base ? analysisAxisOption(base, plot, limits, language) : null, [base, plot, limits, language]);
  if (!surface && !shown) return null;
  const axes = surface ? { x: 'value', y: 'value' } as const : editablePlotAxes(base!);
  return <>
    <AxisLimitsEditor key={resultKey} axes={axes} limits={limits}
      onChange={value => setByResult(previous => ({ ...previous, [resultKey]: value }))} />
    {surface ? <ResponseSurface key={resultKey} data={surface} limits={limits} onView={onSurfaceView} /> : <ChartView compact={compact} option={shown!} />}
  </>;
}
