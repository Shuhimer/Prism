export type Distribution = {
  dataset_id: string; version_id: string; column: string;
  observation_basis?: 'first_rows' | 'cached_preview';
  kind: 'numeric' | 'categorical'; status: 'ready' | 'unavailable'; reason?: string;
  total_rows: number | null; analyzed_rows: number; coverage: 'full' | 'first_rows_preview';
  denominator: number; missing_count: number; invalid_count: number; valid_count: number;
  bins: { lower: number; upper: number; count: number; upper_inclusive: boolean }[];
  categories: { value: string; count: number; percentage: number }[]; other_count: number;
};
export type DistributionRow = { label: string; count: number; percentage: number; role: 'value' | 'other' | 'missing' | 'invalid' };
/** Percentages always use all analyzed rows, including missing/invalid values. */
export function distributionRows(result: Distribution): DistributionRow[] {
  const row = (label: string, count: number, role: DistributionRow['role'] = 'value'): DistributionRow => ({
    label, count, role, percentage: result.denominator > 0 ? count / result.denominator * 100 : 0,
  });
  const values = result.kind === 'numeric'
    ? result.bins.map(bin => row(`[${bin.lower}, ${bin.upper}${bin.upper_inclusive ? ']' : ')'}`, bin.count))
    : [...result.categories.map(category => row(category.value, category.count)), row('Other categories', result.other_count, 'other')];
  return [...values, row('Missing values', result.missing_count, 'missing'), row('Invalid values', result.invalid_count, 'invalid')];
}
