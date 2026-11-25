import type { ResultTable } from '../../types';

/** Recognize only the streamed OLS coefficient contract; leave other tables intact. */
export function isRegressionCoefficientTable(method: string | undefined, table: ResultTable): boolean {
  return method === 'regression' && table.title === '회귀 계수' && table.columns.length === 4
    && ['feature', 'coefficient', 'coefficient_status', 'coefficient_text'].every(key => table.columns.includes(key));
}

export function regressionCoefficientTable(table: ResultTable, translate: (key: string) => string): ResultTable {
  const statuses: Record<string, string> = { finite: 'Finite value', overflow: 'Exceeds numeric range', underflow: 'Below numerical precision' };
  return { ...table, columns: ['Feature', 'coefficient'], rows: table.rows.map(row => ({
    Feature: row.feature,
    coefficient: row.coefficient_status === 'finite' && typeof row.coefficient === 'number'
      ? row.coefficient : translate(statuses[String(row.coefficient_status)] || 'Unavailable'),
  })) };
}

export function regressionCoefficientDetails(table: ResultTable, translate: (key: string) => string): ResultTable {
  const statuses: Record<string, string> = { finite: 'Finite value', overflow: 'Exceeds numeric range', underflow: 'Below numerical precision' };
  return { ...table, columns: ['Feature', 'Numeric status', 'Value text'], rows: table.rows.map(row => ({
    Feature: row.feature,
    'Numeric status': translate(statuses[String(row.coefficient_status)] || 'Unavailable'),
    'Value text': row.coefficient_text ?? null,
  })) };
}
