import { SearchSelect } from './features/inputs/SearchSelect';
import { sourceLabel, t } from './i18n';
import { useId, type ReactNode } from 'react';
import { Database, LoaderCircle } from 'lucide-react';
export { VirtualTable as Table } from './features/tables/VirtualTable';
export type { TableViewport, TableProps } from './features/tables/VirtualTable';
export function SelectField({ label, value, onChange, options, empty = t("선택해 주세요"), disabled = false, searchable }: { label: string; value: string; onChange: (value: string) => void; options: { value: string; label: string }[]; empty?: string; disabled?: boolean; searchable?: boolean }) {
  const showSearch = searchable ?? (/컬럼|열|축|변수|그룹|크기|키/.test(sourceLabel(label)) || options.length > 12);
  const id=useId();
  if(showSearch)return <SearchSelect label={label} value={value} onChange={onChange} options={options} empty={empty} disabled={disabled}/>;
  return <div className="field select-field"><label htmlFor={id}>{label}</label><select id={id} aria-label={label} value={value} onChange={event=>onChange(event.target.value)} disabled={disabled}><option value="">{empty}</option>{options.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}</select></div>;
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) { return <div className="empty"><div className="empty-icon"><Database size={28} /></div><h3>{title}</h3><p>{children}</p></div>; }
export function Loading({ text = t("데이터를 준비하고 있습니다…") }: { text?: string }) { return <div className="loading"><LoaderCircle className="spin" size={22} /><span>{text}</span></div>; }
