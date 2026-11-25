import './features/inputs/featureSelector.css';
import { t, tr, tx } from './i18n';
import { type ReactNode, useId, useRef, useState } from 'react';
import { CheckCheck, ChevronLeft, ChevronRight, Filter, Search, X } from 'lucide-react';
import { addFeatures, removeFeatures } from './features/inputs/featureSelection';
import {HelpTip} from './features/inputs/HelpTip';

const PAGE_SIZE = 8;
export function FeatureSelector({ label, options, value, onChange, limit, disabled = false, recommendationControl, unavailable = {} }: {
  label: string; options: string[]; value: string[]; onChange: (value: string[]) => void; limit: number; disabled?: boolean;
  recommendationControl?: ReactNode; unavailable?: Record<string,string>;
}) {
  const search = useRef<HTMLInputElement>(null);
  const id=useId();
  const [query, setQuery] = useState('');
  const [selectedOnly, setSelectedOnly] = useState(false);
  const [page, setPage] = useState(0);
  const [notice, setNotice] = useState(false);
  const selected = new Set(value);
  const unavailableReason = (name:string) => Object.hasOwn(unavailable,name) ? unavailable[name] : undefined;
  const filtered = options.filter(name => name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()) && (!selectedOnly || selected.has(name)));
  const candidates = filtered.filter(name => !unavailableReason(name));
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pages - 1);
  const visible = filtered.slice(currentPage * PAGE_SIZE, (currentPage + 1) * PAGE_SIZE);
  function update(next:string[]) { setNotice(false); onChange(next); }
  function add(names:string[]) {
    const next = addFeatures(value,names,limit);
    onChange(next);
    setNotice(new Set([...value,...names]).size > limit);
  }
  return <div className="feature-selector">
    <label className="field"><span>{tx("{0} 검색",[label])}</span><div className="feature-search"><Search size={15} aria-hidden="true"/><input ref={search} type="search" value={query} onChange={event => {setQuery(event.target.value);setPage(0);}} placeholder={t("컬럼 이름으로 검색")} disabled={disabled} /></div></label>
    <div className="feature-toolbar"><span role="status">{tx('Selected {0} / {1}',[value.length,limit])}</span><button type="button" className="text-button" aria-pressed={selectedOnly} disabled={disabled} onClick={() => {setSelectedOnly(!selectedOnly);setPage(0);}}><Filter size={13}/>{t("선택만 보기")}</button></div>
    {value.length > 0 && <div className="feature-chips" aria-label={tr`${label} 선택 목록`}>{value.slice(0,3).map(name => <button type="button" disabled={disabled} key={name} onClick={() => update(value.filter(item => item !== name))} aria-label={tr`${name} 선택 해제`} title={name}><span>{name}</span><X size={12} aria-hidden="true"/></button>)}{value.length > 3 && <button type="button" disabled={disabled} onClick={()=>{setSelectedOnly(true);setQuery('');setPage(0);}}>{tx('+{0} more',[value.length-3])}</button>}</div>}
    <div className="feature-bulk" role="group" aria-label={t('Column selection actions')}>
      <button type="button" className="text-button" disabled={disabled || !candidates.some(name=>!selected.has(name)) || value.length>=limit} onClick={()=>add(candidates)}><CheckCheck size={14}/>{t(query.trim()||selectedOnly?'Select matches':'Select all')}</button>
      {query.trim() && <button type="button" className="text-button" disabled={disabled || !filtered.some(name=>selected.has(name))} onClick={()=>update(removeFeatures(value,filtered))}>{t('Exclude matches')}</button>}
      <button type="button" className="text-button" disabled={disabled || !value.length} onClick={()=>update([])}>{t('Clear all')}</button>
    </div>
    {recommendationControl}

    <div className="feature-list" role="group" aria-label={label} tabIndex={disabled?-1:0} onKeyDown={event=>{if(disabled||event.ctrlKey||event.metaKey||event.altKey||event.key===' ')return;if(event.key==='Process'||event.nativeEvent.isComposing){search.current?.focus();return;}if(event.key.length===1){event.preventDefault();setQuery(previous=>previous+event.key);setPage(0);search.current?.focus();}}}>
      {visible.map((name,index) => {const reason=unavailableReason(name),blocked=!!reason&&!selected.has(name),reasonId=`${id}-reason-${index}`;return <div key={name} className="feature-option" data-unavailable={reason?'true':undefined}><label title={reason||name}><input type="checkbox" checked={selected.has(name)} disabled={disabled || (!selected.has(name) && (blocked || value.length>=limit))} aria-describedby={reason?reasonId:undefined} onChange={event => {if(event.target.checked&&reason)return;update(event.target.checked ? addFeatures(value,[name],limit) : value.filter(item => item !== name));}} /><span title={reason||name}>{name}</span></label>{reason&&<span className="feature-option-reason" id={reasonId}>{reason}</span>}{reason&&<HelpTip label={name}>{reason}</HelpTip>}</div>;})}
    </div>
    {!filtered.length && <p className="small-note">{t("조건에 맞는 컬럼이 없습니다.")}</p>}
    <div className="feature-pagination"><span>{tx('{0} columns · {1} / {2}',[filtered.length,currentPage+1,pages])}</span>{pages>1&&<div><button type="button" className="icon-button" aria-label={t('Previous columns')} disabled={disabled||currentPage===0} onClick={()=>setPage(currentPage-1)}><ChevronLeft size={16}/></button><button type="button" className="icon-button" aria-label={t('Next columns')} disabled={disabled||currentPage===pages-1} onClick={()=>setPage(currentPage+1)}><ChevronRight size={16}/></button></div>}</div>
    {(notice || value.length>=limit && options.some(name=>!selected.has(name)&&!unavailableReason(name))) && <p className="small-note" role="status">{tx('Selection limit: {0}. Narrow the search or remove selected columns.',[limit])}</p>}
    {(query || selectedOnly) && <button type="button" className="text-button" disabled={disabled} onClick={() => {setQuery('');setSelectedOnly(false);setPage(0);}}>{t("검색·보기 초기화")}</button>}
  </div>;
}
