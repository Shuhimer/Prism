/** Portable table rules: no React, network, storage or application imports. */
export type TableCell = string | number | boolean | null;
export type TableFilter = { column: string; operator: 'contains' | 'not_contains' | 'starts_with' | 'ends_with' | 'in' | 'not_in' | 'eq' | 'neq' | 'gt' | 'gte' | 'lt' | 'lte' | 'is_null' | 'not_null'; value: string; values?:string[]; source?:'header_summary' };
export type TableSort = { column: string; direction: 'asc' | 'desc' };
export type TableView = { sort: TableSort | TableSort[] | null; table_filters: TableFilter[] };
export const MAX_SORT_COLUMNS = 5;
export const emptyTableView: TableView = { sort: null, table_filters: [] };
export const tableSorts = (view: TableView): TableSort[] => Array.isArray(view.sort) ? view.sort : view.sort ? [view.sort] : [];
export function setTableSort(view: TableView, column: string, direction: TableSort['direction'] | null): TableView {
  const items = tableSorts(view), index = items.findIndex(item => item.column === column);
  if (direction && index < 0 && items.length >= MAX_SORT_COLUMNS) return view;
  const next = direction ? index < 0 ? [...items, {column, direction}] : items.map(item => item.column === column ? {column, direction} : item) : items.filter(item => item.column !== column);
  return {...view, sort: next.length ? next : null};
}
export function nextTableSort(view: TableView, column: string): TableView {
  const current = tableSorts(view).find(item => item.column === column);
  return setTableSort(view, column, !current ? 'asc' : current.direction === 'asc' ? 'desc' : null);
}
export type TableColumnKind = 'numeric' | 'date' | 'datetime' | 'boolean' | 'text';
export function tableColumnKind(dtype: string | undefined, values: TableCell[]): TableColumnKind {
  if (dtype) {
    if (/\[\]|\b(?:ARRAY|STRUCT|LIST|MAP|UNION|INTERVAL)\b/i.test(dtype)) return 'text';
    if (/BOOL/i.test(dtype)) return 'boolean';
    if (/TIMESTAMP|DATETIME/i.test(dtype)) return 'datetime';
    if (/^DATE$/i.test(dtype)) return 'date';
    if (/INT|FLOAT|DOUBLE|DECIMAL|NUMERIC|REAL|HUGEINT/i.test(dtype)) return 'numeric';
    return 'text';
  }
  const value = values.find(value => value != null);
  return typeof value === 'number' ? 'numeric' : typeof value === 'boolean' ? 'boolean' : 'text';
}
export function filterOperators(kind: TableColumnKind): TableFilter['operator'][] {
  return [...(kind === 'text' ? ['contains', 'not_contains', 'starts_with', 'ends_with', 'eq', 'neq'] : kind === 'boolean' ? ['eq', 'neq'] : ['eq', 'neq', 'gt', 'gte', 'lt', 'lte']), 'is_null', 'not_null'] as TableFilter['operator'][];
}
/** Only used for complete in-memory results, never for server viewport pages. */
export function applyTableView(rows: Record<string, TableCell>[], view: TableView) {
  const filtered = rows.filter(row => view.table_filters.every(filter => {
    const cell = row[filter.column];
    if (filter.operator === 'is_null') return cell == null;
    if (filter.operator === 'not_null') return cell != null;
    if (cell == null) return false;
    if(filter.operator==='in'||filter.operator==='not_in') {
      const values=filter.values||[];
      const found=values.some(value=>typeof cell==='number'?value.trim()!==''&&Number.isFinite(Number(value))&&cell===Number(value):String(cell)===value);
      return filter.operator==='in'?found:!found;
    }
    const text = String(cell), value = filter.value, lower = text.toLowerCase(), query = value.toLowerCase();
    if (filter.operator === 'contains') return lower.includes(query);
    if (filter.operator === 'not_contains') return !lower.includes(query);
    if (filter.operator === 'starts_with') return lower.startsWith(query);
    if (filter.operator === 'ends_with') return lower.endsWith(query);
    const right = typeof cell === 'number' ? value.trim() ? Number(value) : NaN : value;
    if (typeof right === 'number' && !Number.isFinite(right)) return false;
    const left = typeof cell === 'number' ? cell : text;
    if (filter.operator === 'eq') return left === right;
    if (filter.operator === 'neq') return left !== right;
    if (filter.operator === 'gt') return left > right;
    if (filter.operator === 'gte') return left >= right;
    if (filter.operator === 'lt') return left < right;
    return left <= right;
  }));
  const sorts = tableSorts(view);
  if (!sorts.length) return filtered;
  return filtered.sort((a, b) => {
    for (const {column, direction} of sorts) {
      const left = a[column], right = b[column];
      if (left == null && right == null) continue;
      if (left == null) return 1;
      if (right == null) return -1;
      const order = typeof left === 'number' && typeof right === 'number' ? left - right : String(left) < String(right) ? -1 : String(left) > String(right) ? 1 : 0;
      if (order) return direction === 'desc' ? -order : order;
    }
    return 0;
  });
}

/** Preserve manual filters and other columns when replacing a summary selection. */
export function setHeaderSelection(view:TableView,column:string,filters:TableFilter[]):TableView {
  const keep=view.table_filters.filter(item=>!(item.column===column&&item.source==='header_summary'));
  if(keep.length+filters.length>100)return view;
  return {...view,table_filters:[...keep,...filters.map(filter=>({...filter,source:'header_summary' as const}))]};
}
export function tableFilterValue(filter:TableFilter):string {
  return filter.operator==='in'||filter.operator==='not_in'?(filter.values||[]).join(', '):filter.value;
}
