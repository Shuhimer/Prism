import {catalogPopupPosition} from './catalogPopupPosition';
import {catalogOptions,selectOptions,optionWindow,type SearchOption} from './selectOptions';
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { t, tr } from '../../i18n';
import './searchSelect.css';

type Option = SearchOption;
export function SearchSelect({label,value,onChange,options,empty,disabled,required=false,presentation='list'}:{label:string;value:string;onChange:(value:string)=>void;options:Option[];empty:string;disabled:boolean;required?:boolean;presentation?:'list'|'catalog'}) {
  const id=useId(),input=useRef<HTMLInputElement>(null),popup=useRef<HTMLDivElement>(null);
  const [open,setOpen]=useState(false),[query,setQuery]=useState(''),[active,setActive]=useState(0);
  const composing=useRef(false);
  const orderedOptions=useMemo(()=>presentation==='catalog'?catalogOptions(options):options,[options,presentation]);
  const selected=options.find(option=>option.value===value);
  const {matches,choices}=useMemo(()=>selectOptions(orderedOptions,query,empty,open,required),[orderedOptions,query,empty,open,required]);
  const index=Math.min(active,choices.length-1);
  const {start,visible,hasPrevious,hasNext}=optionWindow(choices,index);
  // A native disabled fieldset also disables this input, even without a disabled prop.
  const unavailable=()=>disabled||!!input.current?.matches(':disabled');
  function close(){setOpen(false);setQuery('');}
  function show(){if(!unavailable()){setOpen(true);setQuery('');setActive(Math.max(0,orderedOptions.filter(option=>option.value!=='').findIndex(option=>option.value===value)+(required?0:1)));}}
  function choose(option:Option){if(unavailable()||option.disabledReason||(required&&!option.value))return;onChange(option.value);close();}
  useEffect(()=>{if(open&&unavailable())close();});
  useLayoutEffect(()=>{
    const node=popup.current,anchor=input.current;if(!open||!node||!anchor)return;
    const position=()=>{
      const rect=anchor.getBoundingClientRect();
      if(presentation==='catalog'){
        const visible=window.visualViewport;
        const viewport={left:visible?.offsetLeft||0,top:visible?.offsetTop||0,right:(visible?.offsetLeft||0)+(visible?.width||innerWidth),bottom:(visible?.offsetTop||0)+(visible?.height||innerHeight)};
        const dialog=anchor.closest('.settings-dialog[role="dialog"]')?.getBoundingClientRect();
        const initial=catalogPopupPosition(rect,viewport,dialog);
        node.style.width=`${initial.width}px`;
        const placement=catalogPopupPosition(rect,viewport,dialog,Math.min(440,node.scrollHeight||440));
        node.style.left=`${placement.left}px`;
        node.style.top=`${placement.top}px`;
        node.style.bottom='auto';
        node.style.maxHeight=`${placement.maxHeight}px`;
        return;
      }
      const below=innerHeight-rect.bottom-8,above=rect.top-8;
      const upward=below<200&&above>below;
      node.style.left=`${Math.max(8,Math.min(rect.left,innerWidth-rect.width-8))}px`;
      node.style.width=`${Math.min(rect.width,innerWidth-16)}px`;
      node.style.maxHeight=`${Math.max(60,Math.min(320,upward?above:below))}px`;
      node.style.top=upward?'auto':`${rect.bottom+4}px`;
      node.style.bottom=upward?`${innerHeight-rect.top+4}px`:'auto';
    };
    node.showPopover?.();
    position();
    const dismiss=(event:Event)=>{if(event.target instanceof Node&&(node.contains(event.target)||anchor.parentElement?.contains(event.target)))return;close();};
    document.addEventListener('pointerdown',dismiss,true);
    document.addEventListener('scroll',position,true);
    window.addEventListener('resize',position);
    if(presentation==='catalog'){window.visualViewport?.addEventListener('resize',position);window.visualViewport?.addEventListener('scroll',position);}
    return()=>{if(node.matches(':popover-open'))node.hidePopover();document.removeEventListener('pointerdown',dismiss,true);document.removeEventListener('scroll',position,true);window.removeEventListener('resize',position);window.visualViewport?.removeEventListener('resize',position);window.visualViewport?.removeEventListener('scroll',position);};
  },[open,presentation]);
  useEffect(()=>{
    const node=popup.current,option=document.getElementById(`${id}-option-${index}`);
    if(!open||!node||!option)return;
    if(option.offsetTop<node.scrollTop)node.scrollTop=option.offsetTop;
    else if(option.offsetTop+option.offsetHeight>node.scrollTop+node.clientHeight)node.scrollTop=option.offsetTop+option.offsetHeight-node.clientHeight;
  },[index,open,query,id]);
  function renderOption(option:Option,i:number){return <div role="option" id={`${id}-option-${i}`} key={option.value} data-value={option.value} aria-selected={option.value===value} aria-posinset={i+1} aria-setsize={choices.length} aria-disabled={!!option.disabledReason||undefined} aria-describedby={option.disabledReason?`${id}-reason-${i}`:undefined} className={i===index?'highlighted':''} onMouseMove={()=>setActive(i)} onClick={()=>choose(option)} title={option.disabledReason||option.label}>{option.leadingIcon?<span className="search-select-option-label"><span className="search-select-option-icon" aria-hidden="true">{option.leadingIcon}</span><span>{option.label}</span></span>:<span>{option.label}</span>}{option.disabledReason&&<small id={`${id}-reason-${i}`} className={i===index?'search-option-reason':'search-option-reason inactive'}>{option.disabledReason}</small>}</div>;}
  return <div className="field select-field search-select">
    <label htmlFor={id}>{label}</label>
    <div className={`search-select-input ${!open&&selected?.leadingIcon?'has-leading-icon':''}`}>{!open&&selected?.leadingIcon&&<span className="search-select-leading-icon" aria-hidden="true">{selected.leadingIcon}</span>}<input id={id} ref={input} role="combobox" data-value={value} aria-label={label} aria-expanded={open} aria-controls={`${id}-list`} aria-autocomplete="list" aria-required={required||undefined} aria-activedescendant={open&&index>=0?`${id}-option-${index}`:undefined} aria-invalid={!!selected?.disabledReason||undefined} aria-describedby={selected?.disabledReason?`${id}-selected-reason`:undefined} autoComplete="off" disabled={disabled} value={open?query:selected?.label||''} placeholder={open?t('컬럼·항목 이름 검색'):empty}
      onFocus={show} onClick={()=>{if(!open)show();}} onBlur={close}
      onCompositionStart={()=>{composing.current=true;}} onCompositionEnd={()=>{composing.current=false;}}
      onChange={event=>{setOpen(true);setQuery(event.target.value);setActive(0);}}
      onKeyDownCapture={event=>{
        if(composing.current||event.nativeEvent.isComposing||event.keyCode===229)return;
        if(event.key==='Escape'&&open){event.preventDefault();event.stopPropagation();close();return;}
        if(event.key==='Tab'){close();return;}
        if(event.key==='ArrowDown'||event.key==='ArrowUp'){
          event.preventDefault();if(!open){show();return;}
          setActive(previous=>Math.max(0,Math.min(choices.length-1,previous+(event.key==='ArrowDown'?1:-1))));
        }
        if(event.key==='Enter'){event.preventDefault();if(!open)show();else if(index>=0)choose(choices[index]);}
      }}/><ChevronDown size={15} aria-hidden="true"/></div>
    {selected?.disabledReason&&<small id={`${id}-selected-reason`} className="small-note">{selected.disabledReason}</small>}
    {open&&<div ref={popup} popover="manual" className={`search-select-popup ${presentation==='catalog'?'search-select-catalog':''}`} onMouseDown={event=>event.preventDefault()}>
      {hasPrevious&&<button type="button" className="text-button" onClick={()=>setActive(Math.max(0,start-1))}>{t('Previous columns')}</button>}
      <div id={`${id}-list`} role="listbox" aria-label={tr`${label} 선택 목록`}>{presentation==='catalog'?[...new Set(visible.map(option=>option.group||''))].map((group,groupIndex)=><div role="group" aria-labelledby={`${id}-group-${groupIndex}`} key={group} className="search-select-catalog-group"><div id={`${id}-group-${groupIndex}`} role="presentation" className="search-select-group-heading">{group}</div><div className="search-select-catalog-options">{visible.map((option,i)=>(option.group||'')===group?renderOption(option,start+i):null)}</div></div>):visible.map((option,i)=>renderOption(option,start+i))}</div>
      {hasNext&&<button type="button" className="text-button" onClick={()=>setActive(start+visible.length)}>{t('Next columns')}</button>}
      {!choices.length&&<p role="status">{t('검색 결과 없음')}</p>}
      <div className="search-select-status" role="status">{tr`${matches.length}개 검색 결과`}</div>
    </div>}
  </div>;
}
