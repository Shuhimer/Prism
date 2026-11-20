import type {AnalysisResult} from '../../types';

type Row = Record<string, unknown>;
export const comparesGroupMeans = (method: string) => ['anova', 'welch_anova', 'ttest'].includes(method);

export type GroupMean = {label: string; count: number; mean: number|string|null};

function observation(row: Row): GroupMean | null {
  if (!row || typeof row !== 'object') return null;
  const label = row.label ?? row.group;
  const count = row.n ?? row.valid_rows ?? row.count;
  if (!['string', 'number', 'boolean'].includes(typeof label) ||
      typeof count !== 'number' || !Number.isSafeInteger(count) || count < 0) return null;

  // Saved overflow/underflow means carry a decimal representation. Never turn missing data into a zero.
  const finiteMean = typeof row.mean === 'number' && Number.isFinite(row.mean);
  const recordedText = typeof row.mean_text === 'string' && /^[+-]?\d+(?:\.\d*)?(?:e[+-]?\d+)?$/i.test(row.mean_text);
  const unrepresentable = row.mean_status === 'overflow' || row.mean_status === 'underflow';
  let mean: GroupMean['mean'] = null;
  if (count > 0 && (!row.mean_status || row.mean_status === 'finite' || row.mean_status === 'zero' || unrepresentable)) {
    if (finiteMean && !unrepresentable) mean = row.mean as number;
    else if (recordedText) mean = row.mean_text as string;
  }
  return {label: String(label), count, mean};
}

/** Project only group statistics present in the saved result. Never recalculate on a different cohort. */
export function groupMeans(result: AnalysisResult, selectedFeature?: string, selectedGroup?: string) {
  if (!comparesGroupMeans(result.method) || result.column_results?.length) return null;
  const receipt = result.welch_test;
  const summary = result.tables?.find(table => ['Group descriptive statistics', '집단별 요약'].includes(table.title));
  const source = summary?.rows.length ? summary.rows : receipt?.groups || [];
  // Shared and compact receipts may contain counts without any permissioned mean fields.
  if (!source.some(row => row && (Object.hasOwn(row, 'mean') || Object.hasOwn(row, 'mean_text')))) return null;
  const groups = source.map(observation).filter((row): row is GroupMean => row !== null);
  if (!groups.length) return null;
  return {
    feature: selectedFeature || receipt?.feature || result.parameters?.features?.[0],
    group: selectedGroup || receipt?.group_column || result.parameters?.group,
    groups,
  };
}
