import { chartCatalog } from '../../catalog';
import { t, tr } from '../../i18n';
import type { ChartConfig, ChartKind } from '../../types';

const aggregationLabels: Record<ChartConfig['aggregation'], string> = {
  sum: 'Sum', mean: 'Mean', count: 'Count', median: 'Median', min: 'Minimum', max: 'Maximum',
};

const categoryMeasures = new Set<ChartKind>([
  'bar', 'horizontal', 'line', 'area', 'stacked', 'grouped', 'percent_stacked',
  'stacked_area', 'multi_line', 'pie', 'donut', 'radar', 'funnel', 'treemap',
  'waterfall', 'pareto', 'calendar',
]);

/** Only newly generated titles opt in. Older saved charts may have user-written titles. */
export function refreshAutomaticTitle(config: ChartConfig): ChartConfig {
  if (!config.auto_title) return config;
  const kind = chartCatalog.find(chart => chart.kind === config.kind)?.label || config.kind;
  let title = kind;
  if (categoryMeasures.has(config.kind)) {
    if (config.x && config.y) {
      // Pinned metrics can be ratios or distinct counts with their own definitions.
      if (config.metric) title = tr`${config.x}별 ${config.y}`;
      else if (config.aggregation==='count' && config.x===config.y) title = tr`${config.x}별 ${t('Count')}`;
      else title = tr`${t(aggregationLabels[config.aggregation])} of ${config.y} by ${config.x}`;
    } else {
      title = config.y || config.x || kind;
    }
  } else if (['scatter', 'bubble', 'density2d', 'bland_altman'].includes(config.kind)) {
    title = [config.x, config.y].filter(Boolean).join(' × ') || kind;
  } else if (['histogram', 'qq', 'kde', 'ecdf', 'box', 'violin', 'acf', 'pacf'].includes(config.kind) && config.y) {
    title = `${kind} · ${config.y}`;
  }
  return { ...config, title: Array.from(title).slice(0, 120).join('') };
}
