import type { ReactNode } from 'react';
import { Database, LoaderCircle } from 'lucide-react';
import { number } from './api';
import type { Cell } from './types';
export function SelectField({ label, value, onChange, options, empty = '선택해 주세요', disabled = false }: { label: string; value: string; onChange: (value: string) => void; options: { value: string; label: string }[]; empty?: string; disabled?: boolean }) {
  return <label className="field"><span>{label}</span><select aria-label={label} value={value} onChange={event => onChange(event.target.value)} disabled={disabled}><option value="">{empty}</option>{options.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>;
}
export function Table({ columns, rows }: { columns: string[]; rows: Record<string, Cell>[] }) {
  return <div className="table-scroll"><table><thead><tr><th className="row-index">#</th>{columns.map(col => <th key={col}>{col}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={index}><td className="row-index">{index + 1}</td>{columns.map(col => <td key={col} title={String(row[col] ?? '')}>{number(row[col])}</td>)}</tr>)}</tbody></table></div>;
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) { return <div className="empty"><div className="empty-icon"><Database size={28} /></div><h3>{title}</h3><p>{children}</p></div>; }
export function Loading({ text = '데이터를 준비하고 있습니다…' }: { text?: string }) { return <div className="loading"><LoaderCircle className="spin" size={22} /><span>{text}</span></div>; }
