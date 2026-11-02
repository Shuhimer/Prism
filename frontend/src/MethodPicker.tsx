import { useRef, useState, type ComponentType } from 'react';
import { Check, ChevronDown, Search } from 'lucide-react';
import './picker.css';

export type PickerItem = { id: string; label: string; description: string; category: string; icon: ComponentType<{ size?: number }> };
export function MethodPicker({ title, items, value, disabled = false, onChange }: { title: string; items: PickerItem[]; value: string; disabled?: boolean; onChange: (id: string) => void }) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('전체');
  const details = useRef<HTMLDetailsElement>(null);
  const summary = useRef<HTMLElement>(null);
  const selected = items.find(item => item.id === value);
  const categories = ['전체', ...new Set(items.map(item => item.category))];
  const effectiveCategory = categories.includes(category) ? category : '전체';
  const normalized = query.trim().toLocaleLowerCase();
  const filtered = items.filter(item => (effectiveCategory === '전체' || item.category === effectiveCategory) && `${item.label} ${item.description} ${item.id}`.toLocaleLowerCase().includes(normalized));
  return <details className="method-picker" ref={details}>
    <summary ref={summary}><span className="picker-selected">{selected && <selected.icon size={22} />}<span><small>{title} · {selected?.category || '선택'}</small><strong>{selected?.label || '방법 선택'}</strong><span>{selected?.description}</span></span></span><span className="picker-change">변경 <ChevronDown size={16} /></span></summary>
    <div className="picker-body"><div className="picker-controls"><label><span>{title} 검색</span><span className="picker-search"><Search size={16} /><input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="이름 또는 분석 목적 검색" /></span></label><label><span>목적별 분류</span><select value={effectiveCategory} onChange={event => setCategory(event.target.value)}>{categories.map(name => <option key={name}>{name}</option>)}</select></label></div>
      <div className="picker-result"><span role="status">{filtered.length}개 방법</span>{(query || effectiveCategory !== '전체') && <button type="button" className="text-button" onClick={() => { setQuery(''); setCategory('전체'); }}>검색·분류 초기화</button>}</div>
      {filtered.length === 0 ? <p className="picker-empty">조건에 맞는 방법이 없습니다. 검색어 또는 분류를 변경해 주세요.</p> : <div className="picker-options">{categories.filter(name => name !== '전체').map(name => {
        const group = filtered.filter(item => item.category === name);
        return group.length > 0 && <section key={name}><h3>{name}</h3><div className="picker-grid">{group.map(item => <button type="button" key={item.id} disabled={disabled} aria-pressed={value === item.id} onClick={() => { onChange(item.id); if (details.current) details.current.open = false; summary.current?.focus(); }}><item.icon size={19} /><span><strong>{item.label}</strong><small>{item.description}</small></span>{value === item.id && <Check size={16} />}</button>)}</div></section>;
      })}</div>}
    </div>
  </details>;
}
