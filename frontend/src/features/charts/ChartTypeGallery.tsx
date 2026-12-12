import {useEffect,useId,useRef,useState,type KeyboardEvent,type RefObject} from 'react';
import {Check,ChevronDown,Search} from 'lucide-react';
import {t} from '../../i18n';
import type {PickerItem} from '../../MethodPicker';
import type {ChartKind} from '../../types';
import {ChartThumbnail} from './ChartThumbnail';
import './chartGallery.css';

const representativeKinds=['bar','line','scatter'];

type Props = {
  id:string;
  sectionRef:RefObject<HTMLElement|null>;
  items:PickerItem[];
  value:string;
  onChange:(id:string)=>void;
  availability?:Record<string,string[]>;
};

// Move focus without requesting another chart until the user chooses it.
function moveTypeFocus(event:KeyboardEvent<HTMLDivElement>) {
  const grid=event.currentTarget;
  const buttons=Array.from(grid.querySelectorAll('button'));
  const index=buttons.indexOf(event.target as HTMLButtonElement);
  if(index<0||event.altKey||event.ctrlKey||event.metaKey)return;
  const rtl=getComputedStyle(grid).direction==='rtl';
  let next=index;
  switch(event.key){
    case 'Home': next=0; break;
    case 'End': next=buttons.length-1; break;
    case 'ArrowLeft': next+=rtl?1:-1; break;
    case 'ArrowRight': next+=rtl?-1:1; break;
    case 'ArrowUp':
    case 'ArrowDown': {
      const rowWidth=buttons.findIndex(button=>button.offsetTop!==buttons[0].offsetTop);
      if(rowWidth>0)next+=event.key==='ArrowDown'?rowWidth:-rowWidth;
      break;
    }
    default:return;
  }
  event.preventDefault();
  buttons[Math.max(0,Math.min(next,buttons.length-1))].focus();
}

export function ChartTypeGallery({items,value,onChange,availability={},id,sectionRef}:Props){
  const catalogId=useId();
  const [open,setOpen]=useState(false);
  const catalogButton=useRef<HTMLButtonElement>(null),search=useRef<HTMLInputElement>(null);
  const trigger=useRef<HTMLElement|null>(null);
  const [query,setQuery]=useState('');
  const [category,setCategory]=useState<string|null>(null);
  const [compatibleOnly,setCompatibleOnly]=useState(false);
  const [focusedId,setFocusedId]=useState<string|null>(null);
  const categories=[...new Set(items.map(item=>item.category))];
  const effective=category&&categories.includes(category)?category:null;
  const term=query.trim().toLocaleLowerCase();
  const compatibleCount=items.filter(item=>!availability[item.id]?.length).length;
  const filtered=items.filter(item=>{
    const words=[item.label,item.id,item.category,item.description,item.keywords].join(' ').toLocaleLowerCase();
    return (!compatibleOnly||!availability[item.id]?.length)&&(!effective||item.category===effective)&&words.includes(term);
  });
  const selected=items.find(item=>item.id===value);
  const focusable=filtered.find(item=>item.id===focusedId)||filtered.find(item=>item.id===value)||filtered[0];
  const hasFilters=!!(term||effective||compatibleOnly);
  const representatives=representativeKinds.flatMap(kind=>items.find(item=>item.id===kind)||[]);
  function openCatalog(origin:HTMLElement|null){
    if(!open){trigger.current=origin;setOpen(true);}
  }
  function closeCatalog(){
    setOpen(false);
    setQuery('');
    setCategory(null);
    setCompatibleOnly(false);
    setFocusedId(null);
    (trigger.current||catalogButton.current)?.focus({preventScroll:true});
  }
  useEffect(()=>{
    const section=sectionRef.current;
    if(!section||!open)return;
    function dismiss(event:globalThis.KeyboardEvent){
      if(event.key==='Escape'){
        event.preventDefault();
        event.stopPropagation();
        closeCatalog();
      }
    }
    section.addEventListener('keydown',dismiss);
    return()=>section.removeEventListener('keydown',dismiss);
  },[open,sectionRef]);
  function choose(item:PickerItem){
    if(availability[item.id]?.length)return;
    onChange(item.id);
    if(open)closeCatalog();
  }
  function itemDescription(item:PickerItem){
    return [item.label+'.',item.description,...(availability[item.id]||[]).map(t)].join(' ');
  }
  return <section id={id} ref={sectionRef} tabIndex={-1} className="chart-gallery panel" aria-label={t('차트 유형')}>
    <div className="chart-gallery-bar">
      <div className="chart-gallery-heading"><h2>{t('차트 유형')}</h2>{selected&&<span aria-live="polite" title={itemDescription(selected)}>{selected.label}</span>}</div>
      <div className="chart-gallery-shortcuts" role="toolbar" aria-label={t('차트 유형')} onKeyDown={moveTypeFocus}>
        {representatives.map(item=><button type="button" className="button" data-chart-kind={item.id} key={item.id} aria-label={itemDescription(item)} title={itemDescription(item)}
          aria-disabled={!!availability[item.id]?.length} aria-pressed={item.id===value} onClick={()=>choose(item)}>{item.label}</button>)}
      </div>
      <button type="button" ref={catalogButton} className="button chart-gallery-disclosure" aria-expanded={open} aria-controls={catalogId}
        onClick={event=>open?closeCatalog():openCatalog(event.currentTarget)}>{t('모든 유형')}<ChevronDown size={14} aria-hidden="true"/></button>
    <label className="chart-gallery-search">
      <Search size={14} aria-hidden="true"/>
      <input ref={search} type="search" aria-label={t('Search chart types')} aria-controls={catalogId} placeholder={t('Search chart types')} value={query}
        onClick={()=>openCatalog(search.current)} onChange={event=>{openCatalog(search.current);setQuery(event.target.value);}}/>
    </label>
    </div>
    <div id={catalogId} className="chart-gallery-catalog" hidden={!open}>
    <div className="chart-gallery-categories" role="group" aria-label={t('목적별 분류')}>
      <button type="button" aria-pressed={!effective} onClick={()=>setCategory(null)}>{t('전체')}</button>
      {categories.map(name=><button type="button" key={name} aria-pressed={effective===name} onClick={()=>setCategory(name)}>{name}</button>)}
    </div>
    <div className="chart-gallery-filter">
      <label><input type="checkbox" checked={compatibleOnly} onChange={event=>setCompatibleOnly(event.target.checked)}/>{t('Compatible columns only')} <span>{compatibleCount}/{items.length}</span></label>
      {hasFilters&&<small role="status">{t('Matching chart types')}: {filtered.length}/{items.length}</small>}
    </div>
    <div className="chart-gallery-grid" role="toolbar" aria-label={t('차트 유형')} onKeyDown={moveTypeFocus} onBlur={event=>{if(!event.currentTarget.contains(event.relatedTarget))setFocusedId(null);}}>
      {open&&filtered.map(item=>{
        const reasons=availability[item.id]||[];
        return <button type="button" key={item.id} data-chart-kind={item.id} tabIndex={item.id===focusable?.id?0:-1}
          aria-disabled={!!reasons.length} aria-pressed={item.id===value} title={itemDescription(item)}
          aria-label={itemDescription(item)} onFocus={()=>setFocusedId(item.id)} onClick={()=>choose(item)}>
          <ChartThumbnail kind={item.id as ChartKind}/><span>{item.label}</span>
          {item.id===value&&<Check className="chart-gallery-check" size={14} aria-hidden="true"/>}
        </button>;
      })}
    </div>
    {compatibleOnly&&<p className="small-note">{t('Column compatibility checks types only. Confirm data roles and values in data mapping.')}</p>}
    {!filtered.length&&<p role="status">{t('No matching chart types.')}</p>}
    {hasFilters&&<button type="button" className="text-button" onClick={()=>{setQuery('');setCategory(null);setCompatibleOnly(false);}}>{t('검색·분류 초기화')}</button>}
    <p className="small-note" data-chart-purpose role="note">{selected?.description}</p>
    </div>
  </section>;
}
