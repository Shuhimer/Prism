import {selectOptions,type SearchOption} from './selectOptions';
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { t, tr } from '../../i18n';
import './searchSelect.css';

type Option = SearchOption;
export function SearchSelect({label,value,onChange,options,empty,disabled}:{label:string;value:string;onChange:(value:string)=>void;options:Option[];empty:string;disabled:boolean}) {
  const id=useId(),input=useRef<HTMLInputElement>(null),popup=useRef<HTMLDivElement>(null);
  const [open,setOpen]=useState(false),[query,setQuery]=useState(''),[active,setActive]=useState(0);
  const composing=useRef(false);
  const selected=options.find(option=>option.value===value);
  const {matches,choices}=useMemo(()=>selectOptions(options,query,empty,open),[options,query,empty,open]);
  const index=Math.min(active,choices.length-1);
  // A native disabled fieldset also disables this input, even without a disabled prop.
  const unavailable=()=>disabled||!!input.current?.matches(':disabled');
  function close(){setOpen(false);setQuery('');}
  function show(){if(!unavailable()){setOpen(true);setQuery('');setActive(Math.max(0,options.filter(option=>option.value!=='').findIndex(option=>option.value===value)+1));}}
  function choose(option:Option){if(unavailable()||option.disabledReason)return;onChange(option.value);close();}
  useEffect(()=>{if(open&&unavailable())close();});
  useLayoutEffect(()=>{
    const node=popup.current,anchor=input.current;if(!open||!node||!anchor)return;
    const position=()=>{
      const rect=anchor.getBoundingClientRect(),below=innerHeight-rect.bottom-8,above=rect.top-8;
      const upward=below<200&&above>below;
      node.style.left=`${Math.max(8,Math.min(rect.left,innerWidth-rect.width-8))}px`;
      node.style.width=`${Math.min(rect.width,innerWidth-16)}px`;
      node.style.maxHeight=`${Math.max(60,Math.min(320,upward?above:below))}px`;
      node.style.top=upward?'auto':`${rect.bottom+4}px`;
      node.style.bottom=upward?`${innerHeight-rect.top+4}px`:'auto';
    };
    position();
    node.showPopover?.();
    const dismiss=(event:Event)=>{if(event.target instanceof Node&&(node.contains(event.target)||anchor.parentElement?.contains(event.target)))return;close();};
    document.addEventListener('pointerdown',dismiss,true);
    document.addEventListener('scroll',position,true);
    window.addEventListener('resize',position);
    return()=>{if(node.matches(':popover-open'))node.hidePopover();document.removeEventListener('pointerdown',dismiss,true);document.removeEventListener('scroll',position,true);window.removeEventListener('resize',position);};
  },[open]);
  useEffect(()=>{
    const node=popup.current,option=document.getElementById(`${id}-option-${index}`);
    if(!open||!node||!option)return;
    if(option.offsetTop<node.scrollTop)node.scrollTop=option.offsetTop;
    else if(option.offsetTop+option.offsetHeight>node.scrollTop+node.clientHeight)node.scrollTop=option.offsetTop+option.offsetHeight-node.clientHeight;
  },[index,open,query,id]);
  return <div className="field select-field search-select">
    <label htmlFor={id}>{label}</label>
    <div className="search-select-input"><input id={id} ref={input} role="combobox" data-value={value} aria-label={label} aria-expanded={open} aria-controls={`${id}-list`} aria-autocomplete="list" aria-activedescendant={open&&index>=0?`${id}-option-${index}`:undefined} aria-invalid={!!selected?.disabledReason||undefined} aria-describedby={selected?.disabledReason?`${id}-selected-reason`:undefined} autoComplete="off" disabled={disabled} value={open?query:selected?.label||''} placeholder={open?t('컬럼·항목 이름 검색'):empty}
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
    {open&&<div ref={popup} id={`${id}-list`} popover="manual" role="listbox" aria-label={tr`${label} 선택 목록`} className="search-select-popup" onMouseDown={event=>event.preventDefault()}>
      {choices.map((option,i)=><div role="option" id={`${id}-option-${i}`} key={option.value} data-value={option.value} aria-selected={option.value===value} aria-disabled={!!option.disabledReason||undefined} aria-describedby={option.disabledReason?`${id}-reason-${i}`:undefined} className={i===index?'highlighted':''} onMouseMove={()=>setActive(i)} onClick={()=>choose(option)} title={option.disabledReason||option.label}><span>{option.label}</span>{option.disabledReason&&<small id={`${id}-reason-${i}`} className={i===index?'search-option-reason':'search-option-reason inactive'}>{option.disabledReason}</small>}</div>)}
      {!choices.length&&<p role="status">{t('검색 결과 없음')}</p>}
      <div className="search-select-status" role="status">{tr`${matches.length}개 검색 결과`}</div>
    </div>}
  </div>;
}
