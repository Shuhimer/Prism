import { tr } from '../../i18n';
import type { Cell, ChartSelection } from '../../types';

export function cellSelection(column: string, value: Cell, current: ChartSelection | null, multiple: boolean): ChartSelection | null {
  const item = value === null ? null : String(value);
  const condition = current?.conditions[0];
  const previous = condition?.operator === 'in' && condition.column === column ? condition.values || [] : [];
  const values = multiple ? previous.some(old => old === item) ? previous.filter(old => old !== item) : [...previous, item].slice(0, 200) :
    previous.length === 1 && previous[0] === item ? [] : [item];
  return values.length ? { label: `${column}: ${values.length === 1 ? values[0] ?? 'NULL' : tr`${values.length}개 값`}`, conditions: [{ column, operator: 'in', values }] } : null;
}
