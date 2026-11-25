import {methods} from '../../catalog';
import {compatibleCategories} from '../analytics/catalogCompatibility';
import { useEffect, useState } from 'react';
import { api } from '../../api';
import { t } from '../../i18n';
import type { AnalysisMethod } from '../../types';
export type AnalysisCategory={id:string;label:string;methods:AnalysisMethod[]};
export function useAnalysisCatalog(){
  const [categories,setCategories]=useState<AnalysisCategory[]>([]),[error,setError]=useState(''),[retry,setRetry]=useState(0);
  useEffect(()=>{const c=new AbortController();setError('');api<{categories:AnalysisCategory[]}>('/analysis-runs/catalog?view=navigation',{signal:c.signal}).then(value=>setCategories(compatibleCategories(value.categories,methods))).catch(e=>{if(!c.signal.aborted)setError(e.message);});return()=>c.abort();},[retry]);
  return {categories,error,retry:()=>setRetry(v=>v+1)};
}
export function AnalysisNavigation({categories,selected,onSelect,error,retry}:{categories:AnalysisCategory[];selected:string;onSelect:(id:string)=>void;error:string;retry:()=>void}){
  return <details className="analysis-navigation" open={!!selected}><summary className="nav-label">{t('분석')}</summary><button type="button" className={`nav-item ${selected==='guide'?'active':''}`} aria-current={selected==='guide'?'page':undefined} onClick={()=>onSelect('guide')}>{t('Analysis guide')}</button>{error?<button className="nav-item" onClick={retry}>{t('Retry analysis menu')}</button>:categories.length?categories.map(c=><button key={c.id} className={`nav-item ${selected===c.id?'active':''}`} aria-current={selected===c.id?'page':undefined} onClick={()=>onSelect(c.id)}><span>{t(c.label)}</span><small aria-hidden="true">{c.methods.length}</small></button>):<p role="status">{t('Loading analysis menu…')}</p>}<button className={`nav-item ${selected==='history'?'active':''}`} aria-current={selected==='history'?'page':undefined} onClick={()=>onSelect('history')}>{t('Analysis history & comparison')}</button></details>;
}
