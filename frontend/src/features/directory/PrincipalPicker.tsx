import {useEffect, useId, useRef, useState, type ReactNode} from 'react';
import {ArrowLeft, Building2, ChevronDown, ChevronRight, Search, UserRound} from 'lucide-react';
import {api, post} from '../../api';
import {t} from '../../i18n';
import './directory.css';

type Purpose = 'share' | 'transfer';
type Unit = {id:string; name:string};
type Person = {subject:string; display_name:string; unit_name?:string | null};
type Page<T> = {items:T[]; next_cursor:string | null};

export function personLabel(person:Person) {
  return [...new Set([person.display_name, person.unit_name, person.subject].filter(Boolean))].join(' · ');
}

/** IDs remain readable when a provider is offline or a person is no longer listed. */
export function useDirectoryLabels(boardId:string, subjects:string[]) {
  const key=JSON.stringify([boardId, [...new Set(subjects)]]);
  const [labels,setLabels]=useState<{key:string; values:Map<string,string>}>();
  useEffect(()=>{
    const controller=new AbortController();
    const [board,ids]:[string,string[]]=JSON.parse(key);
    async function resolve(){
      const values=new Map<string,string>();
      for(let i=0;i<ids.length;i+=100){
        const result=await api<Page<Person>>('/directory/resolve',{
          ...post({purpose:'share',board_id:board,subjects:ids.slice(i,i+100)}),signal:controller.signal,
        });
        for(const person of result.items)values.set(person.subject,personLabel(person));
      }
      if(!controller.signal.aborted)setLabels({key,values});
    }
    if(ids.length)void resolve().catch(()=>{/* Keep stable account IDs available. */});
    return ()=>controller.abort();
  },[key]);
  return (subject:string)=>labels?.key===key?labels.values.get(subject)||subject:subject;
}

function DirectoryResults<T>({url,moreLabel,render,emptyLabel,onNavigate}:{
  url:string; moreLabel:string; render:(item:T)=>ReactNode; emptyLabel?:string; onNavigate:()=>void;
}) {
  const [cursors,setCursors]=useState(['']);
  const cursor=cursors[cursors.length-1];
  const [page,setPage]=useState<Page<T>>();
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    const timer=setTimeout(()=>{
      api<Page<T>>(url+(cursor?'&cursor='+encodeURIComponent(cursor):''),{signal:controller.signal})
        .then(value=>{if(!controller.signal.aborted)setPage(value);})
        .catch(e=>{if(!controller.signal.aborted)setError(e.message||t('Request failed.'));});
    },180);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[url,cursor,retry]);
  function navigate(next:string[]){
    onNavigate();setPage(undefined);setError('');setCursors(next);
  }
  if(error)return <p className="small-note" role="status">{error} <button type="button" className="text-button" onClick={()=>{setError('');setRetry(v=>v+1);}}>{t('다시 시도')}</button></p>;
  if(!page)return emptyLabel?<p className="small-note" role="status">{t('Working…')}</p>:null;
  if(!page.items.length&&!page.next_cursor&&cursors.length===1)
    return emptyLabel?<p className="small-note" role="status">{emptyLabel}</p>:null;
  return <div className="principal-result-page">
    <ul>{page.items.map(render)}</ul>
    {(cursors.length>1||page.next_cursor)&&<div className="principal-pages">
      {cursors.length>1&&<button type="button" className="text-button" onClick={()=>navigate(cursors.slice(0,-1))}>{t('Previous page')}</button>}
      {page.next_cursor&&<button type="button" className="text-button" onClick={()=>navigate([...cursors,page.next_cursor!])}>{moreLabel}</button>}
    </div>}
  </div>;
}

export function PrincipalPicker({purpose,boardId,label,value,onChange,disabled=false}:{
  purpose:Purpose; boardId:string; label:string; value:string; onChange:(subject:string)=>void; disabled?:boolean;
}) {
  const [open,setOpen]=useState(false),[manual,setManual]=useState(false);
  const [query,setQuery]=useState(''),[path,setPath]=useState<Unit[]>([]);
  const [selected,setSelected]=useState<Person>();
  const container=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null),input=useRef<HTMLInputElement>(null);
  const id=useId();
  const unit=path.at(-1);
  const params=new URLSearchParams({purpose,board_id:boardId});
  const unitsUrl='/directory/units?'+params+(unit?'&parent_id='+encodeURIComponent(unit.id):'');
  const peopleUrl='/directory/people?'+params+(unit?'&unit_id='+encodeURIComponent(unit.id):'')+(query.trim()?'&q='+encodeURIComponent(query.trim()):'');
  useEffect(()=>{
    if(!open)return;
    input.current?.focus();
    function outside(event:PointerEvent){
      if(event.target instanceof Node&&!container.current?.contains(event.target))setOpen(false);
    }
    document.addEventListener('pointerdown',outside);
    return ()=>document.removeEventListener('pointerdown',outside);
  },[open]);
  const close=()=>{setOpen(false);trigger.current?.focus();};
  const toggle=()=>{setManual(false);setQuery('');setPath([]);setOpen(v=>!v);};
  function select(person:Person){
    setSelected(person);onChange(person.subject);close();
  }
  return <div className="principal-picker" ref={container} onKeyDown={event=>{
    if(open&&event.key==='Escape'){event.preventDefault();event.stopPropagation();close();}
  }} onBlur={event=>{
    if(event.relatedTarget instanceof Node&&!event.currentTarget.contains(event.relatedTarget))setOpen(false);
  }}>
    <span className="principal-label">{label}</span>
    <div className="principal-trigger-row">
      <button type="button" ref={trigger} className="button principal-trigger" disabled={disabled}
        aria-label={label} aria-describedby={value?id+'-value':undefined} aria-expanded={open} aria-controls={open?id:undefined} onClick={toggle}>
        <UserRound size={15} aria-hidden="true"/>
        <span id={id+'-value'}>{value&&selected?.subject===value?personLabel(selected):value||t('Choose a person')}</span>
        <ChevronDown size={15} aria-hidden="true"/>
      </button>
      {purpose==='share'&&<button type="button" className="text-button" disabled={disabled} aria-pressed={manual} onClick={()=>{setOpen(false);setManual(v=>!v);}}>{t('Use account ID')}</button>}
    </div>
    {manual&&<label className="field"><span>{t('계정 ID (로그인 subject)')}</span><input autoFocus required maxLength={200} value={value} disabled={disabled} onChange={e=>{setSelected(undefined);onChange(e.target.value);}}/></label>}
    {open&&<section className="principal-panel" id={id} aria-label={label}>
      <label className="principal-search"><Search size={15} aria-hidden="true"/><input ref={input} type="search" aria-label={t('Find a person')}
        placeholder={t('Name or account ID')} value={query} maxLength={200} disabled={disabled} onChange={e=>setQuery(e.target.value)}
        onKeyDown={e=>{if(e.key==='Enter')e.preventDefault();}}/></label>
      {unit&&<button type="button" className="text-button principal-parent" disabled={disabled} onClick={()=>{setPath(path.slice(0,-1));setQuery('');input.current?.focus();}}>
        <ArrowLeft size={14} aria-hidden="true"/>{t('Back to parent department')} · {unit.name}
      </button>}
      {!query&&<DirectoryResults<Unit> key={unitsUrl} url={unitsUrl} onNavigate={()=>input.current?.focus()} moreLabel={t('More departments')} render={item=>
        <li key={item.id}><button type="button" disabled={disabled} onClick={()=>{setPath([...path,item]);input.current?.focus();}}>
          <Building2 size={14} aria-hidden="true"/><span>{item.name}</span><ChevronRight size={14} aria-hidden="true"/>
        </button></li>}/>}
      <DirectoryResults<Person> key={peopleUrl} url={peopleUrl} onNavigate={()=>input.current?.focus()} moreLabel={t('More people')} emptyLabel={t('No people found.')} render={person=>
        <li key={person.subject}><button type="button" aria-pressed={value===person.subject} disabled={disabled} onClick={()=>select(person)}>
          <UserRound size={14} aria-hidden="true"/><span>{personLabel(person)}</span>
        </button></li>}/>
    </section>}
  </div>;
}
