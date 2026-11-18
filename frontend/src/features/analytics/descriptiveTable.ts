import type {ResultTable} from '../../types';

const headings: Record<string, string> = {
  column: 'Column', dtype: 'Data type', count: 'Valid values', unique: 'Distinct values',
  mean: 'Mean', std: 'Standard deviation', min: 'Minimum', '25%': '25th percentile',
  '50%': 'Median', '75%': '75th percentile', max: 'Maximum',
  skewness: 'Skewness', missing: 'Missing values',
};

/** Translate service-owned headings only; dataset column names are cell values. */
export function descriptiveTable(table: ResultTable, translate: (key: string) => string): ResultTable {
  const columns = table.columns.map(key => headings[key] ? translate(headings[key]) : key);
  return {
    ...table, columns,
    rows: table.rows.map(row => Object.fromEntries(table.columns.map((key, i) => [columns[i], row[key]]))),
  };
}
