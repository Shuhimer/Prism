import { t, tx } from './i18n';
import { useId,useLayoutEffect,useRef,useState, type ComponentType } from 'react';
import { Check, Search } from 'lucide-react';
import {ExplainedButton} from './features/inputs/ExplainedButton';
import {methodPurpose,presentMethods} from './features/analytics/methodPresentation';
import './picker.css';

export type PickerItem = { id: string; label: string; description: string; keywords?:string;resultViews?:string;disabledReason?:string; category: string; icon: ComponentType<{ size?: number }> };
export function MethodPicker({ title, items, value, disabled = false, responsivePreview = false, onChange }: { title: string; items: PickerItem[]; value: string; disabled?: boolean; responsivePreview?: boolean; onChange: (id: string) => void }) {
  const listId=useId();
  const pickerRef=useRef<HTMLElement>(null);
  const [previewLimit,setPreviewLimit]=useState(8);
  useLayoutEffect(()=>{
    const picker=pickerRef.current;
    if(!responsivePreview||!picker)return;
    const observer=new ResizeObserver(entries=>{
      const width=entries[0].contentRect.width;
      setPreviewLimit(width>=1300?Math.floor((width+7)/217)*2:8);
    });
    observer.observe(picker);
    return()=>observer.disconnect();
  },[responsivePreview]);
  const [expanded,setExpanded]=useState(false);
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<string|null>(null);
  const selected = items.find(item => item.id === value);
  const categories = [...new Set(items.map(item => item.category))];
  const effectiveCategory = category && categories.includes(category) ? category : null;
  const purposes=items.map(item=>({...item,purpose:t(methodPurpose(item))}));
  const presentation=presentMethods(purposes.map(item=>({...item,keywords:`${item.keywords||''} ${item.purpose}`})),{value,query,category:effectiveCategory,expanded,previewLimit});
  const filtered=presentation.visible;
  const renderMethod=(item:PickerItem,pinned=false)=><ExplainedButton reason={item.disabledReason} type="button" data-method-id={item.id} key={item.id} disabled={disabled} aria-pressed={value===item.id} title={`${item.label} · ${item.description}`} aria-label={`${t(methodPurpose(item))}. ${item.label}. ${item.description}`} onClick={()=>onChange(item.id)}><item.icon size={19}/><span>{pinned&&<small>{t('Selected method')}</small>}<strong>{t(methodPurpose(item))}</strong><small>{item.label}</small></span>{value===item.id&&<Check size={14}/>}</ExplainedButton>;
  const optionsRef=useRef<HTMLDivElement>(null);
  const visibleIds=filtered.map(item=>item.id).join('\0');
  useLayoutEffect(()=>{
    const list=optionsRef.current,choice=list?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if(!list||!choice)return;
    const reveal=()=>{
      const bounds=list.getBoundingClientRect(),selected=choice.getBoundingClientRect();
      if(selected.top<bounds.top||selected.bottom>bounds.bottom)list.scrollTop+=selected.top-bounds.top-(list.clientHeight-selected.height)/2;
    };
    reveal();
    const observer=new ResizeObserver(reveal);observer.observe(list);observer.observe(choice);
    return()=>observer.disconnect();
  },[value,visibleIds]);
  return <section ref={pickerRef} className="method-picker method-picker-direct" aria-label={title}>
    <header className="picker-heading"><span className="picker-selected">{selected && <selected.icon size={20} />}<span><small>{title}</small><strong>{selected?.label || t('방법 선택')}</strong></span></span>
      <label className="picker-search"><Search size={16} aria-hidden="true"/><input type="search" aria-label={`${title} ${t('검색')}`} value={query} onChange={event=>setQuery(event.target.value)} placeholder={t('이름 또는 분석 목적 검색')}/></label>
    </header>
    {categories.length>1&&<div className="picker-categories" role="group" aria-label={t('목적별 분류')}>
      <button type="button" aria-pressed={!effectiveCategory} onClick={()=>setCategory(null)}>{t('전체')}</button>
      {categories.map(name=><button type="button" key={name} aria-pressed={effectiveCategory===name} onClick={()=>setCategory(name)}>{name}</button>)}
    </div>}
    <div className="picker-result"><span role="status">{presentation.searching?tx('{0}개 방법',[presentation.matches.length]):expanded?tx('All methods ({0})',[items.length]):t(previewLimit>8?'Available analysis methods':'Common methods')}</span>{(query||effectiveCategory)&&<button type="button" className="text-button" onClick={()=>{setQuery('');setCategory(null);}}>{t('검색·분류 초기화')}</button>}</div>
    {presentation.pinned&&<div className="picker-grid picker-pinned">{renderMethod(presentation.pinned,true)}</div>}
    {!filtered.length?<p className="picker-empty">{t('조건에 맞는 방법이 없습니다. 검색어 또는 분류를 변경해 주세요.')}</p>:<div id={listId} ref={optionsRef} className={`picker-options ${expanded||presentation.searching?'picker-options-expanded':'picker-options-common'}`} role="region" aria-label={t("Available analysis methods")} tabIndex={0}><div className="picker-grid">{filtered.map(item=>renderMethod(item))}</div></div>}
    {presentation.hasMore&&!presentation.searching&&<button type="button" className="picker-expand" aria-expanded={expanded} aria-controls={listId} onClick={()=>setExpanded(current=>!current)}>{expanded?t('Show common methods'):tx('All methods ({0})',[items.length])}</button>}
    {selected&&<p className="picker-description">{selected.description}</p>}{selected?.disabledReason&&<p className="picker-description" role="status" data-method-unavailable>{selected.disabledReason}</p>}{selected?.resultViews&&<small data-method-result-views>{selected.resultViews}</small>}
  </section>;
}
