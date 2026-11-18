import {useState} from 'react';
import {Check,Search} from 'lucide-react';
import {t} from '../../i18n';
import type {PickerItem} from '../../MethodPicker';
import type {ChartKind} from '../../types';
import {ChartThumbnail} from './ChartThumbnail';
import './chartGallery.css';
export function ChartTypeGallery({items,value,onChange,availability={}}:{items:PickerItem[];value:string;onChange:(id:string)=>void;availability?:Record<string,string[]>}){
 const [query,setQuery]=useState(''),[category,setCategory]=useState<string|null>(null);
 const categories=[...new Set(items.map(item=>item.category))];
 const effective=category&&categories.includes(category)?category:null;
 const term=query.trim().toLocaleLowerCase();
 const filtered=items.filter(item=>(!effective||item.category===effective)&&`${item.label} ${item.id} ${item.category} ${item.description} ${item.keywords||''}`.toLocaleLowerCase().includes(term));
 return <section className="chart-gallery" aria-label={t('차트 유형')}>
  <div className="chart-gallery-heading"><strong>{t('차트 유형')}</strong><span>{items.find(item=>item.id===value)?.label}</span></div>
  <label className="chart-gallery-search"><Search size={14} aria-hidden="true"/><input type="search" aria-label={t('Search chart types')} placeholder={t('Search chart types')} value={query} onChange={e=>setQuery(e.target.value)}/></label>
  <div className="chart-gallery-categories" role="group" aria-label={t('목적별 분류')}><button type="button" aria-pressed={!effective} onClick={()=>setCategory(null)}>{t('전체')}</button>{categories.map(name=><button type="button" key={name} aria-pressed={effective===name} onClick={()=>setCategory(name)}>{name}</button>)}</div>
  <div className="chart-gallery-grid">{filtered.map(item=><button type="button" data-chart-kind={item.id} key={item.id} aria-disabled={!!availability[item.id]?.length} title={`${item.label} · ${availability[item.id]?.length?availability[item.id].map(reason=>t(reason)).join(" "):item.description}`} aria-label={`${item.label}. ${item.description}${availability[item.id]?.length?" "+availability[item.id].map(reason=>t(reason)).join(" "):""}`} aria-pressed={item.id===value} onClick={()=>{if(!availability[item.id]?.length)onChange(item.id);}}><ChartThumbnail kind={item.id as ChartKind}/><span>{item.label}</span>{item.id===value&&<Check className="chart-gallery-check" size={14} aria-hidden="true"/>}</button>)}</div>
  {!filtered.length&&<p role="status">{t('No matching chart types.')}</p>}
  {(term||effective)&&<button type="button" className="text-button" onClick={()=>{setQuery('');setCategory(null);}}>{t('검색·분류 초기화')}</button>}
  <p className="small-note" data-chart-purpose role="note">{items.find(item=>item.id===value)?.description}</p>
  <small>{t('Illustrative examples · select to apply')}</small>
 </section>;
}
