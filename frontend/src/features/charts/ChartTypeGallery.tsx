import {useState} from 'react';
import {Check,Search} from 'lucide-react';
import {t} from '../../i18n';
import type {PickerItem} from '../../MethodPicker';
import type {ChartKind} from '../../types';
import {ChartThumbnail} from './ChartThumbnail';
import './chartGallery.css';
export function ChartTypeGallery({items,value,onChange}:{items:PickerItem[];value:string;onChange:(id:string)=>void}){
 const [query,setQuery]=useState(''),[category,setCategory]=useState<string|null>(null);
 const categories=[...new Set(items.map(item=>item.category))];
 const effective=category&&categories.includes(category)?category:null;
 const term=query.trim().toLocaleLowerCase();
 const filtered=items.filter(item=>(!effective||item.category===effective)&&`${item.label} ${item.id} ${item.category} ${item.description}`.toLocaleLowerCase().includes(term));
 return <section className="chart-gallery" aria-label={t('차트 유형')}>
  <div className="chart-gallery-heading"><strong>{t('차트 유형')}</strong><span>{items.find(item=>item.id===value)?.label}</span></div>
  <label className="chart-gallery-search"><Search size={14} aria-hidden="true"/><input type="search" aria-label={t('Search chart types')} placeholder={t('Search chart types')} value={query} onChange={e=>setQuery(e.target.value)}/></label>
  <div className="chart-gallery-categories" role="group" aria-label={t('목적별 분류')}><button type="button" aria-pressed={!effective} onClick={()=>setCategory(null)}>{t('전체')}</button>{categories.map(name=><button type="button" key={name} aria-pressed={effective===name} onClick={()=>setCategory(name)}>{name}</button>)}</div>
  <div className="chart-gallery-grid">{filtered.map(item=><button type="button" key={item.id} title={`${item.label} · ${item.category}`} aria-pressed={item.id===value} onClick={()=>onChange(item.id)}><ChartThumbnail kind={item.id as ChartKind}/><span>{item.label}</span>{item.id===value&&<Check className="chart-gallery-check" size={14} aria-hidden="true"/>}</button>)}</div>
  {!filtered.length&&<p role="status">{t('No matching chart types.')}</p>}
  {(term||effective)&&<button type="button" className="text-button" onClick={()=>{setQuery('');setCategory(null);}}>{t('검색·분류 초기화')}</button>}
  {value==='bland_altman'&&<small>{t('Inspect paired differences against full-data bias and agreement limits.')}</small>}
  {value==='candlestick'&&<small>{t('Inspect open, close, low and high across unique times.')}</small>}
  {value==='mosaic'&&<small>{t('Compare two category distributions through count-proportional areas.')}</small>}
  {value==='dumbbell'&&<small>{t('Compare two complete-pair means and their signed change.')}</small>}
  {value==='ecdf'&&<small>{t('Compare cumulative proportions across measured values.')}</small>}
  <small>{t('Illustrative examples · select to apply')}</small>
 </section>;
}
