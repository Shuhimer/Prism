import {useRef,useState} from 'react';
import {t} from '../../i18n';
import type {DatasetInfo} from '../../types';
import type {Relationship} from './model';
export type RelationshipCandidate=Relationship&{score:number;reasons:string[];warning:string};
export function RelationshipSuggestions({items,datasets,disabled,onOpen}:{items:RelationshipCandidate[];datasets:DatasetInfo[];disabled:boolean;onOpen:(value:Relationship)=>void}){
 const sectionRef=useRef<HTMLElement>(null);
 const revealStart=()=>requestAnimationFrame(()=>{const section=sectionRef.current,parent=section?.closest<HTMLElement>('.relationship-inspector');if(section?.isConnected&&parent)parent.scrollTop+=section.getBoundingClientRect().top-parent.getBoundingClientRect().top-16;});
 const [query,setQuery]=useState(''),[page,setPage]=useState(0);
 const name=(id:string)=>datasets.find(item=>item.id===id)?.name||id;
 const filtered=items.filter(item=>`${name(item.source)} ${name(item.target)} ${item.keys.map(key=>`${key.source} ${key.target}`).join(' ')}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
 const pages=Math.max(1,Math.ceil(filtered.length/10)),current=Math.min(page,pages-1);
 return <section ref={sectionRef} className="relation-suggestions"><h3>{t('추천 관계')} · {items.length}</h3><p className="small-note">{t('Metadata suggestions only. Check business meaning and matching values before applying.')}</p>
  <label className="field"><span>{t('Search recommendations')}</span><input type="search" value={query} onChange={event=>{setQuery(event.target.value);setPage(0);revealStart();}}/></label>
  {filtered.slice(current*10,(current+1)*10).map(item=><button type="button" className="button" disabled={disabled} key={item.id} onClick={()=>{const {score,reasons,warning,...relation}=item;onOpen(relation);}}><strong>{name(item.source)} → {name(item.target)}</strong><span>{item.keys.map(key=>`${key.source} = ${key.target}`).join(' · ')}</span><small>{t('추천 점수')} {item.score} · {item.reasons.map(t).join(' · ')}</small></button>)}
  {!filtered.length&&<p role="status">{t('No matching recommendations.')}</p>}
  {pages>1&&<div className="relation-suggestion-pages"><span>{current+1} / {pages}</span><button type="button" className="text-button" disabled={disabled||current===0} onClick={()=>{setPage(current-1);revealStart();}}>{t('이전')}</button><button type="button" className="text-button" disabled={disabled||current===pages-1} onClick={()=>{setPage(current+1);revealStart();}}>{t('다음')}</button></div>}
 </section>;
}
