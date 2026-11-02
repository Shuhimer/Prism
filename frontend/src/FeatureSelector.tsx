import { useState } from 'react';
export function FeatureSelector({ label, options, value, onChange, limit, disabled = false }: { label: string; options: string[]; value: string[]; onChange: (value: string[]) => void; limit: number; disabled?: boolean }) {
  const [query, setQuery] = useState('');
  const [selectedOnly, setSelectedOnly] = useState(false);
  const filtered = options.filter(name => name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()) && (!selectedOnly || value.includes(name)));
  return <div className="feature-selector"><label className="field"><span>{label} 검색</span><input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="컬럼 이름으로 검색" disabled={disabled} /></label><div className="feature-toolbar"><span role="status">검색 {filtered.length} / 전체 {options.length} · 선택 {value.length}/{limit}</span><label><input type="checkbox" checked={selectedOnly} onChange={event => setSelectedOnly(event.target.checked)} />선택만 보기</label></div>
    {value.length > 0 && <div className="feature-chips" aria-label={`${label} 선택 목록`}>{value.map(name => <button type="button" disabled={disabled} key={name} onClick={() => onChange(value.filter(item => item !== name))} aria-label={`${name} 선택 해제`}>{name} ×</button>)}</div>}
    <div className="feature-list" role="group" aria-label={label}>{filtered.map(name => <label key={name}><input type="checkbox" checked={value.includes(name)} disabled={disabled || (value.length >= limit && !value.includes(name))} onChange={event => onChange(event.target.checked ? [...value, name] : value.filter(item => item !== name))} /><span title={name}>{name}</span></label>)}</div>
    {!filtered.length && <p className="small-note">조건에 맞는 컬럼이 없습니다.</p>}{(query || selectedOnly) && <button type="button" className="text-button" onClick={() => { setQuery(''); setSelectedOnly(false); }}>검색·보기 초기화</button>}
  </div>;
}
