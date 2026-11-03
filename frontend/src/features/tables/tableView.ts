import type { Cell } from '../../types';
export type TableFilter = { column: string; operator: 'contains' | 'eq' | 'neq' | 'gt' | 'lt' | 'is_null' | 'not_null'; value: string };
export type TableView = { sort: { column: string; direction: 'asc' | 'desc' } | null; table_filters: TableFilter[] };
export const emptyTableView: TableView = { sort: null, table_filters: [] };
export function nextTableSort(view: TableView, column: string): TableView {
  return { ...view, sort: view.sort?.column !== column ? { column, direction: 'asc' } : view.sort.direction === 'asc' ? { column, direction: 'desc' } : null };
}
/** Only used for complete in-memory results, never for server viewport pages. */
export function applyTableView(rows: Record<string, Cell>[], view: TableView) {
  const filtered = rows.filter(row => view.table_filters.every(filter => {
    const cell = row[filter.column];
    if (filter.operator === 'is_null') return cell == null;
    if (filter.operator === 'not_null') return cell != null;
    if (cell == null) return false;
    const text = String(cell), value = filter.value;
    if (filter.operator === 'contains') return text.toLowerCase().includes(value.toLowerCase());
    if (typeof cell === 'number') {
      const numeric = value.trim() ? Number(value) : NaN;
      if (!Number.isFinite(numeric)) return false;
      if (filter.operator === 'eq') return cell === numeric;
      if (filter.operator === 'neq') return cell !== numeric;
      return filter.operator === 'gt' ? cell > numeric : cell < numeric;
    }
    if (filter.operator === 'eq') return text === value;
    if (filter.operator === 'neq') return text !== value;
    return filter.operator === 'gt' ? text > value : text < value;
  }));
  if (!view.sort) return filtered;
  const { column, direction } = view.sort;
  return filtered.sort((a, b) => {
    const left = a[column], right = b[column];
    if (left == null) return right == null ? 0 : 1;
    if (right == null) return -1;
    const order = typeof left === 'number' && typeof right === 'number' ? left - right : String(left) < String(right) ? -1 : String(left) > String(right) ? 1 : 0;
    return direction === 'desc' ? -order : order;
  });
}
