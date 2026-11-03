import { sourceLabel, t, tr, tx } from './i18n';
import { useState, type ReactNode } from 'react';
import { Database, LoaderCircle } from 'lucide-react';
export { VirtualTable as Table } from './VirtualTable';
export type { TableViewport, TableProps } from './VirtualTable';
export function SelectField({ label, value, onChange, options, empty = t("선택해 주세요"), disabled = false, searchable }: { label: string; value: string; onChange: (value: string) => void; options: { value: string; label: string }[]; empty?: string; disabled?: boolean; searchable?: boolean }) {
  const [query, setQuery] = useState('');
  const showSearch = searchable ?? (/컬럼|열|축|변수|그룹|크기|키/.test(sourceLabel(label)) || options.length > 12);
  const filtered = options.filter(item => !showSearch || `${item.label} ${item.value}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  const selected = options.find(item => item.value === value);
  const pinned = selected && !filtered.some(item => item.value === value);
  return <div className="field">{showSearch && <label className="column-search"><span>{tx("{0} 검색",[label])}</span><input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder={t("컬럼·항목 이름 검색")} disabled={disabled} /></label>}<label className="field"><span>{label}</span><select aria-label={label} value={value} onChange={event => { onChange(event.target.value); setQuery(''); }} disabled={disabled}><option value="">{empty}</option>{pinned && <optgroup label={t("현재 선택")}><option value={selected.value}>{selected.label}</option></optgroup>}{filtered.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>{showSearch && query && <small role="status">{filtered.length ? tr`${filtered.length}개 검색 결과` : t("검색 결과 없음")}{pinned ? t(" · 현재 선택 유지") : ''}</small>}</div>;
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) { return <div className="empty"><div className="empty-icon"><Database size={28} /></div><h3>{title}</h3><p>{children}</p></div>; }
export function Loading({ text = t("데이터를 준비하고 있습니다…") }: { text?: string }) { return <div className="loading"><LoaderCircle className="spin" size={22} /><span>{text}</span></div>; }
